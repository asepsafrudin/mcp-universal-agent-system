"""
universal_extractor_engine.py
------------------------------
Controller Utama Universal Document Extractor & High-Fidelity Synthesizer.
Menyatukan seluruh alur ekstraksi multi-format (PDF Vector, PDF Scan OCR, DOCX, PPTX, XLSX),
klasifikasi arketipe dokumen (5 arketipe kanonikal), dan penegakan 6 Hukum Invarian
Ekstraksi Dokumen Negara.
"""

import logging
import shutil
import sys
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def _native_text(path: Path) -> Optional[str]:
    """Kumpulkan teks asli sumber per format untuk pengukuran retensi yang nyata."""
    try:
        ext = path.suffix.lower()
        if ext == ".pdf":
            import fitz

            parts: List[str] = []
            with fitz.open(str(path)) as doc:
                for page in doc:
                    text = page.get_text("text").strip()
                    if text:
                        parts.append(text)
            return "\n".join(parts) or None
        if ext in (".pptx", ".ppt"):
            import pptx

            parts = []
            presentation = pptx.Presentation(str(path))
            for slide in presentation.slides:
                slide_parts: List[str] = []
                for shape in slide.shapes:
                    if getattr(shape, "has_table", False) and shape.has_table:
                        for row in shape.table.rows:
                            slide_parts.extend(cell.text for cell in row.cells if cell.text)
                    elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                        if shape.text_frame.text.strip():
                            slide_parts.append(shape.text_frame.text)
                if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                    notes = slide.notes_slide.notes_text_frame.text.strip()
                    if notes:
                        slide_parts.append(notes)
                if slide_parts:
                    parts.append("\n".join(slide_parts))
            return "\n".join(parts) or None
        if ext in (".docx", ".doc"):
            import docx

            document = docx.Document(str(path))
            return "\n".join(p.text for p in document.paragraphs if p.text.strip()) or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("gagal kumpulkan teks asli %s: %s", path.name, exc)
    return None

# Setup sys.path agar modul internal dapat diimpor mulus
ENGINE_DIR = Path(__file__).resolve().parent
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from archetype_classifier import ArchetypeClassifier
from forensic_quality_gate import ForensicQualityGate
from format_adapters.pdf_vector_adapter import PDFVectorAdapter
from format_adapters.docx_adapter import DOCXAdapter
from format_adapters.pptx_adapter import PPTXAdapter
from format_adapters.xlsx_adapter import XLSXAdapter
from format_adapters.ocr_scan_adapter import OCRScanAdapter
from format_adapters.legacy_converter import LegacyConverter


