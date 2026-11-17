"""
workspace/nspk-registry/nspk_core/harvester/bpk_connector.py
Connector dan Parser BPK (peraturan.bpk.go.id) memanfaatkan Lightpanda V8 Headless Engine.
"""

from __future__ import annotations

import re
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT / "core" / "mcp-unified") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from core.browser.adapters.lightpanda_adapter import lightpanda_adapter  # noqa: E402

logger = logging.getLogger("nspk_bpk_connector")

class BpkHarvester:
    """Harvester regulasi JDIH BPK menggunakan Lightpanda."""

    BASE_URL = "https://peraturan.bpk.go.id"

    @classmethod
    async def search_regulasi(cls, keywords: str, max_results: int = 15, jenis_dokumen: Optional[str] = None) -> List[Dict[str, Any]]:
        """Mencari regulasi di portal BPK dan mengekstrak daftar hasil pencarian."""
        query = keywords.replace(" ", "+")
        url = f"{cls.BASE_URL}/Search?keywords={query}"
        if jenis_dokumen:
            url += f"&jenis={jenis_dokumen}"
        
        logger.info(f"Scraping pencarian BPK via Lightpanda: {url}")
        res = await lightpanda_adapter.fetch_markdown_async(url, timeout=20)
        if not res.get("success"):
            logger.error(f"Gagal fetch pencarian BPK: {res.get('error')}")
            return []

        md = res.get("markdown", "")
        # Temukan tautan ke /Details/
        matches = re.findall(r'\[([^\]]+)\]\((https://peraturan\.bpk\.go\.id/Details/[^\)]+)\)', md)
        
        results = []
        seen_urls = set()
        for title, link in matches:
            if link in seen_urls:
                continue
            if any(ign in link.lower() for ign in ["logo", "perwakilan", "admin", "tentang", "bantuan"]):
                continue
            
            clean_title = title.strip().replace("\n", " ")
            if len(clean_title) < 5 or clean_title.lower() == "abstrak":
                continue

            seen_urls.add(link)
            results.append({
                "title": clean_title,
                "url_sumber": link
            })
            if len(results) >= max_results:
                break

        return results

    @classmethod
    async def fetch_detail_regulasi(cls, url: str) -> Optional[Dict[str, Any]]:
        """Mengekstrak metadata lengkap regulasi dari halaman detail BPK."""
        res = await lightpanda_adapter.fetch_markdown_async(url, timeout=20)
        if not res.get("success"):
            return None

        md = res.get("markdown", "")
        
        # Ekstraksi Judul
        title_match = re.search(r'#\s*([^\n]+)', md)
        judul = title_match.group(1).strip() if title_match else ""

        # Ekstraksi Metadata Dasar
        nomor_match = re.search(r'Nomor\s*\n+([^\n]+)', md, re.IGNORECASE)
        nomor = nomor_match.group(1).strip() if nomor_match else ""

        tahun_match = re.search(r'Tahun\s*\n+([0-9]{4})', md, re.IGNORECASE)
        tahun = int(tahun_match.group(1)) if tahun_match else 0

        bentuk_match = re.search(r'Bentuk\s*\n+([^\n]+)', md, re.IGNORECASE)
        bentuk = bentuk_match.group(1).strip() if bentuk_match else ""

        instansi_match = re.search(r'T\.E\.U\.\s*\n+([^\n]+)', md, re.IGNORECASE)
        instansi = instansi_match.group(1).strip() if instansi_match else ""

        status_match = re.search(r'Status\s*\n+([^\n]+)', md, re.IGNORECASE)
        raw_status = status_match.group(1).strip() if status_match else "BERLAKU"

        # Pemetaan Status
        status = "BERLAKU"
        if "dicabut" in raw_status.lower():
            status = "DICABUT"
        elif "diubah" in raw_status.lower() or "mengubah" in raw_status.lower():
            status = "DIUBAH"

        # Ekstraksi Tautan Unduh PDF
        pdf_match = re.search(r'\[\*\*\s*Download\]\((https?://[^\)]+\.pdf[^\)]*)\)', md, re.IGNORECASE)
        if not pdf_match:
            pdf_match = re.search(r'\[([^\]]*\.pdf)\]\((https?://[^\)]+\.pdf[^\)]*)\)', md, re.IGNORECASE)
        url_pdf = pdf_match.group(1 if pdf_match.re.groups == 1 else 2) if pdf_match else None

        # Ekstraksi Relasi Pencabutan (Mencabut / Dicabut Oleh)
        mencabut = []
        mencabut_match = re.findall(r'Mencabut\s*:\s*\n+-\s*\[([^\]]+)\]', md, re.IGNORECASE)
        if mencabut_match:
            mencabut.extend(mencabut_match)

        # Penentuan Jenis Regulasi dengan batas kata (word boundary)
        jenis = "LAINNYA"
        b_low = f"{bentuk.lower()} {judul.lower()}"
        if re.search(r"\b(undang-undang|uu)\b", b_low):
            jenis = "UNDANG_UNDANG"
        elif re.search(r"\b(peraturan pemerintah|pp)\b", b_low):
            jenis = "PERATURAN_PEMERINTAH"
        elif re.search(r"\b(peraturan presiden|perpres)\b", b_low):
            jenis = "PERPRES"
        elif re.search(r"\b(peraturan menteri|permen|permenkes|permenpupr|permendagri|permendikbud)\b", b_low):
            jenis = "PERMEN"
        elif re.search(r"\b(keputusan menteri|kepmen)\b", b_low):
            jenis = "KEPMEN"
        elif re.search(r"\b(surat edaran|se)\b", b_low):
            jenis = "SURAT_EDARAN"

        return {
            "judul": judul,
            "nomor": nomor,
            "tahun": tahun,
            "jenis_regulasi": jenis,
            "instansi_pemrakarsa": instansi,
            "status_keberlakuan": status,
            "url_sumber": url,
            "url_pdf": url_pdf,
            "mencabut": mencabut,
            "raw_markdown_length": len(md)
        }
