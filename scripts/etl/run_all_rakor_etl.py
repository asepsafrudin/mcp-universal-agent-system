#!/usr/bin/env python3
"""
Master Runner ETL Pipeline Rakor Pertumbuhan Ekonomi
Menjalankan seluruh tahapan ETL secara berurutan.
"""
import sys
import os
import time

sys.path.insert(0, '/home/aseps/MCP')
from scripts.etl.db_helper import get_connection
import scripts.etl.ingest_verifikator as etl1
import scripts.etl.ingest_pdrb_makro as etl2
import scripts.etl.ingest_kertas_kerja as etl3

def main():
    print("=================================================================")
    print("🚀 MEMULAI PIPELINE ETL RAKOR PERTUMBUHAN EKONOMI (POSTGRESQL)")
    print("=================================================================")
    start_time = time.time()

    print("\n--- [LANGKAH 1] Ingest Verifikator & Referensi Wilayah ---")
    etl1.run()

    print("\n--- [LANGKAH 2] Ingest Data Makro PDRB BPS (Q1 & Q2 2026) ---")
    etl2.run()

    print("\n--- [LANGKAH 3] Ingest 137 Kertas Kerja Daerah (60 Folder) ---")
    etl3.run()

    # Verifikasi Row Counts
    print("\n=================================================================")
    print("🔍 VERIFIKASI AKHIR DATABASE POSTGRESQL:")
    print("=================================================================")
    conn = get_connection()
    cur = conn.cursor()

    tables = [
        ('ref_pulau', 'Pulau'),
        ('ref_provinsi', 'Provinsi'),
        ('users_verifikator', 'Akun Verifikator'),
        ('fact_pdrb_lapangan_usaha', 'Fakta PDRB Lapangan Usaha'),
        ('fact_pdrb_pengeluaran', 'Fakta PDRB Pengeluaran'),
        ('trx_kertas_kerja_submission', 'Kertas Kerja Terkumpul')
    ]

    for tbl, label in tables:
        cur.execute(f"SELECT COUNT(*) FROM {tbl};")
        cnt = cur.fetchone()[0]
        print(f"  * {label} (`{tbl}`): {cnt:,} baris")

    cur.close()
    conn.close()

    elapsed = time.time() - start_time
    print(f"\n✨ Selesai dalam {elapsed:.2f} detik.")

if __name__ == '__main__':
    main()
