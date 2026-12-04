"""Fase 2b — pengayaan halaman lemah memakai VLM.

Backend default: **Gemini** (Google Generative Language, kunci di `.env.ai`).
Alternatif: RunPod Qwen2.5-VL. Hanya halaman yang belum punya anggota atau
skornya rendah yang dikirim, sehingga biaya tetap terbatas.
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass, field
from pathlib import Path

import fitz
from PIL import Image

from . import db, vlm
from .gemini_vlm import ekstrak as ekstrak_gemini
from .tier2 import _status_dokumen

BACKEND = {
    "gemini": {"metode": "ocr_gemini", "dpi": 200, "maks_sisi": 1800, "jeda": False},
    "runpod": {"metode": "ocr_runpod", "dpi": 170, "maks_sisi": 1200, "jeda": True},
}
DIREKTORI_CACHE = db.DIREKTORI_CACHE / "ocr_vlm"
AMBANG_SKOR = 0.6


@dataclass
class Ringkasan:
    dokumen: int = 0
    halaman_baru: int = 0
    halaman_cache: int = 0
    anggota: int = 0
    nomor_kk: int = 0
    gagal: int = 0
    selesai: int = 0
    sebagian: int = 0
    detail: list[dict] = field(default_factory=list)


def jalankan(dry_run: bool = False, batas: int | None = None,
             jeda_endpoint: bool | None = None, backend: str = "gemini",
             target: str = "lemah") -> Ringkasan:
    konfig = BACKEND[backend]
    metode = konfig["metode"]
    ringkasan = Ringkasan()
    koneksi = db.sambung()
    try:
        for dok in _target(koneksi, target):
            if batas is not None and ringkasan.halaman_baru >= batas:
                break
            _proses_dokumen(koneksi, dok, ringkasan, dry_run, batas, backend, metode, target)
            if not dry_run:
                koneksi.commit()
    finally:
        koneksi.close()
    if konfig["jeda"] and jeda_endpoint is not False and ringkasan.halaman_baru:
        vlm.atur_worker(0)
        ringkasan.detail.append({"jenis": "endpoint_dijeda"})
    return ringkasan


def _target(koneksi, target: str = "lemah") -> list:
    kueri = (
        "SELECT dokumen_id, nama_berkas, mime_type, jumlah_halaman, path_lokal "
        "FROM dokumen WHERE jenis = 'KK'"
    )
    if target != "header":
        kueri += " AND status_ekstraksi <> 'selesai'"
    return koneksi.execute(kueri + " ORDER BY nama_berkas").fetchall()


def _halaman_perlu(koneksi, dokumen_id: str, jumlah: int) -> set[int]:
    """Halaman tanpa data atau berskor di bawah ambang."""
    terbaik: dict[int, tuple] = {}
    for halaman, payload_json, skor in koneksi.execute(
        "SELECT halaman, payload_json, skor_kualitas FROM ekstraksi_raw WHERE dokumen_id = ?",
        (dokumen_id,),
    ):
        payload = json.loads(payload_json)
        nilai = (len(payload.get("anggota") or []), bool(payload.get("nomor_kk")), skor or 0.0)
        if halaman not in terbaik or nilai > terbaik[halaman][0]:
            terbaik[halaman] = (nilai, payload)

    perlu: set[int] = set()
    for halaman in range(1, jumlah + 1):
        if halaman not in terbaik:
            perlu.add(halaman)
            continue
        nilai, payload = terbaik[halaman]
        if not payload.get("anggota") or nilai[2] < AMBANG_SKOR:
            perlu.add(halaman)
    return perlu


def _halaman_header(koneksi, dokumen_id: str) -> set[int]:
    """Halaman sumber KK yang header-nya masih kurang (kepala/desa/kecamatan)."""
    baris = koneksi.execute(
        """
        SELECT DISTINCT s.halaman
        FROM kk_sumber s JOIN kk k ON k.nomor_kk = s.nomor_kk
        WHERE s.dokumen_id = ?
          AND (k.kepala_keluarga IS NULL OR k.desa_kelurahan IS NULL OR k.kecamatan IS NULL)
        """,
        (dokumen_id,),
    ).fetchall()
    return {r[0] for r in baris}


def _proses_dokumen(koneksi, dok, ringkasan: Ringkasan, dry_run: bool, batas,
                    backend: str, metode: str, target: str) -> None:
    path = Path(dok["path_lokal"] or "")
    if not path.exists():
        ringkasan.gagal += 1
        return
    ringkasan.dokumen += 1
    jumlah = dok["jumlah_halaman"] or 1
    if target == "header":
        perlu = _halaman_header(koneksi, dok["dokumen_id"])
    else:
        perlu = _halaman_perlu(koneksi, dok["dokumen_id"], jumlah)

    try:
        if dok["mime_type"] == "application/pdf":
            with fitz.open(path) as pdf:
                for nomor, halaman in enumerate(pdf, start=1):
                    if nomor not in perlu:
                        continue
                    if batas is not None and ringkasan.halaman_baru >= batas:
                        return
                    try:
                        _proses_halaman(koneksi, dok, nomor, _jpeg_halaman(halaman, backend),
                                        ringkasan, dry_run, backend, metode)
                    except Exception as exc:
                        ringkasan.gagal += 1
                        ringkasan.detail.append(
                            {"berkas": dok["nama_berkas"], "halaman": nomor,
                             "galat": str(exc)[:160]}
                        )
        else:
            if 1 in perlu:
                try:
                    _proses_halaman(koneksi, dok, 1, _jpeg_berkas(path, backend),
                                    ringkasan, dry_run, backend, metode)
                except Exception as exc:
                    ringkasan.gagal += 1
                    ringkasan.detail.append(
                        {"berkas": dok["nama_berkas"], "halaman": 1, "galat": str(exc)[:160]}
                    )
    except Exception as exc:
        ringkasan.detail.append({"berkas": dok["nama_berkas"], "galat": str(exc)[:200]})
        return

    status = _status_dokumen(koneksi, dok["dokumen_id"], dok["jumlah_halaman"], "KK")
    if status == "selesai":
        ringkasan.selesai += 1
    elif status == "sebagian":
        ringkasan.sebagian += 1
    if status and not dry_run:
        koneksi.execute(
            "UPDATE dokumen SET status_ekstraksi = ?, metode_ekstraksi = ?, "
            "diperbarui_pada = datetime('now') WHERE dokumen_id = ?",
            (status, metode, dok["dokumen_id"]),
        )
    ringkasan.detail.append({"berkas": dok["nama_berkas"], "status": status})


def _proses_halaman(koneksi, dok, nomor: int, gambar: bytes, ringkasan: Ringkasan,
                    dry_run: bool, backend: str, metode: str) -> None:
    cache = _muat_cache(dok["dokumen_id"], nomor, backend)
    if cache is not None:
        ringkasan.halaman_cache += 1
        payload = cache.get("payload")
    else:
        data = ekstrak_gemini(gambar) if backend == "gemini" else vlm.ekstrak(gambar)
        payload = vlm.normalisasi(data)
        if payload.get("nomor_kk") or payload.get("anggota"):
            payload["mentah_vlm"] = data
        else:
            payload = None
        if not dry_run:
            _simpan_cache(dok["dokumen_id"], nomor, payload, backend)
        ringkasan.halaman_baru += 1

    if not payload:
        ringkasan.gagal += 1
        return
    ringkasan.anggota += len(payload.get("anggota") or [])
    ringkasan.nomor_kk += 1 if payload.get("nomor_kk") else 0
    if dry_run:
        return

    koneksi.execute(
        """
        INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
        VALUES (?, ?, 'kk', ?, ?, ?)
        ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET
            payload_json = excluded.payload_json,
            skor_kualitas = excluded.skor_kualitas
        """,
        (dok["dokumen_id"], nomor, metode, json.dumps(payload, ensure_ascii=False),
         payload.get("skor") or 0.0),
    )


def _jpeg_halaman(halaman: fitz.Page, backend: str) -> bytes:
    konfig = BACKEND[backend]
    pix = halaman.get_pixmap(dpi=konfig["dpi"])
    gambar = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if max(gambar.size) > konfig["maks_sisi"]:
        gambar.thumbnail((konfig["maks_sisi"], konfig["maks_sisi"]))
    keluaran = io.BytesIO()
    gambar.save(keluaran, "JPEG", quality=92)
    return keluaran.getvalue()


def _jpeg_berkas(path: Path, backend: str) -> bytes:
    maks = BACKEND[backend]["maks_sisi"]
    with Image.open(path) as gambar:
        gambar = gambar.convert("RGB")
        if max(gambar.size) > maks:
            gambar.thumbnail((maks, maks))
        keluaran = io.BytesIO()
        gambar.save(keluaran, "JPEG", quality=92)
        return keluaran.getvalue()


def _jalur_cache(dokumen_id: str, nomor: int, backend: str) -> Path:
    return DIREKTORI_CACHE / f"{dokumen_id}_p{nomor:03d}_{backend}.json"


def _muat_cache(dokumen_id: str, nomor: int, backend: str) -> dict | None:
    jalur = _jalur_cache(dokumen_id, nomor, backend)
    if not jalur.exists():
        return None
    return json.loads(jalur.read_text(encoding="utf-8"))


def _simpan_cache(dokumen_id: str, nomor: int, payload: dict | None, backend: str) -> None:
    DIREKTORI_CACHE.mkdir(parents=True, exist_ok=True)
    _jalur_cache(dokumen_id, nomor, backend).write_text(
        json.dumps({"payload": payload}, ensure_ascii=False), encoding="utf-8"
    )
