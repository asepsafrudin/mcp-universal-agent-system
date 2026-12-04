"""Fase 2c — enrich halaman kosong memakai docTR lokal (word boxes).

docTR berjalan sebagai service di `http://127.0.0.1:8090/extract` (mode geometry).
Hasil disimpan sebagai metode `ocr_doctr`, dengan cache per halaman agar bisa
dilanjutkan tanpa memanggil ulang model.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import fitz
import httpx
import numpy as np
from PIL import Image

from . import db, ocr
from .ekstraksi import Kata, parse_kata
from .tier2 import _status_dokumen

METODE = "ocr_doctr"
URL = "http://127.0.0.1:8090/extract"
DPI = 150
DIREKTORI_CACHE = db.DIREKTORI_CACHE / "ocr_doctr"
AMBANG_CONF = 0.3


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


def jalankan(dry_run: bool = False, batas: int | None = None) -> Ringkasan:
    ringkasan = Ringkasan()
    koneksi = db.sambung()
    try:
        for dok in _target(koneksi):
            if batas is not None and ringkasan.halaman_baru >= batas:
                break
            _proses_dokumen(koneksi, dok, ringkasan, dry_run, batas)
            if not dry_run:
                koneksi.commit()
    finally:
        koneksi.close()
    return ringkasan


def _target(koneksi) -> list:
    return koneksi.execute(
        "SELECT dokumen_id, nama_berkas, mime_type, jumlah_halaman, path_lokal "
        "FROM dokumen WHERE jenis = 'KK' AND status_ekstraksi <> 'selesai' ORDER BY nama_berkas"
    ).fetchall()


def _halaman_terisi(koneksi, dokumen_id: str) -> set[int]:
    terisi: set[int] = set()
    for halaman, payload_json in koneksi.execute(
        "SELECT halaman, payload_json FROM ekstraksi_raw WHERE dokumen_id = ?", (dokumen_id,)
    ):
        if json.loads(payload_json).get("anggota"):
            terisi.add(halaman)
    return terisi


def _proses_dokumen(koneksi, dok, ringkasan: Ringkasan, dry_run: bool, batas) -> None:
    path = Path(dok["path_lokal"] or "")
    if not path.exists() or dok["mime_type"] != "application/pdf":
        return
    ringkasan.dokumen += 1
    terisi = _halaman_terisi(koneksi, dok["dokumen_id"])
    try:
        with fitz.open(path) as pdf:
            for nomor, halaman in enumerate(pdf, start=1):
                if nomor in terisi:
                    continue
                if batas is not None and ringkasan.halaman_baru >= batas:
                    return
                try:
                    _proses_halaman(koneksi, dok, nomor, halaman, ringkasan, dry_run)
                except Exception as exc:
                    ringkasan.gagal += 1
                    ringkasan.detail.append(
                        {"berkas": dok["nama_berkas"], "halaman": nomor, "galat": str(exc)[:160]}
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
            (status, METODE, dok["dokumen_id"]),
        )
    ringkasan.detail.append({"berkas": dok["nama_berkas"], "status": status})


def _proses_halaman(koneksi, dok, nomor: int, halaman: fitz.Page, ringkasan: Ringkasan,
                    dry_run: bool) -> None:
    kata = _muat_cache(dok["dokumen_id"], nomor)
    if kata is None:
        kata = _kata_doctr(halaman)
        ringkasan.halaman_baru += 1
        if not dry_run:
            _simpan_cache(dok["dokumen_id"], nomor, kata)
    else:
        ringkasan.halaman_cache += 1

    hasil = parse_kata(kata, METODE)
    if not hasil.anggota:
        hasil_dpi = _coba_resolusi(dok, nomor, halaman, ringkasan, dry_run)
        if hasil_dpi is not None and _nilai(hasil_dpi) > _nilai(hasil):
            hasil = hasil_dpi
    if not hasil.anggota:
        hasil_rotasi = _coba_rotasi(dok, nomor, halaman, ringkasan, dry_run)
        if hasil_rotasi is not None and _nilai(hasil_rotasi) > _nilai(hasil):
            hasil = hasil_rotasi

    ringkasan.anggota += len(hasil.anggota)
    ringkasan.nomor_kk += 1 if hasil.nomor_kk else 0
    if not hasil.anggota and not hasil.nomor_kk:
        ringkasan.gagal += 1
        return
    if dry_run:
        return
    payload = hasil.ke_dict()
    payload["mesin"] = "doctr"
    payload["dpi"] = DPI
    koneksi.execute(
        """
        INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
        VALUES (?, ?, 'kk', ?, ?, ?)
        ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET
            payload_json = excluded.payload_json,
            skor_kualitas = excluded.skor_kualitas
        """,
        (dok["dokumen_id"], nomor, METODE, json.dumps(payload, ensure_ascii=False), hasil.skor),
    )


def _nilai(hasil) -> tuple:
    return (len(hasil.anggota), bool(hasil.nomor_kk), hasil.skor)


def _coba_resolusi(dok, nomor: int, halaman: fitz.Page, ringkasan: Ringkasan, dry_run: bool):
    """Coba 220 dpi untuk tabel padat yang gagal pada 150 dpi."""
    dpi = 220
    sufiks = f"dpi{dpi}"
    kata = _muat_cache(dok["dokumen_id"], nomor, sufiks)
    if kata is None:
        pix = halaman.get_pixmap(dpi=dpi)
        kata = _kata_doctr_png(pix.tobytes("png"))
        ringkasan.halaman_baru += 1
        if not dry_run:
            _simpan_cache(dok["dokumen_id"], nomor, kata, sufiks)
    else:
        ringkasan.halaman_cache += 1
    return parse_kata(kata, METODE)


def _coba_rotasi(dok, nomor: int, halaman: fitz.Page, ringkasan: Ringkasan, dry_run: bool):
    pix = halaman.get_pixmap(dpi=DPI)
    array = np.array(Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L"))
    sudut = ocr.sudut_osd(array)
    if not sudut:
        return None
    terbaik = None
    for nilai_sudut in (sudut, (sudut + 180) % 360):
        sufiks = f"rot{nilai_sudut}"
        kata = _muat_cache(dok["dokumen_id"], nomor, sufiks)
        if kata is None:
            import io

            putaran = Image.fromarray(ocr.putar(array, nilai_sudut))
            keluaran = io.BytesIO()
            putaran.save(keluaran, "PNG")
            kata = _kata_doctr_png(keluaran.getvalue())
            ringkasan.halaman_baru += 1
            if not dry_run:
                _simpan_cache(dok["dokumen_id"], nomor, kata, sufiks)
        else:
            ringkasan.halaman_cache += 1
        hasil = parse_kata(kata, METODE)
        if terbaik is None or _nilai(hasil) > _nilai(terbaik):
            terbaik = hasil
    return terbaik


def _kata_doctr(halaman: fitz.Page) -> list[Kata]:
    pix = halaman.get_pixmap(dpi=DPI)
    return _kata_doctr_png(pix.tobytes("png"))


def _kata_doctr_png(png: bytes) -> list[Kata]:
    respons = httpx.post(
        URL,
        files={"file": ("halaman.png", png, "image/png")},
        data={"mode": "geometry"},
        timeout=600,
    )
    respons.raise_for_status()
    hasil: list[Kata] = []
    for item in respons.json().get("data") or []:
        teks = str(item.get("text") or "").strip()
        if not teks or float(item.get("confidence") or 0) < AMBANG_CONF:
            continue
        kotak = item.get("box") or []
        if len(kotak) < 3:
            continue
        kiri, atas = kotak[0][0], kotak[0][1]
        kanan, bawah = kotak[2][0], kotak[2][1]
        hasil.append(Kata(teks, (kiri + kanan) / 2, (atas + bawah) / 2,
                          max(2.0, (bawah - atas) / 2)))
    return hasil


def _jalur_cache(dokumen_id: str, nomor: int, sufiks: str = "") -> Path:
    ekor = f"_{sufiks}" if sufiks else ""
    return DIREKTORI_CACHE / f"{dokumen_id}_p{nomor:03d}{ekor}.json"


def _muat_cache(dokumen_id: str, nomor: int, sufiks: str = "") -> list[Kata] | None:
    jalur = _jalur_cache(dokumen_id, nomor, sufiks)
    if not jalur.exists():
        return None
    isi = json.loads(jalur.read_text(encoding="utf-8"))
    return [Kata(k["t"], k["x"], k["y"], k["u"]) for k in isi["kata"]]


def _simpan_cache(dokumen_id: str, nomor: int, kata: list[Kata], sufiks: str = "") -> None:
    DIREKTORI_CACHE.mkdir(parents=True, exist_ok=True)
    _jalur_cache(dokumen_id, nomor, sufiks).write_text(
        json.dumps({"kata": [{"t": k.teks, "x": k.vx, "y": k.vy, "u": k.ukuran} for k in kata]},
                   ensure_ascii=False),
        encoding="utf-8",
    )
