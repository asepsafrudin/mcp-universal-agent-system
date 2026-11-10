"""
workspace/nspk-registry/core/importer/baseline_importer.py
Mengimpor data inventaris NSPK awal dari file JSON eksisting ke database PostgreSQL (mcp_knowledge).
"""

import os
import re
import json
import logging
from pathlib import Path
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

JSON_SOURCE = REPO_ROOT / "storage" / "reports" / "inventaris_nspk_terstruktur.json"

MAP_BIDANG = {
    "BIDANG KETENAGAKERJAAN": "G",
    "BIDANG KOPERASI": "Q",
    "BIDANG PARIWISATA": "Z",
}

def ingest_baseline() -> int:
    if not JSON_SOURCE.exists():
        print(f"Berkas sumber {JSON_SOURCE} tidak ditemukan!")
        return 0

    with open(JSON_SOURCE, "r", encoding="utf-8") as f:
        data = json.load(f)

    nspk_per_bidang = data.get("nspk_per_bidang", {})
    total_ingested = 0

    with psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    ) as conn:
        with conn.cursor() as cur:
            for nama_bidang_json, items in nspk_per_bidang.items():
                bidang_kode = MAP_BIDANG.get(nama_bidang_json)
                if not bidang_kode:
                    continue

                # Ambil bidang_id
                cur.execute("SELECT id FROM static.uu23_lampiran_bidang WHERE kode = %s;", (bidang_kode,))
                b_row = cur.fetchone()
                bidang_id = b_row[0] if b_row else None

                for item in items:
                    raw_judul = re.sub(r'^[0-9]+\.\s*', '', item.get("judul_regulasi", "")).strip()
                    nomor_match = re.search(r'Nomor\s+([0-9\.\/A-Za-z]+)', raw_judul, re.IGNORECASE)
                    tahun_match = re.search(r'Tahun\s+([0-9]{4})', raw_judul, re.IGNORECASE)
                    
                    nomor = nomor_match.group(1).strip() if nomor_match else "-"
                    tahun = int(tahun_match.group(1)) if tahun_match else 0
                    jenis = item.get("jenis", "LAINNYA")
                    
                    halaman = item.get("halaman")
                    ringkasan = f"Hasil ekstraksi Kompilasi NSPK hal. {halaman}" if halaman else "Baseline kompilasi"

                    query = """
                        INSERT INTO nspk_regulasi_master (
                            bidang_kode, bidang_id, jenis_regulasi, nomor, tahun, judul,
                            ringkasan_nspk, sumber_data, status_keberlakuan
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'BASELINE_KOMPILASI_PDF', 'BERLAKU')
                        ON CONFLICT (jenis_regulasi, nomor, tahun) DO UPDATE SET
                            bidang_kode = EXCLUDED.bidang_kode,
                            bidang_id = EXCLUDED.bidang_id,
                            judul = EXCLUDED.judul,
                            ringkasan_nspk = EXCLUDED.ringkasan_nspk;
                    """
                    cur.execute(query, (
                        bidang_kode, bidang_id, jenis, nomor, tahun, raw_judul, ringkasan
                    ))
                    total_ingested += 1

            conn.commit()

    print(f"✅ Berhasil mengimpor {total_ingested} regulasi awal ke nspk_regulasi_master.")
    return total_ingested

if __name__ == "__main__":
    ingest_baseline()
