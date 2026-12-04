"""Pengayaan foto KTP memakai Gemini VLM.

Menggantikan OCR lokal yang lemah pada foto KTP: hasil JSON dinormalisasi lalu
disimpan sebagai `ocr_gemini` (jenis konten `ktp`) dan dikonsolidasikan ke tabel
`ktp`.
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from . import db
from .gemini_vlm import ekstrak_ktp, normalisasi_ktp

MAKS_SISI = 1600
DIREKTORI_CACHE = db.DIREKTORI_CACHE / "ocr_vlm"
METODE = "ocr_gemini"


@dataclass
class Ringkasan:
    dokumen: int = 0
    halaman_baru: int = 0
    halaman_cache: int = 0
    nik: int = 0
    gagal: int = 0
    selesai: int = 0
    sebagian: int = 0
    detail: list[dict] = field(default_factory=list)


def jalankan(dry_run: bool = False) -> Ringkasan:
    ringkasan = Ringkasan()
    koneksi = db.sambung()
    try:
        for dok in _target(koneksi):
            _proses(koneksi, dok, ringkasan, dry_run)
            if not dry_run:
                koneksi.commit()
    finally:
        koneksi.close()
    return ringkasan


def _target(koneksi) -> list:
    return koneksi.execute(
        "SELECT dokumen_id, nama_berkas, path_lokal FROM dokumen "
        "WHERE jenis = 'KTP' ORDER BY nama_berkas"
    ).fetchall()


def _proses(koneksi, dok, ringkasan: Ringkasan, dry_run: bool) -> None:
    path = Path(dok["path_lokal"] or "")
    if not path.exists():
        ringkasan.gagal += 1
        return
    ringkasan.dokumen += 1

    cache = _muat_cache(dok["dokumen_id"])
    if cache is not None:
        ringkasan.halaman_cache += 1
        data = cache.get("payload")
    else:
        try:
            mentah = ekstrak_ktp(_jpeg(path))
        except Exception as exc:
            ringkasan.gagal += 1
            ringkasan.detail.append({"berkas": dok["nama_berkas"], "galat": str(exc)[:160]})
            return
        data = normalisasi_ktp(mentah)
        data["mentah_vlm"] = mentah
        ringkasan.halaman_baru += 1
        if not dry_run:
            _simpan_cache(dok["dokumen_id"], data)

    if not data or not data.get("nik"):
        ringkasan.gagal += 1
        return
    ringkasan.nik += 1
    skor = float(data.get("skor") or 0.0)
    status = "selesai" if skor >= 0.6 else "sebagian"
    if status == "selesai":
        ringkasan.selesai += 1
    else:
        ringkasan.sebagian += 1

    if dry_run:
        return
    koneksi.execute(
        """
        INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
        VALUES (?, 1, 'ktp', ?, ?, ?)
        ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET
            payload_json = excluded.payload_json,
            skor_kualitas = excluded.skor_kualitas
        """,
        (dok["dokumen_id"], METODE,
         json.dumps({"metode": METODE, "jenis": "ktp", **data}, ensure_ascii=False), skor),
    )
    koneksi.execute(
        "UPDATE dokumen SET status_ekstraksi = ?, metode_ekstraksi = ?, "
        "diperbarui_pada = datetime('now') WHERE dokumen_id = ?",
        (status, METODE, dok["dokumen_id"]),
    )
    ringkasan.detail.append({"berkas": dok["nama_berkas"], "status": status, "skor": skor})


def _jpeg(path: Path) -> bytes:
    with Image.open(path) as gambar:
        gambar = gambar.convert("RGB")
        if max(gambar.size) > MAKS_SISI:
            gambar.thumbnail((MAKS_SISI, MAKS_SISI))
        keluaran = io.BytesIO()
        gambar.save(keluaran, "JPEG", quality=92)
        return keluaran.getvalue()


def _jalur_cache(dokumen_id: str) -> Path:
    return DIREKTORI_CACHE / f"{dokumen_id}_p001_ktp_gemini.json"


def _muat_cache(dokumen_id: str) -> dict | None:
    jalur = _jalur_cache(dokumen_id)
    if not jalur.exists():
        return None
    return json.loads(jalur.read_text(encoding="utf-8"))


def _simpan_cache(dokumen_id: str, payload: dict) -> None:
    DIREKTORI_CACHE.mkdir(parents=True, exist_ok=True)
    _jalur_cache(dokumen_id).write_text(
        json.dumps({"payload": payload}, ensure_ascii=False), encoding="utf-8"
    )
