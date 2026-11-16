"""
Unit tests untuk Modul PUU Register & Smart Numbering Engine (Blok Khusus 501+).
"""
import pytest
from servers.office.tools.puu_register_tools import (
    infer_kode_klasifikasi,
    allocate_nomor_sync,
    query_register_sync,
)


def test_infer_kode_klasifikasi():
    """Uji inferensi kode klasifikasi Permendagri 83/2022 dari teks perihal."""
    # Telaahan hukum / Keputusan Menteri / SK KPA
    assert infer_kode_klasifikasi("Telaahan Staf Pembentukan Tim Penilai PIPK") == "100.4.3"
    assert infer_kode_klasifikasi("Net/Konsep Keputusan Menteri Dalam Negeri") == "100.4.3"
    assert infer_kode_klasifikasi("Draf SK KPA Tim Kerja") == "100.4.3"

    # Rancangan UU / PP / Perpres / Perda
    assert infer_kode_klasifikasi("Penyusunan Rancangan Undang-Undang Daerah Kepulauan") == "100.4.2.1"
    assert infer_kode_klasifikasi("Harmonisasi RPP Tata Kelola Perkotaan") == "100.4.2.2"
    assert infer_kode_klasifikasi("Pembahasan RPerpres Pengembangan Wilayah") == "100.4.2.3"
    assert infer_kode_klasifikasi("Evaluasi Ranperda RTRW Provinsi") == "100.4.2.4"

    # Surat Edaran / Instruksi
    assert infer_kode_klasifikasi("Surat Edaran Menteri tentang Pengendalian Inflasi") == "100.4.4.1"

    # Kerja Sama / MoU
    assert infer_kode_klasifikasi("Nota Kesepahaman (MoU) antara Kemendagri dan Apindo") == "100.4.7.1"

    # Rapat / Notula
    assert infer_kode_klasifikasi("Laporan Hasil Rapat Koordinasi Teknis Bangda") == "000.1.5"

    # Kepegawaian / Cuti
    assert infer_kode_klasifikasi("Permohonan Cuti Tahunan Pegawai PUU") == "800.1.11.5"


def test_allocate_nomor_block_501():
    """Uji alokasi nomor atomik dimulai dari blok 501."""
    res1 = allocate_nomor_sync(
        hal="Uji Coba Alokasi Nomor Register Mesin AI Pertama",
        tujuan="Sekretaris Ditjen Bina Pembangunan Daerah",
        jenis_naskah="Nota Dinas",
        tahun=2099,
        start_range=501,
    )

    assert res1["status"] == "success"
    assert res1["nomor_urut"] >= 501
    assert res1["kode_klasifikasi"] == "100.4.3"
    assert res1["nomor_lengkap"] == f"100.4.3/{res1['nomor_urut']}/PUU"
    assert res1["audit_id"] == f"REG-2099-PUU-{res1['nomor_urut']}"
    assert res1["jalur"] == "BLOK_501"

    # Alokasi kedua harus bertambah urut (+1)
    res2 = allocate_nomor_sync(
        hal="Uji Coba Alokasi Kedua RUU Daerah Kepulauan",
        tujuan="Sekretaris Ditjen Bina Pembangunan Daerah",
        jenis_naskah="Nota Dinas",
        tahun=2099,
        start_range=501,
    )
    assert res2["nomor_urut"] == res1["nomor_urut"] + 1
    assert res2["kode_klasifikasi"] == "100.4.2.1"
    assert res2["nomor_lengkap"] == f"100.4.2.1/{res2['nomor_urut']}/PUU"


def test_query_register_puu():
    """Uji pencarian pada buku register digital PUU."""
    res = query_register_sync(tahun=2099, limit=10)
    assert "count" in res
    assert res["count"] >= 2
    assert len(res["registers"]) >= 2

    # Cari kata kunci spesifik
    search_res = query_register_sync(tahun=2099, query="RUU Daerah Kepulauan")
    assert search_res["count"] >= 1
    assert any("RUU Daerah Kepulauan" in r["hal"] for r in search_res["registers"])