class UniversalDocumentExtractor:
    """Controller terpadu untuk ekstraksi dokumen negara secara universal."""

    def __init__(self, document_path: str):
        self.doc_path = Path(document_path)
        if not self.doc_path.is_absolute():
            self.doc_path = Path("/home/aseps/MCP") / self.doc_path

        if not self.doc_path.exists():
            raise FileNotFoundError(f"Dokumen tidak ditemukan: {self.doc_path}")

        self.extension = self.doc_path.suffix.lower()

    def extract_document(
        self,
        instansi: str = "Tidak Disebutkan",
        nomor: str = "Tidak Disebutkan",
        tanggal: str = "Tidak Disebutkan",
        perihal: str = "Naskah Dokumen Resmi",
        relasi_berkas: Optional[str] = None,
        forced_archetype: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Mengekstrak dokumen secara otomatis, lossless, dan berpresisi tinggi.
        """
        raw_result: Dict[str, Any] = {}
        native_source = self.doc_path
        detected_format = self.extension.upper().lstrip(".")
        is_scanned = False
        has_red_text = False
        table_count = 0
        total_pages = 1
        is_landscape = False

        # 1. Dispatch Berdasarkan Format File
        # Seluruh adapter yang dibuka dicatat agar selalu ditutup di blok finally.
        opened_adapters: List[Any] = []
        legacy_workdir: Optional[str] = None
        try:
            if self.extension == ".pdf":
                # Triage Raster vs Vector
                ocr_triage = OCRScanAdapter(str(self.doc_path))
                opened_adapters.append(ocr_triage)
                total_pages = ocr_triage.total_pages

                if ocr_triage.is_scanned_raster(threshold_words_per_page=30):
                    is_scanned = True
                    detected_format = "PDF Pindaian (Scanned Raster)"
                    raw_result = ocr_triage.extract_with_runpod_ocr()
                else:
                    detected_format = "PDF Vektor Digital Murni"
                    pdf_adapter = PDFVectorAdapter(str(self.doc_path))
                    opened_adapters.append(pdf_adapter)
                    raw_result = pdf_adapter.extract_with_styles()
                    has_red_text = raw_result.get("has_red_text", False)
                    table_count = raw_result.get("table_count", 0)
                    is_landscape = raw_result.get("is_landscape", False)

            elif self.extension in [".docx", ".doc"]:
                detected_format = "Microsoft Word (DOCX)"
                docx_source = str(self.doc_path)
                if self.extension == ".doc":
                    # Format biner lama: konversi ke .docx (LibreOffice) tanpa mengubah sumber
                    detected_format = "Microsoft Word Legacy (DOC → DOCX)"
                    legacy_workdir = LegacyConverter.make_workdir()
                    docx_source = str(LegacyConverter.convert(docx_source, legacy_workdir))
                    native_source = Path(docx_source)
                docx_adapter = DOCXAdapter(docx_source)
                opened_adapters.append(docx_adapter)
                raw_result = docx_adapter.extract()
                table_count = raw_result.get("table_count", 0)

            elif self.extension in [".pptx", ".ppt"]:
                detected_format = "Presentasi Paparan (PPTX)"
                pptx_source = str(self.doc_path)
                if self.extension == ".ppt":
                    detected_format = "Presentasi Paparan Legacy (PPT → PPTX)"
                    legacy_workdir = LegacyConverter.make_workdir()
                    pptx_source = str(LegacyConverter.convert(pptx_source, legacy_workdir))
                    native_source = Path(pptx_source)
                pptx_adapter = PPTXAdapter(pptx_source)
                opened_adapters.append(pptx_adapter)
                raw_result = pptx_adapter.extract()
                total_pages = raw_result.get("total_slides", 1)
                is_landscape = True

            elif self.extension in [".xlsx", ".xlsm", ".xls", ".csv"]:
                detected_format = "Lembar Kerja Spreadsheet (XLSX/XLS/CSV)"
                xlsx_adapter = XLSXAdapter(str(self.doc_path))
                opened_adapters.append(xlsx_adapter)
                raw_result = xlsx_adapter.extract()
                table_count = raw_result.get("sheet_count", 1)

            else:
                raise ValueError(f"Ekstensi berkas tidak didukung: {self.extension}")
        finally:
            for adapter in opened_adapters:
                close_fn = getattr(adapter, "close", None)
                if callable(close_fn):
                    close_fn()
            if legacy_workdir:
                shutil.rmtree(legacy_workdir, ignore_errors=True)

        extracted_body = raw_result.get("markdown_content", "")

        # 2. Klasifikasi Arketipe Dokumen
        if forced_archetype:
            archetype_info = {
                "archetype": forced_archetype,
                "name": forced_archetype,
                "confidence": 1.0,
                "reason": "Arketipe ditentukan secara eksplisit oleh pemanggil."
            }
        else:
            sample_lines = extracted_body.splitlines()[:100]
            archetype_info = ArchetypeClassifier.classify(
                file_path=str(self.doc_path),
                text_samples=sample_lines,
                is_landscape=is_landscape,
                table_count=table_count,
                total_pages=total_pages,
            )

        # 3. Pembangunan Sovereign Frontmatter Terstandarisasi Awal
        frontmatter_dict: Dict[str, Any] = {
            "standar_ekstraksi": "Universal Document Extractor v1.0",
            "arketipe_dokumen": archetype_info["name"],
            "kode_arketipe": archetype_info["archetype"],
            "asal_instansi": instansi,
            "nomor_dokumen": nomor,
            "tanggal_dokumen": tanggal,
            "perihal": perihal,
            "format_sumber": detected_format,
            "total_halaman": total_pages,
            "jumlah_tabel": table_count,
            "memuat_teks_merah_norma_baru": has_red_text,
            "is_scanned_raster": is_scanned,
            "halaman_gambar_tanpa_teks": raw_result.get("image_only_pages", []),
        }

        if relasi_berkas:
            frontmatter_dict["relasi_berkas"] = relasi_berkas

        # 4. Assembling Dokumen Awal & Eksekusi Forensic Quality Gate
        draft_frontmatter = yaml.dump(
            frontmatter_dict,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
        ).strip()
        draft_document = f"---\n{draft_frontmatter}\n---\n\n{extracted_body}\n"

        # Tahap 6: Eksekusi Gate Kualitas Forensik — dengan teks asli sumber dan path berkas,
        # sehingga verbatim_retention/entity_completeness/column_inventory benar-benar diukur
        # (sebelumnya tanpa original_raw_text, 3 metrik itu otomatis bernilai 100).
        native_text = _native_text(native_source)
        audit_result = ForensicQualityGate.audit_markdown_content(
            draft_document,
            original_raw_text=native_text,
            source_path=str(self.doc_path),
        )

        # Sematkan hasil audit ke frontmatter resmi
        frontmatter_dict["quality_gate_status"] = "PASSED" if audit_result["is_pass"] else "REMEDIATION_NEEDED"
        frontmatter_dict["quality_score"] = f"{audit_result['quality_score']}%"

        final_frontmatter = yaml.dump(
            frontmatter_dict,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
        ).strip()

        final_document = f"---\n{final_frontmatter}\n---\n\n{extracted_body}\n"

        return {
            "success": True,
            "file_path": str(self.doc_path),
            "format": detected_format,
            "archetype": archetype_info,
            "total_pages": total_pages,
            "table_count": table_count,
            "has_red_text": has_red_text,
            "is_scanned": is_scanned,
            "quality_gate": audit_result,
            "is_approved": audit_result["is_pass"],
            "char_count": len(final_document),
            "markdown_content": final_document,
            "preview": final_document[:800],
        }
