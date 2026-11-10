"""
workspace/nspk-registry/connectors/evaluasi_uu23_enricher.py
Pengaya (Enricher Provider) untuk workspace/evaluasi-uu23-2014 dan Legal AI Agent.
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

def get_db():
    return psycopg.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS
    )

class EvaluasiUu23NspkEnricher:
    """Modul pengaya analisis evaluasi UU 23/2014 berbasis database NSPK."""

    @classmethod
    def get_nspk_for_urusan(cls, bidang_kode: str, keyword: Optional[str] = None) -> Dict[str, Any]:
        """Mengambil seluruh regulasi NSPK untuk suatu urusan pemerintahan guna memperkaya analisis masukan daerah."""
        with get_db() as conn:
            with conn.cursor() as cur:
                # Ambil info bidang
                cur.execute(
                    "SELECT id, kode, nama_bidang FROM static.uu23_lampiran_bidang WHERE kode = %s;",
                    (bidang_kode.upper(),)
                )
                b_row = cur.fetchone()
                if not b_row:
                    return {"status": "error", "message": f"Bidang {bidang_kode} tidak ditemukan"}

                bidang_info = {"id": b_row[0], "kode": b_row[1], "nama": b_row[2]}

                # Query regulasi
                query = """
                    SELECT id, jenis_regulasi, nomor, tahun, judul, instansi_pemrakarsa,
                           status_keberlakuan, url_sumber, url_pdf, ringkasan_nspk
                    FROM nspk_regulasi_master
                    WHERE bidang_kode = %s
                """
                params = [bidang_kode.upper()]

                if keyword:
                    query += " AND (tsv_search @@ plainto_tsquery('indonesian', %s) OR judul ILIKE %s)"
                    params.extend([keyword, f"%{keyword}%"])

                query += " ORDER BY tahun DESC, id DESC;"
                cur.execute(query, params)
                rows = cur.fetchall()

                regulasi_list = []
                for r in rows:
                    regulasi_list.append({
                        "id": r[0],
                        "jenis": r[1],
                        "nomor": r[2],
                        "tahun": r[3],
                        "judul": r[4],
                        "instansi": r[5] or "-",
                        "status": r[6],
                        "url_sumber": r[7],
                        "url_pdf": r[8],
                        "ringkasan": r[9]
                    })

                return {
                    "status": "success",
                    "bidang": bidang_info,
                    "total": len(regulasi_list),
                    "data": regulasi_list
                }

    @classmethod
    def audit_nspk_gap(cls) -> List[Dict[str, Any]]:
        """Mengaudit kekosongan regulasi NSPK (Regulatory Vacuum) pada 32 urusan konkuren."""
        with get_db() as conn:
            with conn.cursor() as cur:
                query = """
                    SELECT b.kode, b.nama_bidang,
                           COUNT(m.id) as total_regulasi,
                           COUNT(CASE WHEN m.status_keberlakuan = 'BERLAKU' THEN 1 END) as total_berlaku,
                           COUNT(CASE WHEN m.jenis_regulasi IN ('PERATURAN_PEMERINTAH', 'PERMEN') THEN 1 END) as total_operasional
                    FROM static.uu23_lampiran_bidang b
                    LEFT JOIN nspk_regulasi_master m ON b.kode = m.bidang_kode
                    GROUP BY b.kode, b.nama_bidang, b.id
                    ORDER BY b.id;
                """
                cur.execute(query)
                results = []
                for r in cur.fetchall():
                    kode, nama, total, berlaku, operasional = r
                    status_gap = "LENGKAP" if operasional >= 3 else ("PARSIAL" if operasional > 0 else "RAWAN_VACUUM")
                    results.append({
                        "kode": kode,
                        "nama_bidang": nama,
                        "total_regulasi": total,
                        "total_berlaku": berlaku,
                        "total_operasional": operasional,
                        "status_gap": status_gap
                    })
                return results

if __name__ == "__main__":
    enricher = EvaluasiUu23NspkEnricher()
    print("Contoh pengaya Bidang A:", enricher.get_nspk_for_urusan("A"))
    print("\nRingkasan Audit Gap NSPK 32 Urusan:")
    for item in enricher.audit_nspk_gap()[:8]:
        print(f"[{item['kode']}] {item['nama_bidang']}: {item['total_regulasi']} regulasi ({item['status_gap']})")

