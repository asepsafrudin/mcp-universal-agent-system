"""
workspace/nspk-registry/nspk_core/extractor/pdf_downloader.py
Pengunduh dan Cache Berkas PDF Resmi Regulasi NSPK.
"""

import os
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict, Any
import httpx
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[4]
CORE_ENV = REPO_ROOT / "config" / "env" / ".env.core"
if CORE_ENV.exists():
    load_dotenv(CORE_ENV)
load_dotenv(REPO_ROOT / ".env")

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

PDF_STORAGE_DIR = REPO_ROOT / "workspace" / "nspk-registry" / "storage" / "pdfs"

logger = logging.getLogger("nspk_pdf_downloader")

class NspkPdfDownloader:
    """Manajer pengunduhan dan caching PDF NSPK."""

    @classmethod
    def get_local_path(cls, bidang_kode: str, jenis: str, nomor: str, tahun: int) -> Path:
        sanitized_nomor = str(nomor).replace("/", "_").replace(".", "_")
        target_dir = PDF_STORAGE_DIR / (bidang_kode.upper() if bidang_kode else "UMUM")
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir / f"{jenis}_{sanitized_nomor}_{tahun}.pdf"

    @classmethod
    def download_for_regulasi(cls, regulasi_id: int) -> Dict[str, Any]:
        """Mengunduh PDF regulasi berdasarkan ID dari database."""
        with psycopg.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, bidang_kode, jenis_regulasi, nomor, tahun, judul, url_pdf, sha256_dokumen
                    FROM nspk_regulasi_master
                    WHERE id = %s;
                """, (regulasi_id,))
                row = cur.fetchone()
                if not row:
                    return {"success": False, "error": f"Regulasi ID {regulasi_id} tidak ditemukan"}

                reg_id, bidang_kode, jenis, nomor, tahun, judul, url_pdf, sha256_existing = row
                if not url_pdf:
                    return {"success": False, "error": f"Regulasi {judul} belum memiliki URL PDF"}

                local_path = cls.get_local_path(bidang_kode, jenis, nomor, tahun)

                # Jika file sudah ada di storage dan hash cocok, lewati download
                if local_path.exists() and local_path.stat().st_size > 1000:
                    with open(local_path, "rb") as f:
                        file_hash = hashlib.sha256(f.read()).hexdigest()
                    return {
                        "success": True,
                        "cached": True,
                        "regulasi_id": reg_id,
                        "file_path": str(local_path),
                        "file_size": local_path.stat().st_size,
                        "sha256": file_hash
                    }

                # Download via HTTPX
                logger.info(f"Mengunduh PDF dari {url_pdf} ke {local_path}...")
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
                try:
                    resp = httpx.get(url_pdf, headers=headers, follow_redirects=True, timeout=180)
                    if resp.status_code != 200:
                        return {"success": False, "error": f"HTTP Error {resp.status_code} saat mengunduh PDF"}

                    content = resp.content
                    if len(content) < 500:
                        return {"success": False, "error": "Ukuran file PDF terlalu kecil/tidak valid"}

                    file_hash = hashlib.sha256(content).hexdigest()
                    with open(local_path, "wb") as f:
                        f.write(content)

                    # Update sha256 di database
                    cur.execute("""
                        UPDATE nspk_regulasi_master
                        SET sha256_dokumen = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s;
                    """, (file_hash, reg_id))
                    conn.commit()

                    return {
                        "success": True,
                        "cached": False,
                        "regulasi_id": reg_id,
                        "file_path": str(local_path),
                        "file_size": len(content),
                        "sha256": file_hash
                    }
                except Exception as e:
                    return {"success": False, "error": f"Gagal mengunduh: {str(e)}"}

