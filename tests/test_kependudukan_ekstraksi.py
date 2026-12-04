"""Uji ekstraksi Tier 0 KK: parser teks, pemulihan OCR, dan pembacaan CSV."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import ekstraksi as ex  # noqa: E402
from scripts.ops.kependudukan import tier0  # noqa: E402

CONTOH_KK = """Nama Kepala Keluarga
: ARIF MUHAMMAD MUNGGARAN
Desa/Kelurahan
: SUKAASIH
Alamat
: PERUM GRIYA HASANAH BLOK C NO.10
Kecamatan
: SUKATANI
RT/RW
: 001/001
Kabupaten/Kota
: BEKASI
Kode Pos
: 17530
Provinsi
: JAWA BARAT
No
Nama Lengkap
NIK
Jenis
Kelamin
Tempat Lahir
Tanggal
Lahir
Agama
Pendidikan
Jenis Pekerjaan
Golongan
Darah
(1)
(2)
(3)
(4)
(5)
(6)
(7)
(8)
(9)
1
ARIF MUHAMMAD MUNGGARAN
3217081303960014
LAKI-LAKI
SUKABUMI
13-03-1996
ISLAM
SLTA/SEDERAJAT
KARYAWAN SWASTA
TIDAK TAHU
2
-
-
-
-
-
-
-
-
-
"""


def test_tanggal_iso_menerima_pemisah_kotor_dan_iso() -> None:
    assert ex.tanggal_iso("24·-02-2025") == "2025-02-24"
    assert ex.tanggal_iso("15~06~1995") == "1995-06-15"
    assert ex.tanggal_iso("1996-04-30") == "1996-04-30"
    assert ex.tanggal_iso("45-13-2020") is None
    assert ex.tanggal_iso("bukan tanggal") is None


def test_jenis_kelamin_varian_ocr() -> None:
    assert ex.jenis_kelamin("LAKI-LAKI") == "LAKI-LAKI"
    assert ex.jenis_kelamin("LAKl·LAKI") == "LAKI-LAKI"
    assert ex.jenis_kelamin("PEREMPUAN") == "PEREMPUAN"
    assert ex.jenis_kelamin("BEKASI") is None


def test_alias_memulihkan_agama_dan_pekerjaan_berisik() -> None:
    assert ex._alias("agama", "!SLAM") == "ISLAM"
    assert ex._alias("agama", "ISL/\\M") == "ISLAM"
    assert ex._alias("pekerjaan", "BEUJM/TIDAI< BEKERJA") == "BELUM/TIDAK BEKERJA"
    assert ex._alias("golongan_darah", "TL~AK TAHU") == "TIDAK TAHU"


def test_parse_baris_teks_dokumen_digital() -> None:
    hasil = ex.parse_baris_teks(CONTOH_KK)

    assert hasil.metode == "baris_teks"
    assert hasil.kepala_keluarga == "ARIF MUHAMMAD MUNGGARAN"
    assert hasil.desa_kelurahan == "SUKAASIH"
    assert hasil.kecamatan == "SUKATANI"
    assert (hasil.rt, hasil.rw) == ("001", "001")
    assert len(hasil.anggota) == 1

    anggota = hasil.anggota[0]
    assert anggota["nama"] == "ARIF MUHAMMAD MUNGGARAN"
    assert anggota["nik"] == "3217081303960014"
    assert anggota["jenis_kelamin"] == "LAKI-LAKI"
    assert anggota["tempat_lahir"] == "SUKABUMI"
    assert anggota["tanggal_lahir"] == "1996-03-13"
    assert anggota["agama"] == "ISLAM"
    assert anggota["pekerjaan"] == "KARYAWAN SWASTA"
    assert anggota["golongan_darah"] == "TIDAK TAHU"
    assert hasil.skor == pytest.approx(1.0)


def test_anggota_dari_nilai_baris_menyatu() -> None:
    entri = ex._anggota_dari_nilai([
        "VERONIKA BR SIHOTANG",
        "1205066904010008",
        "PEREMPUAN SELAYANG",
        "29-04-2001",
        "KATHOLIK",
        "SLTA/SEDERAJAT",
        "BELUM/TIDAK BEKERJA",
        "TIDAK TAHU",
    ])

    assert entri["jenis_kelamin"] == "PEREMPUAN"
    assert entri["tempat_lahir"] == "SELAYANG"
    assert entri["tanggal_lahir"] == "2001-04-29"
    assert entri["pendidikan"] == "SLTA/SEDERAJAT"
    assert entri["pekerjaan"] == "BELUM/TIDAK BEKERJA"


def test_tabel_teks_berhenti_di_header_kedua() -> None:
    baris = ["1", "A", "3216091808200011", "LAKI-LAKI", "BEKASI", "01-01-2000", "ISLAM",
             "SLTA/SEDERAJAT", "KARYAWAN SWASTA", "O", "No", "Status", "Perkawinan"]
    hasil = ex._tabel_teks(baris)

    assert len(hasil) == 1
    assert hasil[0]["nama"] == "A"


def test_baca_csv_mengelompokkan_rumah_tangga(tmp_path: Path) -> None:
    jalur = tmp_path / "data.csv"
    jalur.write_text(
        '"No","Nama Lengkap","NIK","Jenis Kelamin","Tempat Lahir","Tanggal Lahir",'
        '"Agama","Pendidikan","Jenis Pekerjaan","Golongan Darah","Status Perkawinan",'
        '"Tanggal Perkawinan","Status Hubungan Dalam Keluarga","Kewarganegaraan",'
        '"No. Paspor","No. KITAP","Ayah","Ibu"\n'
        '"1","BUDI","3216010101010001","LAKI-LAKI","BEKASI","01-01-1990","ISLAM",'
        '"SLTA/SEDERAJAT","KARYAWAN SWASTA","O","KAWIN TERCATAT","01-01-2015",'
        '"KEPALA KELUARGA","WNI","","","AYAH BUDI","IBU BUDI"\n'
        '"2","SARI","3216010101010002","PEREMPUAN","BEKASI","02-02-1992","ISLAM",'
        '"SLTA/SEDERAJAT","MENGURUS RUMAH TANGGA","B","KAWIN TERCATAT","01-01-2015",'
        '"ISTRI","WNI","","","AYAH SARI","IBU SARI"\n'
        '"1","JOKO","3216010101010003","LAKI-LAKI","BEKASI","03-03-1993","ISLAM",'
        '"SLTP/SEDERAJAT","WIRASWASTA","A","BELUM KAWIN","","KEPALA KELUARGA","WNI","","","",""\n',
        encoding="utf-8",
    )

    rumah = tier0.baca_csv(jalur)

    assert len(rumah) == 2
    assert rumah[0]["kepala_keluarga"] == "BUDI"
    assert [a["nama"] for a in rumah[0]["anggota"]] == ["BUDI", "SARI"]
    assert rumah[0]["anggota"][0]["tanggal_lahir"] == "1990-01-01"
    assert rumah[0]["anggota"][1]["status_hubungan"] == "ISTRI"
    assert rumah[1]["kepala_keluarga"] == "JOKO"


PUSTAKA = AKAR_REPO / "storage/admin_data/gdrive_kk_cache/raw"


@pytest.mark.skipif(not PUSTAKA.exists(), reason="cache Drive tidak tersedia")
def test_parse_koordinat_scan_nyata() -> None:
    import fitz

    berkas = sorted(PUSTAKA.glob("*img09082025_0002.pdf"))
    if not berkas:
        pytest.skip("berkas contoh tidak ada di cache")

    with fitz.open(berkas[0]) as dokumen:
        hasil = ex.parse_halaman(dokumen[0])

    assert hasil.metode == "koordinat"
    assert hasil.nomor_kk == "3216091808200011"
    assert hasil.kepala_keluarga == "SUPRIYADI"
    assert len(hasil.anggota) == 4
    assert hasil.anggota[-1]["nik"] == "3215050803920004"
    assert hasil.anggota[-1]["tanggal_lahir"] == "1992-03-08"
