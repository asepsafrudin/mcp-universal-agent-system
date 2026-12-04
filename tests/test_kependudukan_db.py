"""Uji fondasi database kependudukan (scripts/ops/kependudukan)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db  # noqa: E402


@pytest.fixture()
def jalur_db(tmp_path: Path) -> Path:
    return tmp_path / "kependudukan.db"


def test_inisialisasi_membuat_seluruh_objek_skema(jalur_db: Path) -> None:
    hasil = db.inisialisasi(jalur_db)

    assert hasil.dibuat_baru is True
    assert hasil.versi_skema == db.VERSI_SKEMA
    assert hasil.jumlah_tabel == len(db.TABEL_WAJIB)
    assert hasil.jumlah_view == len(db.VIEW_WAJIB)
    assert db.verifikasi(jalur_db) == []


def test_inisialisasi_idempoten(jalur_db: Path) -> None:
    db.inisialisasi(jalur_db)
    kedua = db.inisialisasi(jalur_db)

    assert kedua.dibuat_baru is False
    assert db.verifikasi(jalur_db) == []


def test_nomor_kk_harus_16_digit(jalur_db: Path) -> None:
    db.inisialisasi(jalur_db)
    with db.sambung(jalur_db) as koneksi, pytest.raises(sqlite3.IntegrityError):
        koneksi.execute("INSERT INTO kk (nomor_kk, kepala_keluarga) VALUES ('123', 'UJI')")


def test_jenis_dokumen_dibatasi(jalur_db: Path) -> None:
    db.inisialisasi(jalur_db)
    with db.sambung(jalur_db) as koneksi, pytest.raises(sqlite3.IntegrityError):
        koneksi.execute(
            "INSERT INTO dokumen (dokumen_id, nama_berkas, mime_type, jenis) "
            "VALUES ('x', 'x.pdf', 'application/pdf', 'AKTA')"
        )


def test_foreign_key_anggota_ke_kk(jalur_db: Path) -> None:
    db.inisialisasi(jalur_db)
    with db.sambung(jalur_db) as koneksi, pytest.raises(sqlite3.IntegrityError):
        koneksi.execute("INSERT INTO anggota (nama, nomor_kk) VALUES ('UJI', '9999999999999999')")


def test_view_duplikat_nik_menemukan_pengulangan(jalur_db: Path) -> None:
    db.inisialisasi(jalur_db)
    with db.sambung(jalur_db) as koneksi:
        for nomor in ("3201010101010001", "3201010101010002"):
            koneksi.execute("INSERT INTO kk (nomor_kk, kepala_keluarga) VALUES (?, 'UJI')", (nomor,))
        koneksi.execute(
            "INSERT INTO anggota (nik, nama, nomor_kk, urutan) VALUES ('3201010101010003', 'A', ?, 1)",
            ("3201010101010001",),
        )
        koneksi.execute(
            "INSERT INTO anggota (nik, nama, nomor_kk, urutan) VALUES ('3201010101010003', 'B', ?, 1)",
            ("3201010101010002",),
        )
        baris = koneksi.execute("SELECT * FROM v_duplikat_nik").fetchall()

    assert len(baris) == 1
    assert baris[0]["nik"] == "3201010101010003"
    assert baris[0]["jumlah_kk"] == 2


def test_migrasi_metode_ocr_mempertahankan_data(jalur_db: Path) -> None:
    ddl_lama = db._skema_tabel("dokumen").replace(
        "'ocr_easyocr', 'ocr_tesseract', ", ""
    ).replace("CREATE TABLE IF NOT EXISTS dokumen", "CREATE TABLE dokumen", 1)
    with sqlite3.connect(jalur_db) as koneksi:
        koneksi.executescript(ddl_lama)
        koneksi.execute(
            "INSERT INTO dokumen (dokumen_id, nama_berkas, mime_type, jenis, status_ekstraksi) "
            "VALUES ('lama', 'a.pdf', 'application/pdf', 'KK', 'selesai')"
        )

    db.inisialisasi(jalur_db)

    with db.sambung(jalur_db) as koneksi:
        sql = koneksi.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'dokumen'"
        ).fetchone()["sql"]
        jumlah = koneksi.execute("SELECT COUNT(*) FROM dokumen").fetchone()[0]

    assert "ocr_easyocr" in sql
    assert jumlah == 1
    assert list(jalur_db.parent.glob("*.bak-*"))
