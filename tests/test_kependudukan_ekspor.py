"""Uji ekspor XLSX registri kependudukan."""

from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db, ekspor  # noqa: E402


def test_kunci_unik_memberi_akhiran() -> None:
    kunci, duplikat = ekspor._kunci_unik(["BUDI", "SARI", "BUDI", "BUDI"])

    assert kunci == ["BUDI", "SARI", "BUDI (2)", "BUDI (3)"]
    assert duplikat == 2


def test_ekspor_xlsx_terstruktur(tmp_path: Path) -> None:
    jalur_db = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur_db)
    with db.sambung(jalur_db) as koneksi:
        for nomor, kepala, anggota in (
            ("3201010101010001", "BUDI", [("BUDI", "3201010101010001", "KEPALA KELUARGA")]),
            ("3201010101010002", "SARI", [("SARI", "3201010101010002", "KEPALA KELUARGA"),
                                          ("BUDI", "3201010101010003", "ANAK")]),
        ):
            koneksi.execute(
                "INSERT INTO kk (nomor_kk, kepala_keluarga, desa_kelurahan, kecamatan) "
                "VALUES (?, ?, 'SUKAASIH', 'SUKATANI')",
                (nomor, kepala),
            )
            for urutan, (nama, nik, status) in enumerate(anggota, start=1):
                koneksi.execute(
                    "INSERT INTO anggota (nama, nik, nomor_kk, urutan, status_hubungan) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (nama, nik, nomor, urutan, status),
                )
        koneksi.execute(
            "INSERT INTO ktp (nik, nama, skor_kualitas) VALUES ('3201010101010001', 'BUDI', 0.8)"
        )
        koneksi.execute(
            "INSERT INTO temuan_kualitas (nomor_kk, kategori, tingkat, detail) "
            "VALUES ('3201010101010001', 'field_kosong', 'info', 'alamat tidak terisi')"
        )
        koneksi.commit()

    jalur_xlsx = tmp_path / "ekspor.xlsx"
    hasil = ekspor.jalankan(jalur_xlsx, jalur_db=jalur_db)

    assert hasil.jalur == jalur_xlsx and hasil.penduduk == 3
    assert hasil.nama_duplikat == 1

    buku = load_workbook(jalur_xlsx)
    assert buku.sheetnames == [
        "Ringkasan", "Penduduk", "Kartu Keluarga", "KTP", "Temuan",
        "Kualitas Halaman", "Kualitas Teks",
    ]

    penduduk = buku["Penduduk"]
    assert penduduk.cell(1, 1).value == "Nama Penduduk (kunci)"
    nama = [penduduk.cell(r, 1).value for r in range(2, penduduk.max_row + 1)]
    assert nama == ["BUDI", "BUDI (2)", "SARI"]
    assert penduduk.freeze_panes == "A2"

    kartu = buku["Kartu Keluarga"]
    assert kartu.cell(1, 1).value == "Nomor KK"
    assert kartu.max_row == 3

    assert buku["KTP"].cell(2, 1).value == "3201010101010001"
    assert buku["Temuan"].cell(2, 1).value == "field_kosong"
    assert buku["Ringkasan"]["A1"].value == "DATABASE KEPENDUDUKAN"
