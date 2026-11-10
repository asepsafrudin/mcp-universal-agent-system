"""
workspace/nspk-registry/connectors/korespondensi_enricher.py
Connector penyedia data untuk workspace/korespondensi-server (FastAPI router /api/uu23/nspk-inventory).
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
CORE_ENV = REPO_ROOT / "config" / "env" / ".env.core"
if CORE_ENV.exists():
    load_dotenv(CORE_ENV)
load_dotenv(REPO_ROOT / ".env")

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

def fetch_nspk_inventory_from_db(
    bidang: Optional[str] = None,
    search: Optional[str] = None,
    jenis: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """Mengambil data inventaris NSPK dari PostgreSQL untuk API publik."""
    with psycopg.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
    ) as conn:
        with conn.cursor() as cur:
            query = """
                SELECT m.id, m.bidang_kode, b.nama_bidang, m.jenis_regulasi,
                       m.nomor, m.tahun, m.judul, m.instansi_pemrakarsa,
                       m.status_keberlakuan, m.url_sumber, m.url_pdf, m.ringkasan_nspk
                FROM nspk_regulasi_master m
                LEFT JOIN static.uu23_lampiran_bidang b ON m.bidang_kode = b.kode
                WHERE 1=1
            """
            params = []

            if bidang and bidang.upper() != "ALL" and bidang.upper() != "SEMUA":
                clean_b = bidang.strip().upper()
                if len(clean_b) <= 2:
                    query += " AND m.bidang_kode = %s"
                    params.append(clean_b)
                else:
                    query += " AND (m.bidang_kode = %s OR b.nama_bidang ILIKE %s)"
                    params.extend([clean_b, f"%{bidang}%"])

            if jenis and jenis.upper() != "ALL":
                query += " AND m.jenis_regulasi = %s"
                params.append(jenis.upper())

            if status and status.upper() != "ALL":
                query += " AND m.status_keberlakuan = %s"
                params.append(status.upper())

            if search:
                query += " AND (m.tsv_search @@ plainto_tsquery('indonesian', %s) OR m.judul ILIKE %s)"
                params.extend([search, f"%{search}%"])

            # Hitung total
            count_query = f"SELECT COUNT(*) FROM ({query}) as cnt_tbl;"
            cur.execute(count_query, params)
            total_count = cur.fetchone()[0]

            # Urutkan dan limit
            query += " ORDER BY m.tahun DESC, m.id DESC LIMIT %s OFFSET %s;"
            params.extend([limit, offset])

            cur.execute(query, params)
            rows = cur.fetchall()

            items = []
            for r in rows:
                items.append({
                    "id": r[0],
                    "bidang_kode": r[1],
                    "bidang": r[2] or r[1],
                    "jenis": r[3],
                    "nomor": r[4],
                    "tahun": r[5],
                    "judul_regulasi": r[6],
                    "instansi": r[7] or "-",
                    "status_keberlakuan": r[8],
                    "url_sumber": r[9],
                    "file_url": r[10] or r[9], # Kompatibel dengan NspkPage frontend
                    "ringkasan": r[11]
                })

            return {
                "status": "success",
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "data": items
            }
