"""Unit tests untuk guard TENTANG terpotong & fallback tesseract (TASK-363-C)."""

from pathlib import Path
import sys

import fitz

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "gdrive-index"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import ocr_scan_pdfs as osp  # noqa: E402


def test_has_truncated_tentang_header_detects_missing_title():
    truncated = "NOMOR 1 TAHUN 2025\nTENTANG\nMENTERI DALAM NEGERI,\nMenindaklanjuti..."
    complete = "NOMOR 1 TAHUN 2025\nTENTANG\nPENGANEKARAGAMAN PANGAN\nMENTERI DALAM NEGERI,"
    assert osp.has_truncated_tentang_header(truncated) is True
    assert osp.has_truncated_tentang_header(complete) is False


def test_extract_pdf_pages_falls_back_to_tesseract_when_tentang_truncated(tmp_path: Path, monkeypatch):
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(pdf_path)
    doc.close()

    monkeypatch.setattr(osp.ocr_worker, "is_oar_worker_available", lambda: True)

    def fake_ocr_page(_pdf_path, _idx, dpi, engine, lang, doctr_predictor=None):
        if engine == "oar":
            return "NOMOR 1 TAHUN 2025\nTENTANG\nMENTERI DALAM NEGERI,"
        return "NOMOR 1 TAHUN 2025\nTENTANG\nPENGANEKARAGAMAN PANGAN\nMENTERI DALAM NEGERI,"

    monkeypatch.setattr(osp, "_ocr_page_pixmap", fake_ocr_page)

    pages = osp.extract_pdf_pages(pdf_path, engine="oar")
    assert len(pages) == 1
    assert "PENGANEKARAGAMAN PANGAN" in pages[0]["text"]
    assert pages[0].get("fallback_engine") == "tesseract"
