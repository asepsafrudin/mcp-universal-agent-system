"""Fase 2 — OCR lokal halaman scan KK dan foto KTP.

Sumber: dokumen berstatus selain `selesai` (bundel PDF multipage tanpa text layer,
halaman yang text layer-nya rusak, dan foto). Mesin: easyocr CPU 150 dpi.
Hasil disimpan per halaman di `ekstraksi_raw` (metode `ocr_easyocr`) dan di-cache
di `storage/admin_data/gdrive_kk_cache/ocr/` agar bisa dilanjutkan ulang.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import fitz

from . import db, ocr
from .ekstraksi import parse_kata
from .ktp import parse_ktp

METODE = "ocr_easyocr"


@dataclass
class Ringkasan:
    dokumen: int = 0
    halaman_baru: int = 0
    halaman_cache: int = 0
    selesai: int = 0
    sebagian: int = 0
    gagal: int = 0
    anggota: int = 0
    nomor_kk: int = 0
    ktp: int = 0
    detail: list[dict] = field(default_factory=list)

    def tambah(self, status: str | None) -> None:
        if status == "selesai":
            self.selesai += 1
        elif status == "sebagian":
            self.sebagian += 1
        elif status == "gagal":
            self.gagal += 1


def jalankan(dry_run: bool = False, batas: int | None = None, mesin: str = "easyocr") -> Ringkasan:
    ringkasan = Ringkasan()
    koneksi = db.sambung()
    try:
        for dok in _target(koneksi):
            if batas is not None and ringkasan.halaman_baru >= batas:
                break
            _proses_dokumen(koneksi, dok, ringkasan, dry_run, batas, mesin)
            if not dry_run:
                koneksi.commit()
        if not dry_run:
            koneksi.commit()
    finally:
        koneksi.close()
    return ringkasan


def _target(koneksi) -> list:
    return koneksi.execute(
        "SELECT dokumen_id, nama_berkas, mime_type, jenis, jumlah_halaman, path_lokal, status_ekstraksi "
        "FROM dokumen WHERE jenis IN ('KK', 'KTP') AND status_ekstraksi <> 'selesai' "
        "ORDER BY nama_berkas"
    ).fetchall()


def _proses_dokumen(koneksi, dok, ringkasan: Ringkasan, dry_run: bool, batas, mesin: str) -> None:
    path = Path(dok["path_lokal"] or "")
    if not path.exists():
        ringkasan.gagal += 1
        ringkasan.detail.append({"nama": dok["nama_berkas"], "status": "gagal", "sebab": "berkas tidak ada"})
        return

    ringkasan.dokumen += 1
    try:
        if dok["mime_type"] == "application/pdf":
            _proses_pdf(koneksi, dok, path, ringkasan, dry_run, batas, mesin)
        elif dok["jenis"] == "KTP":
            _proses_ktp(koneksi, dok, path, ringkasan, dry_run, mesin)
        else:
            _proses_kk_gambar(koneksi, dok, path, ringkasan, dry_run, mesin)
    except Exception as exc:  # OCR gagal: catat, jangan jatuhkan seluruh batch
        ringkasan.gagal += 1
        ringkasan.detail.append(
            {"nama": dok["nama_berkas"], "status": "gagal", "galat": str(exc)[:200]}
        )
        return

    status = _status_dokumen(koneksi, dok["dokumen_id"], dok["jumlah_halaman"], dok["jenis"])
    ringkasan.tambah(status)
    if status and not dry_run:
        koneksi.execute(
            "UPDATE dokumen SET status_ekstraksi = ?, metode_ekstraksi = ?, "
            "diperbarui_pada = datetime('now') WHERE dokumen_id = ?",
            (status, METODE, dok["dokumen_id"]),
        )
    ringkasan.detail.append(
        {
            "nama": dok["nama_berkas"],
            "status": status or dok["status_ekstraksi"],
            "jenis": dok["jenis"],
            "halaman": dok["jumlah_halaman"] or 1,
        }
    )


def _proses_pdf(koneksi, dok, path: Path, ringkasan: Ringkasan, dry_run: bool, batas, mesin: str) -> None:
    with fitz.open(path) as pdf:
        for nomor, halaman in enumerate(pdf, start=1):
            if batas is not None and ringkasan.halaman_baru >= batas:
                return
            kata, teks = _kata_halaman(dok["dokumen_id"], nomor, halaman, ringkasan, dry_run, mesin)
            hasil = parse_kata(kata, METODE)
            if not hasil.anggota and not hasil.nomor_kk:
                for kata2, teks2 in _kata_rotasi(
                    dok["dokumen_id"], nomor, halaman, False, ringkasan, dry_run, mesin
                ):
                    hasil2 = parse_kata(kata2, METODE)
                    if _nilai(hasil2) > _nilai(hasil):
                        kata, teks, hasil = kata2, teks2, hasil2
            _hitung(ringkasan, hasil)
            if not dry_run:
                _simpan_raw(
                    koneksi, dok["dokumen_id"], nomor, "kk", hasil.ke_dict(), teks, mesin
                )


def _proses_kk_gambar(koneksi, dok, path: Path, ringkasan: Ringkasan, dry_run: bool, mesin: str) -> None:
    kata, teks = _kata_halaman(dok["dokumen_id"], 1, path, ringkasan, dry_run, mesin, berkas=True)
    hasil = parse_kata(kata, METODE)
    if not hasil.anggota and not hasil.nomor_kk:
        for kata2, teks2 in _kata_rotasi(
            dok["dokumen_id"], 1, path, True, ringkasan, dry_run, mesin
        ):
            hasil2 = parse_kata(kata2, METODE)
            if _nilai(hasil2) > _nilai(hasil):
                kata, teks, hasil = kata2, teks2, hasil2
    _hitung(ringkasan, hasil)
    if not dry_run:
        _simpan_raw(koneksi, dok["dokumen_id"], 1, "kk", hasil.ke_dict(), teks, mesin)


def _proses_ktp(koneksi, dok, path: Path, ringkasan: Ringkasan, dry_run: bool, mesin: str) -> None:
    kata, teks = _kata_halaman(dok["dokumen_id"], 1, path, ringkasan, dry_run, mesin, berkas=True)
    data = parse_ktp(teks)
    if not data.get("nik"):
        for _, teks2 in _kata_rotasi(
            dok["dokumen_id"], 1, path, True, ringkasan, dry_run, mesin
        ):
            data2 = parse_ktp(teks2)
            if data2.get("skor", 0) > data.get("skor", 0):
                teks, data = teks2, data2
    ringkasan.ktp += 1 if data.get("nik") else 0
    payload = {"metode": METODE, "jenis": "ktp", "mesin": mesin, **data}
    if not dry_run:
        _simpan_raw(koneksi, dok["dokumen_id"], 1, "ktp", payload, teks, mesin)


def _kata_halaman(dokumen_id, nomor: int, sumber, ringkasan: Ringkasan, dry_run: bool, mesin: str, berkas: bool = False):
    cache = ocr.muat_cache(dokumen_id, nomor, mesin)
    if cache:
        ringkasan.halaman_cache += 1
        return ocr.kata_dari_cache(cache)

    gambar = ocr.gambar_berkas(sumber) if berkas else ocr.gambar_halaman(sumber)
    kata, teks = ocr.ocr_gambar(gambar, mesin)
    ringkasan.halaman_baru += 1
    if not dry_run:
        ocr.simpan_cache(dokumen_id, nomor, mesin, kata, teks)
    return kata, teks


def _nilai(hasil) -> tuple:
    return (len(hasil.anggota), bool(hasil.nomor_kk), hasil.skor)


def _kata_rotasi(dokumen_id, nomor: int, sumber, berkas: bool, ringkasan: Ringkasan,
                 dry_run: bool, mesin: str):
    """OCR ulang pada sudut rotasi yang disarankan OSD (halaman terbalik)."""
    gambar = ocr.gambar_berkas(sumber) if berkas else ocr.gambar_halaman(sumber)
    sudut = ocr.sudut_osd(gambar)
    if not sudut:
        return []
    hasil = []
    for s in (sudut, (sudut + 180) % 360):
        kunci = f"{mesin}_rot{s}"
        cache = ocr.muat_cache(dokumen_id, nomor, kunci)
        if cache:
            ringkasan.halaman_cache += 1
            hasil.append(ocr.kata_dari_cache(cache))
            continue
        kata, teks = ocr.ocr_gambar(ocr.putar(gambar, s), mesin)
        ringkasan.halaman_baru += 1
        if not dry_run:
            ocr.simpan_cache(dokumen_id, nomor, kunci, kata, teks)
        hasil.append((kata, teks))
    return hasil


def _simpan_raw(koneksi, dokumen_id: str, halaman: int, jenis_konten: str, payload: dict,
                teks: str, mesin: str) -> None:
    payload = {**payload, "teks_mentah": teks, "mesin": mesin, "dpi": ocr.DPI_UTAMA}
    skor = payload.get("skor") or 0.0
    koneksi.execute(
        """
        INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET
            payload_json = excluded.payload_json,
            skor_kualitas = excluded.skor_kualitas
        """,
        (dokumen_id, halaman, jenis_konten, METODE, json.dumps(payload, ensure_ascii=False), skor),
    )


def _hitung(ringkasan: Ringkasan, hasil) -> None:
    ringkasan.anggota += len(hasil.anggota)
    ringkasan.nomor_kk += 1 if hasil.nomor_kk else 0


def _status_dokumen(koneksi, dokumen_id: str, jumlah_halaman: int | None, jenis: str = "KK") -> str | None:
    """Status dari sumber terbaik per halaman; None bila belum semua halaman terproses."""
    baris = koneksi.execute(
        "SELECT halaman, payload_json, skor_kualitas FROM ekstraksi_raw WHERE dokumen_id = ?",
        (dokumen_id,),
    ).fetchall()
    if not baris:
        return None

    terbaik: dict[int, dict] = {}
    for halaman, payload_json, skor in baris:
        payload = json.loads(payload_json)
        nilai = (len(payload.get("anggota") or []), bool(payload.get("nomor_kk")), skor or 0.0)
        if halaman not in terbaik or nilai > terbaik[halaman][0]:
            terbaik[halaman] = (nilai, payload)

    if jenis == "KTP":
        skor_ktp = max((float(p.get("skor") or 0.0) for _, p in terbaik.values()), default=0.0)
        if any(p.get("nik") for _, p in terbaik.values()):
            return "selesai" if skor_ktp >= 0.6 else "sebagian"
        return "gagal"

    halaman_wajib = set(range(1, (jumlah_halaman or 1) + 1))
    if not halaman_wajib.issubset(terbaik):
        return None

    lengkap = True
    for halaman in halaman_wajib:
        _, payload = terbaik[halaman]
        skor = float(payload.get("skor") or 0.0)
        if not (payload.get("anggota") and payload.get("nomor_kk") and skor >= 0.8):
            lengkap = False
            break
    if lengkap:
        return "selesai"
    if any(payload.get("anggota") or payload.get("nik") for _, payload in terbaik.values()):
        return "sebagian"
    return "gagal"
