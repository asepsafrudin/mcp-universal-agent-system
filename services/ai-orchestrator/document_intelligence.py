# ==============================================================================
# document_intelligence.py — Quick Win #1
# Ekstraksi dokumen PDF/DOCX/XLSX untuk AI Orchestrator WhatsApp.
# Dipanggil dari _run_orchestrator_for_request() di main.py.
# ==============================================================================

from __future__ import annotations

import os
import re
from typing import Optional, Tuple

# Maximum document upload size (default 20 MB, configurable via env DOC_MAX_SIZE_BYTES)
MAX_DOC_SIZE = int(os.getenv("DOC_MAX_SIZE_BYTES", str(20 * 1024 * 1024)))

MAX_EXTRACTED_CHARS = int(os.getenv("DOC_MAX_CHARS", "6000"))
MAX_TABLE_ROWS = int(os.getenv("DOC_MAX_TABLE_ROWS", "30"))

# Import UniversalDocumentExtractor dari skill universal-document-extractor
UNIVERSAL_EXTRACTOR_AVAILABLE = False
try:
    import sys
    _skill_scripts_dir = "/home/aseps/MCP/.agents/skills/universal-document-extractor/scripts"
    if _skill_scripts_dir not in sys.path:
        sys.path.insert(0, _skill_scripts_dir)
    from universal_extractor_engine import UniversalDocumentExtractor
    UNIVERSAL_EXTRACTOR_AVAILABLE = True
except Exception as _ue_err:
    print(f"[DocIntel] UniversalDocumentExtractor tidak tersedia, fallback ke legacy: {_ue_err}")


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [l.rstrip() for l in text.split("\n")]
    return "\n".join(lines).strip()


def _truncate(text: str, max_chars: int = MAX_EXTRACTED_CHARS) -> Tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False
    cutoff = text.rfind("\n\n", 0, max_chars)
    if cutoff < max_chars * 0.7:
        cutoff = max_chars
    return text[:cutoff] + "\n\n[... dokumen dipotong karena terlalu panjang ...]", True

def _format_letter_block(file_name: str, file_size: int, trunc_note: str) -> str:
    """Generate a header block for plain text letters or generic documents.

    Args:
        file_name: Name of the uploaded file.
        file_size: Size in bytes.
        trunc_note: Note about truncation, already formatted (e.g., " │ ⚠️ Dipotong di 2000 karakter").
    Returns:
        A formatted header string.
    """
    header = (
        f"╔══════════════════════════════════════════\n"
        f"║ 📝 SURAT TERLAMPIR: {file_name}\n"
        f"║ Ukuran: {file_size // 1024} KB{trunc_note}\n"
        f"╚══════════════════════════════════════════\n\n"
    )
    return header


def _detect_is_scanned(text: str, page_count: int) -> bool:
    if page_count == 0:
        return False
    return (len(text.strip()) / page_count) < 50


def extract_pdf(file_path: str) -> dict:
    """Ekstrak teks PDF via PyMuPDF (primary) → PyPDF2 (fallback)."""
    try:
        import fitz
        doc = fitz.open(file_path)
        page_count = len(doc)
        parts = []
        for i, page in enumerate(doc):
            text = page.get_text("text")
            if text and text.strip():
                parts.append(f"[Halaman {i + 1}]\n{text}")
        doc.close()
        raw = "\n\n".join(parts)
        cleaned = _clean_text(raw)
        if _detect_is_scanned(cleaned, page_count) or not cleaned:
            try:
                import sys
                _mcp_unified_dir = "/home/aseps/MCP/core/mcp-unified"
                if _mcp_unified_dir not in sys.path:
                    sys.path.insert(0, _mcp_unified_dir)
                from services.ocr.service import OCREngine
                engine = OCREngine.get_instance()
                res = engine.run_structure(file_path)
                ocr_text = res.get("full_text", "") if isinstance(res, dict) else str(res)
                if ocr_text and len(ocr_text.strip()) > 50:
                    return {
                        "success": True, "text": _clean_text(ocr_text), "page_count": page_count,
                        "is_scanned": True, "method": "OCREngine_AutoFallback", "error": None
                    }
            except Exception as ocr_e:
                print(f"[DocIntel] Auto-OCR fallback notice: {ocr_e}")

        return {
            "success": True, "text": cleaned, "page_count": page_count,
            "is_scanned": _detect_is_scanned(cleaned, page_count),
            "method": "PyMuPDF", "error": None,
        }
    except Exception:
        pass

    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(file_path)
        page_count = len(reader.pages)
        parts = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                parts.append(f"[Halaman {i + 1}]\n{text}")
        raw = "\n\n".join(parts)
        cleaned = _clean_text(raw)
        return {
            "success": True, "text": cleaned, "page_count": page_count,
            "is_scanned": _detect_is_scanned(cleaned, page_count),
            "method": "PyPDF2", "error": None,
        }
    except Exception as e:
        return {"success": False, "text": "", "page_count": 0,
                "is_scanned": False, "method": "none", "error": str(e)}


