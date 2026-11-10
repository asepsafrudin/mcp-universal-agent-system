"""
workspace/nspk-registry/core/harvester/harvest_service.py
Service orkestrasi pemanenan (harvesting) NSPK per urusan konkuren via Lightpanda.
"""

import os
import sys
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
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

try:
    from .bpk_connector import BpkHarvester
except ImportError:
    from bpk_connector import BpkHarvester

logger = logging.getLogger("nspk_harvest_service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

class NspkHarvestService:
    """Service pemanenan regulasi NSPK dan sinkronisasi ke PostgreSQL."""

    @classmethod
    def get_bidang_info(cls, bidang_kode: str) -> Optional[Dict[str, Any]]:
        with psycopg.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
        ) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, kode, nama_bidang FROM static.uu23_lampiran_bidang WHERE kode = %s;",
                    (bidang_kode.upper(),)
                )
                row = cur.fetchone()
                if row:
                    return {"id": row[0], "kode": row[1], "nama": row[2]}
        return None

    @classmethod
    async def harvest_bidang(cls, bidang_kode: str, max_items: int = 5) -> Dict[str, Any]:
        """Memanen regulasi NSPK untuk suatu bidang urusan pemerintahan (A s.d. FF)."""
        bidang = cls.get_bidang_info(bidang_kode)
        if not bidang:
            return {"success": False, "error": f"Bidang dengan kode '{bidang_kode}' tidak ditemukan!"}

        nama_bidang = bidang["nama"].title()
        logger.info(f"Memulai harvesting NSPK untuk Bidang [{bidang_kode}]: {nama_bidang}")

        # Rangkaian query pencarian NSPK
        search_queries = [
            f"Standar Pelayanan Minimal {nama_bidang}",
            f"Standar Teknis {nama_bidang} Urusan Pemerintahan Daerah",
            f"NSPK {nama_bidang} UU 23",
        ]

        found_links = []
        for q in search_queries:
            results = await BpkHarvester.search_regulasi(q, max_results=max_items)
            for r in results:
                if r["url_sumber"] not in [x["url_sumber"] for x in found_links]:
                    found_links.append(r)
            if len(found_links) >= max_items:
                break

        logger.info(f"Ditemukan {len(found_links)} tautan regulasi potensial. Mengambil detail...")
        
        saved_items = []
        with psycopg.connect(
            host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
        ) as conn:
            with conn.cursor() as cur:
                for item in found_links[:max_items]:
                    url = item["url_sumber"]
                    detail = await BpkHarvester.fetch_detail_regulasi(url)
                    if not detail or not detail.get("nomor") or not detail.get("tahun"):
                        continue

                    # Upsert ke nspk_regulasi_master
                    query = """
                        INSERT INTO nspk_regulasi_master (
                            bidang_kode, bidang_id, jenis_regulasi, nomor, tahun, judul,
                            instansi_pemrakarsa, status_keberlakuan, url_sumber, url_pdf,
                            ringkasan_nspk, sumber_data
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'LIGHTPANDA_BPK')
                        ON CONFLICT (jenis_regulasi, nomor, tahun) DO UPDATE SET
                            bidang_kode = EXCLUDED.bidang_kode,
                            bidang_id = EXCLUDED.bidang_id,
                            judul = EXCLUDED.judul,
                            instansi_pemrakarsa = EXCLUDED.instansi_pemrakarsa,
                            status_keberlakuan = EXCLUDED.status_keberlakuan,
                            url_sumber = EXCLUDED.url_sumber,
                            url_pdf = EXCLUDED.url_pdf,
                            ringkasan_nspk = EXCLUDED.ringkasan_nspk
                        RETURNING id;
                    """
                    cur.execute(query, (
                        bidang["kode"],
                        bidang["id"],
                        detail["jenis_regulasi"],
                        detail["nomor"],
                        detail["tahun"],
                        detail["judul"],
                        detail["instansi_pemrakarsa"],
                        detail["status_keberlakuan"],
                        detail["url_sumber"],
                        detail["url_pdf"],
                        f"NSPK {nama_bidang}: {detail['judul'][:200]}"
                    ))
                    row = cur.fetchone()
                    regulasi_id = row[0] if row else None

                    # Catat riwayat pencabutan jika ada
                    if regulasi_id and detail.get("mencabut"):
                        for rel in detail["mencabut"]:
                            cur.execute("""
                                INSERT INTO nspk_riwayat_perubahan (regulasi_id, tipe_peristiwa, regulasi_relasi_nomor)
                                VALUES (%s, 'MENCABUT', %s);
                            """, (regulasi_id, rel))

                    saved_items.append({
                        "id": regulasi_id,
                        "judul": detail["judul"],
                        "nomor": detail["nomor"],
                        "tahun": detail["tahun"],
                        "jenis": detail["jenis_regulasi"],
                        "status": detail["status_keberlakuan"],
                        "url_pdf": detail["url_pdf"]
                    })
                conn.commit()

        logger.info(f"✅ Selesai. Tersimpan/terbarui {len(saved_items)} regulasi NSPK untuk {nama_bidang}.")
        return {
            "success": True,
            "bidang_kode": bidang["kode"],
            "nama_bidang": bidang["nama"],
            "total_saved": len(saved_items),
            "items": saved_items
        }

if __name__ == "__main__":
    kode = sys.argv[1] if len(sys.argv) > 1 else "A"
    asyncio.run(NspkHarvestService.harvest_bidang(kode, max_items=3))
