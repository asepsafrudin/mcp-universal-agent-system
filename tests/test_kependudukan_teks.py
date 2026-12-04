"""Uji audit kualitas teks hasil ekstraksi."""

from __future__ import annotations

import sys
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import db, teks  # noqa: E402


def test_validator_nama() -> None:
    assert teks.periksa_nama("BUDI SANTOSO") == []
    assert teks.periksa_nama("AKL'AD NASIR") == []
    assert teks.periksa_nama("BUDI 123")[0][0] == "peringatan"
    assert teks.periksa_nama("BUDI  SANTOSO")[0][0] == "info"
    assert any(t[0] == "info" for t in teks.periksa_nama("BUDI A SANTOSO"))


def test_validator_wilayah_dan_tanggal() -> None:
    assert teks.periksa_wilayah("KAB. BEKASI", "kabupaten_kota") == []
    assert teks.periksa_wilayah("PER(MPUAN", "tempat_lahir")[0][0] == "peringatan"
    assert teks.periksa_tanggal("1995-06-15", "tanggal_lahir") == []
    assert teks.periksa_tanggal("15-06-1995", "tanggal_lahir")[0][0] == "kritis"
    assert teks.periksa_tanggal("2026-13-40", "tanggal_lahir")[0][0] == "kritis"


def test_audit_menemukan_noise_pada_tabel(tmp_path: Path) -> None:
    jalur = tmp_path / "kependudukan.db"
    db.inisialisasi(jalur)
    with db.sambung(jalur) as koneksi:
        koneksi.execute(
            "INSERT INTO kk (nomor_kk, kepala_keluarga, alamat, desa_kelurahan, kecamatan) "
            "VALUES ('3201010101010001', 'BUDI 123', 'JL. MAWAR 1', '•SUKADARMA', 'SUKATANI')"
        )
        koneksi.execute(
            "INSERT INTO anggota (nama, nik, tempat_lahir, tanggal_lahir, nomor_kk, urutan) "
            "VALUES ('SARI', '3201010101010002', 'PER(MPUAN', '1995-06-15', "
            "'3201010101010001', 1)"
        )
        koneksi.commit()

        daftar = teks.audit(koneksi)

    field = {(t.tabel, t.field) for t in daftar}
    assert ("kk", "kepala_keluarga") in field
    assert ("kk", "desa_kelurahan") in field
    assert ("anggota", "tempat_lahir") in field
    rekap = teks.rekap(daftar)
    assert rekap["temuan"] >= 3
