"""Tes regresi kebocoran substansi (label `acara` & kolom E).

Kasus nyata (2026-11-29): baris Nota Kesepahaman Kemendagri–ADINKES memuat
kalimat penutup surat ("Kami sangat mengharapkan kehadiran…") di dalam kolom A/E,
dan substansi terpotong di tengah kata ("ADINKE").
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "sikerja"))
sys.path.insert(0, str(REPO_ROOT / "workspace" / "sikerja_kemendagri"))

import build_laporan_dataset as DS  # noqa: E402
import build_raw_index as IDX  # noqa: E402

SURAT = (
    "Dengan Hormat, Sehubungan dengan rencana perpanjangan Nota Kesepahaman antara "
    "Kementerian Dalam Negeri dengan Asosiasi Dinas Kesehatan Seluruh Indonesia (ADINKES) "
    "tentang Sinergitas Dalam Pelaksanaan Tugas dan Fungsi Kementerian Dalam Negeri dengan "
    "ADINKES dalam Pembangunan Kesehatan, serta menindaklanjuti pertemuan yang telah "
    "dilaksanakan di Kementerian Dalam Negeri, ADINKES bermaksud menyelenggarakan "
    "pertemuan lanjutan. Kami sangat mengharapkan kehadiran dan partisipasi aktif "
    "Bapak/Ibu dalam pertemuan ini."
)


def test_substansi_berhenti_sebelum_kalimat_penutup():
    klausa = IDX.cari_substansi(SURAT)
    assert klausa.startswith("Sehubungan dengan rencana perpanjangan")
    assert "mengharapkan" not in klausa.lower()
    assert "bapak/ibu" not in klausa.lower()


def test_potong_rapi_tidak_memutus_kata():
    teks = "a" * 290 + " ADINKES dalam Pembangunan Kesehatan"
    hasil = IDX.potong_rapi(teks, batas=300)
    assert not hasil.endswith("ADINKE")
    assert len(hasil) <= 300


def test_label_acara_tidak_menyerap_kalimat_penutup():
    baris = [
        "acara : Pembahasan dan Pemberian Masukan terhadap Nota Kesepahaman Kemendagri dengan ADINKES "
        "Kami sangat mengharapkan kehadiran dan partisipasi aktif Bapak/Ibu dalam pertemuan ini"
    ]
    rapi = " ".join(baris)
    nilai = IDX.label_pertama(IDX._RE_LABEL_ACARA, rapi, minimal=8)
    assert "mengharapkan" not in nilai.lower()
    assert nilai.lower().endswith("adinkes")


def test_tentang_dilengkapi_dan_tanpa_kata_gantung():
    kegiatan = "Pembahasan Nota Kesepahaman Kemendagri dengan ADINKES"
    substansi = (
        "Sehubungan dengan rencana perpanjangan Nota Kesepahaman tentang Sinergitas Dalam "
        "Pelaksanaan Tugas dan Fungsi Kementerian Dalam Negeri dengan ADINKES dalam Pembangunan "
        "Kesehatan, serta menindaklanjuti pertemuan"
    )
    hasil = DS.lengkapi_tentang(kegiatan, substansi)
    assert " tentang " in hasil.lower()
    assert not hasil.lower().endswith((" dalam", " dengan", " dan"))


def test_kolom_e_tidak_menggabung_dua_kalimat_dengan_koma():
    a = "Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan"
    d = (
        "Pembahasan Nota Kesepahaman Kemendagri dengan ADINKES. Sehubungan dengan rencana "
        "perpanjangan nota kesepahaman tersebut"
    )
    e, _ = DS.buat_e(1, a, d, None, "1356/ADINKES/XI/2026", "Sekretariat Jenderal")
    assert ". Sehubungan dengan" in e
    assert ", sehubungan dengan" not in e
