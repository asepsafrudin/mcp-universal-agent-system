"""Uji normalisasi keluaran VLM RunPod menjadi payload registri."""

from __future__ import annotations

import sys
from pathlib import Path

AKAR_REPO = Path(__file__).resolve().parents[1]
if str(AKAR_REPO) not in sys.path:
    sys.path.insert(0, str(AKAR_REPO))

from scripts.ops.kependudukan import vlm  # noqa: E402

CONTOH = {
    "nomor_kk": "3216 0829 0318 0008",
    "kepala_keluarga": "yusup suprianto",
    "alamat": "perum kirana cikarang blok e 8/37",
    "rt": "008",
    "rw": "021",
    "desa_kelurahan": "telagamurni",
    "kecamatan": "cikarang barat",
    "kabupaten_kota": "bekasi",
    "provinsi": "jawa barat",
    "kode_pos": "",
    "anggota": [
        {
            "nama": "YUSUP SUPRIANTO",
            "nik": "332901 150791 0005",
            "jenis_kelamin": "LAKI-LAKI",
            "tempat_lahir": "BREBES",
            "tanggal_lahir": "15-07-1991",
            "agama": "ISLAM",
            "pendidikan": "SLTA/SEDERAJAT",
            "pekerjaan": "WIRASWASTA",
            "golongan_darah": "",
            "status_perkawinan": "KAWIN",
            "status_hubungan": "KEPALA KELUARGA",
            "nama_ayah": "DASYANTO",
            "nama_ibu": "RUSTIAH",
        },
        {"nama": "", "nik": ""},
    ],
}


def test_ambil_json_membersihkan_pagar_kode() -> None:
    teks = '```json\n{"nomor_kk": "3201010101010001"}\n```'

    assert vlm._ambil_json(teks)["nomor_kk"] == "3201010101010001"


def test_normalisasi_keluaran_vlm() -> None:
    hasil = vlm.normalisasi(CONTOH)

    assert hasil["nomor_kk"] == "3216082903180008"
    assert hasil["kepala_keluarga"] == "YUSUP SUPRIANTO"
    assert hasil["desa_kelurahan"] == "TELAGAMURNI"
    assert hasil["kecamatan"] == "CIKARANG BARAT"
    assert len(hasil["anggota"]) == 1

    anggota = hasil["anggota"][0]
    assert anggota["nik"] == "3329011507910005"
    assert anggota["tanggal_lahir"] == "1991-07-15"
    assert anggota["jenis_kelamin"] == "LAKI-LAKI"
    assert anggota["agama"] == "ISLAM"
    assert anggota["pekerjaan"] == "WIRASWASTA"
    assert anggota["status_hubungan"] == "KEPALA KELUARGA"
    assert hasil["skor"] >= 0.9


def test_normalisasi_menolak_json_tanpa_anggota_valid() -> None:
    hasil = vlm.normalisasi({"nomor_kk": "123", "anggota": [{"nama": ""}]})

    assert hasil["nomor_kk"] is None
    assert hasil["anggota"] == []
    assert hasil["skor"] == 0.0
