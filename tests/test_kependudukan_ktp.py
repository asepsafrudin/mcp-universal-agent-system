"""Uji parser KTP dan rekonstruksi baris OCR."""

from __future__ import annotations

import sys
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import ocr  # noqa: E402
from scripts.ops.kependudukan.ekstraksi import Kata  # noqa: E402
from scripts.ops.kependudukan.ktp import parse_ktp  # noqa: E402

CONTOH_KTP = """PROVINSI JAWA BARAT
KABUPATEN BEKASI
NIK : 3216151203450001
Nama : VERO SAPUTRA
Tempat/Tgl Lahir : BEKASI, 12-03-1995
Jenis Kelamin : LAKI-LAKI    Gol. Darah : O
Alamat : KP. TELENG NO. 132
RT/RW : 004/003
Kel/Desa : KARANGBARU
Kecamatan : CIKARANG UTARA
Agama : ISLAM
Status Perkawinan : KAWIN TERCATAT
Pekerjaan : KARYAWAN SWASTA
Kewarganegaraan : WNI
Berlaku Hingga : SEUMUR HIDUP
"""


def test_parse_ktp_lengkap() -> None:
    hasil = parse_ktp(CONTOH_KTP)

    assert hasil["nik"] == "3216151203450001"
    assert hasil["nama"] == "VERO SAPUTRA"
    assert hasil["tempat_lahir"] == "BEKASI"
    assert hasil["tanggal_lahir"] == "1995-03-12"
    assert hasil["jenis_kelamin"] == "LAKI-LAKI"
    assert hasil["golongan_darah"] == "O"
    assert hasil["alamat"] == "KP. TELENG NO. 132"
    assert (hasil["rt"], hasil["rw"]) == ("004", "003")
    assert hasil["desa_kelurahan"] == "KARANGBARU"
    assert hasil["kecamatan"] == "CIKARANG UTARA"
    assert hasil["agama"] == "ISLAM"
    assert hasil["status_perkawinan"] == "KAWIN TERCATAT"
    assert hasil["kewarganegaraan"] == "WNI"
    assert hasil["skor"] >= 0.8


def test_parse_ktp_tanpa_kolom() -> None:
    hasil = parse_ktp("NIK 3216151203450001\nNama VERO SAPUTRA\nJenis Kelamin PEREMPUAN")

    assert hasil["nik"] == "3216151203450001"
    assert hasil["nama"] == "VERO SAPUTRA"
    assert hasil["jenis_kelamin"] == "PEREMPUAN"


def test_teks_baris_menggabungkan_kata_per_baris() -> None:
    kata = [
        Kata("SUPRIYADI", 40, 10, 8),
        Kata("3215050803920004", 120, 11, 8),
        Kata("ESTI", 50, 30, 8),
        Kata("YUNITA", 90, 31, 8),
    ]

    teks = ocr._teks_baris(kata)

    assert teks.splitlines() == ["SUPRIYADI 3215050803920004", "ESTI YUNITA"]
