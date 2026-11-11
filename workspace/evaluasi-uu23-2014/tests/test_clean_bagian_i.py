"""TASK-260: regresi klasifikator Bagian I (label, instruksi, restatement)."""

import importlib.util
from pathlib import Path

import pytest

BASE = Path("/home/aseps/MCP")
SCRIPT = BASE / "workspace/evaluasi-uu23-2014/scripts/clean_bagian_i.py"


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("clean_i_260", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def baseline(mod):
    return mod.load_baseline()


def test_strip_label_melepas_judul(mod):
    t = mod.strip_label("**Komitmen Pengawasan Berkelanjutan:** Perlunya komitmen konsisten Pemerintah Pusat")
    assert t.startswith("Perlunya komitmen")


def test_strip_label_tidak_melepas_rujukan_pasal(mod):
    t = mod.strip_label("Pasal 240: Penyusunan rancangan Perda dilakukan berdasarkan program")
    assert t.startswith("Pasal 240")


def test_cue_rekomendasi_setelah_label(mod):
    assert mod.classify("Komitmen Pengawasan Berkelanjutan: Perlunya komitmen konsisten Pemerintah Pusat, "
                        "Provinsi, dan Kabupaten/Kota dalam melakukan pembinaan dan pengawasan.") == "rekomendasi"


def test_rujukan_pasal_saja_bukan_normatif(mod):
    teks = ("Kepastian Penganggaran APBN: Pengaturan yang lebih komprehensif terkait pelaksanaan urusan "
            "pemerintahan umum di kecamatan (Pasal 225 dan 226) serta kepastian penyaluran anggaran.")
    assert mod.classify(teks, pasal="225") != "normatif"


def test_instruksi_penyusunan(mod):
    assert mod.classify("Tambahkan ayat yang memuat keharusan pemerintah daerah melakukan "
                        "pengharmonisasian, pembulatan, dan pemantapan konsepsi rancangan perda.") == "instruksi"
    assert mod.classify("Menambahkan klausul karakteristik wilayah: Menjadikan karakteristik daerah "
                        "kepulauan sebagai kriteria afirmatif dasar.") == "instruksi"


def test_instruksi_yang_memuat_teks_definisi_tetap_normatif(mod):
    teks = ("Tambahkan angka 51, 52, dan 53 Angka (51) Layanan Pemerintahan Digital adalah penyelenggaraan "
            "layanan publik dan administrasi pemerintahan yang menggunakan teknologi informasi.")
    assert mod.classify(teks) == "normatif"


def test_instruksi_dengan_teks_ayat_bernomor_tetap_normatif(mod):
    teks = ("Mengubah ayat (2) dan ayat (3) menjadi: (2) Kepala Daerah menyampaikan laporan keterangan "
            "pertanggungjawaban kepada DPRD dalam rapat paripurna.")
    assert mod.classify(teks) == "normatif"

    teks2 = ("Menambahkan Pasal 13A (Baru): (1) Pemerintah Pusat memberikan kebijakan afirmatif kepada "
             "daerah kepulauan dan daerah perbatasan.")
    assert mod.classify(teks2) == "normatif"


def test_menambahkan_penjelasan_pasal_tetap_normatif(mod):
    teks = ("Menambahkan Penjelasan Pasal 10: Memberikan penegasan bahwa Daerah dapat memberikan bantuan "
            "hibah dan insentif kegiatan keagamaan.")
    assert mod.classify(teks) == "normatif"


def test_draft_tanpa_cue_tetap_hitl(mod):
    teks = ("Keanggotaan Forkopimda Provinsi dan Forkopimda Kabupaten/kota terdiri atas Wakil Kepala Daerah, "
            "Pimpinan DPRD, Pimpinan Kepolisian, Pimpinan Kejaksaan dan pimpinan satuan teritorial TNI.")
    assert mod.classify(teks, pasal="26") == "ambigu"


def test_tidak_melepas_kepala_meliputi(mod):
    t = mod.strip_label("Urusan Pemerintahan Wajib yang berkaitan dengan Pelayanan Dasar meliputi: "
                        "a. pendidikan; b. kesehatan.")
    assert t.startswith("Urusan Pemerintahan Wajib")


def test_kutip_naskah_plus_butir_baru_bukan_restatement(mod, baseline):
    teks = ("Urusan Pemerintahan Wajib yang berkaitan dengan Pelayanan Dasar meliputi: a. pendidikan; "
            "b. kesehatan; c. pekerjaan umum dan penataan ruang; d. perumahan rakyat dan kawasan permukiman; "
            "e. ketenteraman, ketertiban umum, dan pelindungan masyarakat; f. sosial; dan "
            "g. kependudukan dan pembangunan keluarga.")
    assert mod.classify(teks, baseline, "12") != "restatement-kandidat"


def test_clean_label_tidak_menyisakan_pecahan_angka(mod):
    teks = ("Pasal 11-14 Tambahan pengaturan bahwa urusan konkuren harus mempertimbangkan karakteristik "
            "komoditas strategis daerah.")
    assert mod.clean_label(teks) == teks


def test_restatement_pasal_250(mod, baseline):
    teks = ("Perda: Perda yang dibuat oleh daerah tidak boleh bertentangan dengan ketentuan peraturan "
            "perundang-undangan yang lebih tinggi tingkatannya dan kepentingan umum.")
    assert mod.classify(teks, baseline, "250") == "restatement-kandidat"


def test_bukan_restatement_untuk_amandemen(mod, baseline):
    teks = ("Keanggotaan Forkopimda Provinsi dan Forkopimda Kabupaten/kota terdiri atas Wakil Kepala Daerah, "
            "Pimpinan DPRD, Pimpinan Kepolisian, Pimpinan Kejaksaan dan pimpinan satuan teritorial TNI, "
            "Pimpinan Pengadilan Negeri, dan Pimpinan Badan Intelijen di Daerah.")
    assert mod.classify(teks, baseline, "26") != "restatement-kandidat"


def test_pasal_number(mod):
    assert mod.pasal_number("Pasal 250 ayat (1)") == "250"
    assert mod.pasal_number(None) is None
