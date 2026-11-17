"""
Ekstraktor dan Parser Metadata PDF Naskah Surat Dinas ULA Ditjen Bina Bangda.

Membaca berkas PDF pindaian / digital, mengekstrak teks, dan mem-parse nomor surat,
tanggal, pengirim, perihal, kode klasifikasi, serta jumlah lampiran secara heuristik.
"""
from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Any, Dict

logger = logging.getLogger(__name__)


def parse_letter_metadata_from_text(text: str) -> Dict[str, Any]:
    """Mem-parse struktur naskah surat resmi Indonesia secara heuristik."""
    meta: Dict[str, Any] = {
        "nomor_surat": None,
        "kode_klasifikasi": None,
        "tanggal_surat": None,
        "sifat_surat": None,
        "lampiran_keterangan": None,
        "perihal": None,
        "pengirim_terdeteksi": None,
    }

    if not text or not text.strip():
        return meta

    clean_text = text.strip()

    # 1. Nomor Surat
    no_match = re.search(r"Nomor\s*:\s*([^\n\r,]+)", clean_text, re.IGNORECASE)
    if no_match:
        raw_no = no_match.group(1).strip()
        meta["nomor_surat"] = raw_no

        # Ekstrak kode klasifikasi dari nomor surat (misal: 100.4.3/123/Bangda atau 050/124/Bappeda)
        kode_match = re.search(r"\b([0-9]{3}(?:\.[0-9]+)*)\b", raw_no)
        if kode_match:
            meta["kode_klasifikasi"] = kode_match.group(1)

    # 2. Sifat Surat
    sifat_match = re.search(r"Sifat\s*:\s*([^\n\r]+)", clean_text, re.IGNORECASE)
    if sifat_match:
        meta["sifat_surat"] = sifat_match.group(1).strip().upper()

    # 3. Lampiran
    lamp_match = re.search(r"Lampiran\s*:\s*([^\n\r]+)", clean_text, re.IGNORECASE)
    if lamp_match:
        meta["lampiran_keterangan"] = lamp_match.group(1).strip()

    # 4. Hal / Perihal
    hal_match = re.search(
        r"(?:Hal|Perihal)\s*:\s*([^\n\r]+(?:\n(?!\s*(?:Kepada|Nomor|Sifat|Lampiran))[^\n\r]+)*)",
        clean_text,
        re.IGNORECASE,
    )
    if hal_match:
        raw_hal = hal_match.group(1).strip()
        # Bersihkan spasi ganda / enter
        clean_hal = " ".join(raw_hal.split())
        meta["perihal"] = clean_hal

    # 5. Tanggal Surat (misal: Jakarta, 12 November 2026 atau 12 November 2026)
    bulan_id = "Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember"
    tgl_match = re.search(
        rf"(?:[A-Za-z\s]+,\s*)?([0-9]{{1,2}}\s+(?:{bulan_id})\s+[0-9]{{4}})",
        clean_text,
        re.IGNORECASE,
    )
    if tgl_match:
        meta["tanggal_surat"] = tgl_match.group(1).strip()

    # 6. Pengirim Terdeteksi (Kop Surat 3 baris pertama)
    lines = [line.strip() for line in clean_text.splitlines() if line.strip()][:5]
    for line in lines:
        upper = line.upper()
        if any(keyword in upper for keyword in ["PEMERINTAH", "KEMENTERIAN", "BAPPEDA", "DINAS", "SEKRETARIAT"]):
            meta["pengirim_terdeteksi"] = line
            break

    return meta


def extract_pdf_and_parse_metadata(
    pdf_path: str | Path,
    max_pages: int = 3,
) -> Dict[str, Any]:
    """Ekstraksi teks dari berkas PDF dan langsung mengurai metadata naskah surat dinas."""
    path_obj = Path(pdf_path)
    if not path_obj.is_file():
        return {
            "success": False,
            "error": f"Berkas tidak ditemukan: {pdf_path}",
        }

    from shared.office.pdf_handler import extract_text_pdf, get_pdf_info

    info = get_pdf_info(str(path_obj))
    num_pages = info.get("num_pages", 0)

    # Ekstrak halaman 1 s/d max_pages
    text_res = extract_text_pdf(str(path_obj), (1, min(num_pages, max_pages) if num_pages > 0 else 1))
    extracted_text = text_res.get("text", "") if text_res.get("success") else ""

    metadata_heuristics = parse_letter_metadata_from_text(extracted_text)

    return {
        "success": True,
        "file_path": str(path_obj),
        "total_pages": num_pages,
        "method": text_res.get("method", "PyPDF2"),
        "pdf_info": info.get("metadata", {}),
        "metadata_heuristics": metadata_heuristics,
        "text_preview": extracted_text[:500] if extracted_text else "",
    }
