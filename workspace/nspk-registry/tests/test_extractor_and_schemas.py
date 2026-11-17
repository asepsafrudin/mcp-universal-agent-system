"""
workspace/nspk-registry/tests/test_extractor_and_schemas.py
Unit tests untuk klasifikasi klausul LegalPdfExtractor, kontrak Pydantic schemas, dan regex jenis regulasi.
"""

import re
import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from models.schemas import (  # noqa: E402
    JenisRegulasi,
    NspkRegulasiCreate,
    NspkRegulasiResponse,
    StatusKeberlakuan,
)
from nspk_core.extractor.legal_pdf_extractor import LegalPdfExtractor  # noqa: E402


def test_classify_kewenangan():
    assert (
        LegalPdfExtractor.classify_kewenangan("Menteri menetapkan pedoman nasional.")
        == "PUSAT"
    )
    assert (
        LegalPdfExtractor.classify_kewenangan(
            "Gubernur menyelenggarakan jalan provinsi."
        )
        == "PROVINSI"
    )
    assert (
        LegalPdfExtractor.classify_kewenangan(
            "Bupati dan Wali Kota bertanggung jawab atas air minum kabupaten/kota."
        )
        == "KABUPATEN_KOTA"
    )
    assert (
        LegalPdfExtractor.classify_kewenangan(
            "Menteri bersama Gubernur dan Bupati melakukan pembinaan."
        )
        == "BERSAMA"
    )
    assert (
        LegalPdfExtractor.classify_kewenangan("Ketentuan ini mulai berlaku pada tanggal diundangkan.")
        == "GENERAL"
    )


def test_classify_nspk_type():
    assert (
        LegalPdfExtractor.classify_nspk_type(
            "Standar teknis pemenuhan mutu pelayanan dasar SPM."
        )
        == "STANDAR"
    )
    assert (
        LegalPdfExtractor.classify_nspk_type(
            "Tata cara dan mekanisme permohonan persetujuan."
        )
        == "PROSEDUR"
    )
    assert (
        LegalPdfExtractor.classify_nspk_type(
            "Kriteria dan persyaratan kualifikasi tenaga teknis."
        )
        == "KRITERIA"
    )
    assert (
        LegalPdfExtractor.classify_nspk_type(
            "Setiap penyelenggara wajib mematuhi ketentuan."
        )
        == "NORMA"
    )


def test_pydantic_schemas_validation():
    payload = NspkRegulasiCreate(
        bidang_kode="C",
        jenis_regulasi=JenisRegulasi.PERMEN,
        nomor="13",
        tahun=2023,
        judul="Permen PUPR 13/2023 tentang SPM Pekerjaan Umum",
        status_keberlakuan=StatusKeberlakuan.BERLAKU,
    )
    resp = NspkRegulasiResponse(id=305, **payload.model_dump())
    assert resp.id == 305
    assert resp.jenis_regulasi == JenisRegulasi.PERMEN
    assert resp.bidang_kode == "C"


def test_word_boundary_jenis_regulasi_no_false_positive():
    # Kata 'aparat' (mengandung 'pp') dan 'keuangan' (mengandung 'uu') tidak boleh salah terdeteksi
    sample = " pedoman aparat pengawasan keuangan daerah "
    assert re.search(r"\b(undang-undang|uu)\b", sample) is None
    assert re.search(r"\b(peraturan pemerintah|pp)\b", sample) is None
    assert re.search(r"\b(peraturan pemerintah|pp)\b", "pp nomor 21 tahun 2021") is not None