def extract_docx(file_path: str) -> dict:
    """Ekstrak teks + tabel dari DOCX."""
    try:
        from docx import Document
        doc = Document(file_path)
        para_texts = [p.text for p in doc.paragraphs if p.text.strip()]
        table_parts = []
        for t_idx, table in enumerate(doc.tables[:5]):
            rows = []
            for row_idx, row in enumerate(table.rows):
                if row_idx >= MAX_TABLE_ROWS:
                    rows.append(f"... ({len(table.rows) - MAX_TABLE_ROWS} baris lagi)")
                    break
                cells = [c.text.strip() for c in row.cells]
                rows.append(" | ".join(cells))
            table_parts.append(f"[Tabel {t_idx + 1}]\n" + "\n".join(rows))
        combined = "\n".join(para_texts)
        if table_parts:
            combined += "\n\n" + "\n\n".join(table_parts)
        return {
            "success": True, "text": _clean_text(combined),
            "paragraph_count": len(para_texts), "table_count": len(doc.tables), "error": None,
        }
    except Exception as e:
        return {"success": False, "text": "", "paragraph_count": 0, "table_count": 0, "error": str(e)}


def is_image_file(file_path: str) -> bool:
    return os.path.splitext(file_path)[1].lower() in (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp")


def _extract_spreadsheet(file_path: str, ext: str) -> dict:
    try:
        if ext == ".csv":
            import csv
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                rows = []
                for i, row in enumerate(csv.reader(f)):
                    if i >= MAX_TABLE_ROWS:
                        rows.append(f"... ({i} baris lagi)")
                        break
                    rows.append(" | ".join(row))
            return {"success": True, "text": "\n".join(rows)}
        else:
            import openpyxl
            wb = openpyxl.load_workbook(file_path, data_only=True)
            parts = []
            for sheet in wb.worksheets[:3]:
                rows = []
                for i, row in enumerate(sheet.iter_rows(values_only=True)):
                    if i >= MAX_TABLE_ROWS:
                        rows.append("... (dipotong)")
                        break
                    rows.append(" | ".join(str(c) if c is not None else "" for c in row))
                parts.append(f"[Sheet: {sheet.title}]\n" + "\n".join(rows))
            return {"success": True, "text": "\n\n".join(parts)}
    except Exception as e:
        return {"success": False, "text": "", "error": str(e)}


def _build_enriched_response(
    message: str,
    file_name: str,
    file_size: int,
    raw_text: str,
    doc_type: str,
    meta_str: str,
    max_chars: int,
) -> Tuple[str, dict]:
    truncated_text, was_truncated = _truncate(raw_text, max_chars)
    trunc_note = f" │ ⚠️ Dipotong di {max_chars} karakter" if was_truncated else ""
    if doc_type == "txt":
        header = _format_letter_block(file_name, file_size, trunc_note)
    else:
        header = (
            f"╔══════════════════════════════════════════\n"
            f"║ 📄 DOKUMEN TERLAMPIR: {file_name}\n"
            f"║ Tipe: {doc_type.upper()} {meta_str}\n"
            f"║ Ukuran: {file_size // 1024} KB{trunc_note}\n"
            f"╚══════════════════════════════════════════\n\n"
        )
    footer = "\n\n══════════════════════════════════════════\n"

    if message and message.strip():
        doc_block = header + truncated_text + footer + f"\nPertanyaan/instruksi user: {message}"
    else:
        doc_block = (
            header + truncated_text + footer +
            "\nTolong baca dan rangkum isi dokumen di atas secara singkat dalam bahasa Indonesia."
        )

    print(
        f"[DocIntel] ✅ {file_name} | {doc_type} | "
        f"{len(raw_text)} → {len(truncated_text)} chars (truncated={was_truncated})"
    )
    return doc_block, {
        "had_document": True, "type": doc_type, "file_name": file_name,
        "truncated": was_truncated, "extracted_chars": len(raw_text),
        "injected_chars": len(truncated_text), "success": True,
    }


def enrich_message_with_document(
    message: str,
    media_path: Optional[str],
    max_chars: int = MAX_EXTRACTED_CHARS,
) -> Tuple[str, dict]:
    """
    Entry point utama.
    Baca file di media_path → ekstrak teks → gabungkan ke prompt message.

    Returns: (enriched_message, meta_dict)
    """
    if not media_path:
        return message, {"had_document": False}

    if not os.path.exists(media_path):
        print(f"[DocIntel] ⚠️ File tidak ditemukan: {media_path}")
        return message, {"had_document": False, "error": "file_not_found"}

    file_size = os.path.getsize(media_path)
    if file_size > MAX_DOC_SIZE:
        print(f"[DocIntel] ⚠️ File terlalu besar: {file_size // (1024 * 1024)} MB > {MAX_DOC_SIZE // (1024 * 1024)} MB")
        return message, {"had_document": False, "error": "file_too_large"}
    if file_size == 0:
        return message, {"had_document": False, "error": "empty_file"}

    ext = os.path.splitext(media_path)[1].lower()
    file_name = os.path.basename(media_path)
    result = None
    doc_type = "unknown"

    # 1. Coba ekstraksi via UniversalDocumentExtractor berpresisi tinggi jika tersedia
    if UNIVERSAL_EXTRACTOR_AVAILABLE and ext in (".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv", ".pptx", ".ppt"):
        try:
            extractor = UniversalDocumentExtractor(media_path)
            res = extractor.extract_document(
                instansi="Dokumen Terlampir User",
                perihal=file_name,
            )
            if res.get("success") and res.get("markdown_content"):
                return _build_enriched_response(
                    message=message,
                    file_name=file_name,
                    file_size=file_size,
                    raw_text=res["markdown_content"],
                    doc_type=ext.lstrip("."),
                    meta_str=f"({res.get('total_pages', 1)} hal, {res.get('table_count', 0)} tabel, Gate: {res.get('quality_gate', {}).get('status', 'OK')})",
                    max_chars=max_chars,
                )
        except Exception as ue_exc:
            print(f"[DocIntel] UniversalDocumentExtractor warning: {ue_exc}, fallback ke legacy...")

    if ext == ".pdf":
        doc_type = "pdf"
        result = extract_pdf(media_path)
    elif ext in (".docx", ".doc"):
        doc_type = "docx"
        result = extract_docx(media_path)
    elif ext in (".xlsx", ".xls", ".csv"):
        doc_type = "spreadsheet"
        result = _extract_spreadsheet(media_path, ext)
    elif ext == ".txt":
        doc_type = "txt"
        try:
            with open(media_path, "r", encoding="utf-8", errors="replace") as f:
                raw = f.read()
            cleaned = _clean_text(raw)
            result = {"success": True, "text": cleaned, "page_count": 0, "is_scanned": False, "method": "txt", "error": None}
        except Exception as e:
            result = {"success": False, "text": "", "page_count": 0, "is_scanned": False, "method": "none", "error": str(e)}
    elif is_image_file(media_path):
        enriched = (
            f"[LAMPIRAN GAMBAR: {file_name} ({file_size // 1024} KB)]\n"
            f"Gambar ini dikirim oleh user. Jika memerlukan OCR teks dari gambar/scan, "
            f"sarankan user mengetik !ocr.\n\n{message}"
        )
        return enriched, {"had_document": True, "type": "image", "truncated": False}
    else:
        print(f"[DocIntel] ℹ️ Format tidak didukung: {ext}")
        return message, {"had_document": False, "error": f"unsupported:{ext}"}

    if not result or not result.get("success"):
        err = (result or {}).get("error", "extraction_failed")
        print(f"[DocIntel] ❌ Ekstraksi gagal ({doc_type}): {err}")
        enriched = (
            f"[LAMPIRAN {doc_type.upper()}: {file_name}] ⚠️ Gagal membaca dokumen. {err}\n"
            f"\n{message}"
        )
        return enriched, {"had_document": True, "type": doc_type, "success": False, "error": err}

    raw_text = result.get("text", "").strip()
    if not raw_text:
        is_scanned = result.get("is_scanned", True)
        note = (
            "PDF ini kemungkinan adalah scan/gambar. Sarankan user ketik !ocr untuk OCR."
            if is_scanned else "Dokumen tidak mengandung teks."
        )
        enriched = (
            f"[LAMPIRAN {doc_type.upper()}: {file_name}]\n"
            f"⚠️ Tidak ada teks yang berhasil diekstrak. {note}\n\n{message}"
        )
        return enriched, {"had_document": True, "type": doc_type, "is_scanned": is_scanned, "text_empty": True}

    # Metadata header
    if doc_type == "pdf":
        meta_str = f"({result.get('page_count', '?')} halaman, via {result.get('method', '?')})"
    elif doc_type == "docx":
        meta_str = f"({result.get('paragraph_count', '?')} paragraf, {result.get('table_count', 0)} tabel)"
    else:
        meta_str = ""

    return _build_enriched_response(
        message=message,
        file_name=file_name,
        file_size=file_size,
        raw_text=raw_text,
        doc_type=doc_type,
        meta_str=meta_str,
        max_chars=max_chars,
    )
