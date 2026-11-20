"""
Unit test untuk Document Intelligence Image OCR & Ingestion Pipeline.
Memastikan:
1. Berkas gambar (.jpg, .png, .webp) diekstrak melalui Tiered OCR (docTR lokal).
2. Teks OCR berhasil disanitasi dan dibungkus dalam tag <untrusted_document_data>.
3. Prompt !ocr menghasilkan panduan pembacaan dan perangkuman dokumen.
"""

from pathlib import Path
import pytest
from document_intelligence import enrich_message_with_document, is_image_file


def test_is_image_file_detection():
    assert is_image_file("dokumen.jpg") is True
    assert is_image_file("scan.jpeg") is True
    assert is_image_file("foto.png") is True
    assert is_image_file("surat.pdf") is False
    assert is_image_file("data.docx") is False


def test_image_ocr_enrichment_with_real_sample():
    sample_img = Path("/home/aseps/MCP/storage/admin_data/incoming_docs/1795170304848_img_1795170304848.jpg")
    if not sample_img.exists():
        pytest.skip("Berkas sampel gambar tidak ditemukan di storage.")

    enriched_msg, meta = enrich_message_with_document("!ocr", str(sample_img))

    assert meta["had_document"] is True
    assert meta["type"] == "image"
    assert meta["success"] is True
    assert meta["extracted_chars"] > 100

    # Invariant #2: Dokumen dibungkus tag pasif untrusted
    assert '<untrusted_document_data source="' in enriched_msg
    assert "</untrusted_document_data>" in enriched_msg

    # Memastikan teks hasil OCR termuat dalam dokumen
    assert "KEMENTERIAN DALAM NEGERI" in enriched_msg
    assert "BINA PEMBANGUNAN DAERAH" in enriched_msg
