"""Uji penilaian mutu per halaman (adopsi fidelity pipeline paparan)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db, mutu  # noqa: E402


def _tambah(koneksi, dok_id: str, halaman: int, payload: dict, skor: float) -> None:
    koneksi.execute(
        "INSERT INTO dokumen (dokumen_id, nama_berkas, mime_type, jenis, status_ekstraksi) "
        "VALUES (?, ?, 'application/pdf', 'KK', 'sebagian')",
        (dok_id, f"{dok_id}.pdf"),
    )
    koneksi.execute(
        "INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas) "
        "VALUES (?, ?, 'kk', 'ocr_doctr', ?, ?)",
        (dok_id, halaman, json.dumps(payload), skor),
    )


def test_nik_valid_memakai_kode_provinsi() -> None:
    assert mutu._nik_valid("3201010101010001")
    assert not mutu._nik_valid("0216006002720001")
    assert not mutu._nik_valid("123")
    assert not mutu._nik_valid(None)


def test_status_halaman_dan_rekap(tmp_path: Path) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        _tambah(koneksi, "baik", 1, {
            "nomor_kk": "3201010101010001",
            "anggota": [{"nama": "BUDI", "nik": "3201010101010001"},
                        {"nama": "SARI", "nik": "3201010101010002"}],
        }, 0.9)
        _tambah(koneksi, "header", 1, {"nomor_kk": "3201010101010002", "anggota": []}, 0.0)
        _tambah(koneksi, "kosong", 1, {"nomor_kk": None, "anggota": []}, 0.0)
        _tambah(koneksi, "rendah", 1, {
            "nomor_kk": "3201010101010003",
            "anggota": [{"nama": "CUCI", "nik": "3201010101010004"}],
        }, 0.4)
        koneksi.commit()

        daftar = mutu.nilai_halaman(koneksi)

    status = {h.dokumen_id: h.status for h in daftar}
    assert status == {
        "baik": "baik",
        "header": "header_only",
        "kosong": "kosong",
        "rendah": "skor_rendah",
    }

    rekap = mutu.rekap(daftar)
    assert rekap["halaman"] == 4
    assert rekap["anggota"] == 3
    assert rekap["nik_valid"] == 3
    assert len(rekap["lemah"]) == 3
