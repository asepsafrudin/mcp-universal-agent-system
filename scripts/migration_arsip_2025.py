#!/usr/bin/env python3
"""
DDL Script: Membuat schema 'arsip' dan tabel relasional untuk Arsip Korespondensi 2025.
"""
import os
import sys
import psycopg
from dotenv import load_dotenv
from scripts.load_env import load_env

sys.path.insert(0, "/home/aseps/MCP")
load_env()

db_host = os.getenv("PG_HOST", "localhost")
db_port = os.getenv("PG_PORT", "5433")
db_name = os.getenv("PG_DATABASE", "mcp_knowledge")
db_user = os.getenv("PG_USER", "mcp_user")
db_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

conn = psycopg.connect(
    host=db_host, port=int(db_port),
    dbname=db_name, user=db_user, password=db_password,
    autocommit=True
)

def run_sql(cur, sql, description):
    try:
        cur.execute(sql)
        print(f"✅ {description}")
    except Exception as e:
        print(f"❌ Error saat {description}: {e}")

with conn.cursor() as cur:
    print("=== Memulai Pembuatan Schema Arsip 2025 ===")
    
    # 1. Buat Schema
    run_sql(cur, "CREATE SCHEMA IF NOT EXISTS arsip;", "Buat schema 'arsip'")
    
    # 2. Tabel Surat Masuk
    sql_surat_masuk = """
    CREATE TABLE IF NOT EXISTS arsip.surat_masuk (
        kode_surat VARCHAR(50) PRIMARY KEY, -- Format 0001/L (Col I)
        pengirim TEXT,                      -- Col B
        no_surat TEXT,                      -- Col C
        tgl_surat TEXT,                     -- Col D
        tgl_terima TEXT,                    -- Col E
        perihal TEXT,                       -- Col F
        file_link TEXT,                     -- Col G (Termasuk extract URL)
        disposisi_awal TEXT,                -- Col H
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
***REMOVED***
    run_sql(cur, sql_surat_masuk, "Buat tabel 'arsip.surat_masuk'")
    
    # 3. Tabel Disposisi Dirjen
    sql_dispo_dirjen = """
    CREATE TABLE IF NOT EXISTS arsip.dispo_dirjen (
        id SERIAL PRIMARY KEY,
        kode_surat VARCHAR(50) REFERENCES arsip.surat_masuk(kode_surat) ON DELETE CASCADE, -- Col A
        catatan_dirjen TEXT, -- Col D
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
***REMOVED***
    run_sql(cur, sql_dispo_dirjen, "Buat tabel 'arsip.dispo_dirjen'")
    
    # 4. Tabel Disposisi TU Pim
    sql_dispo_tupim = """
    CREATE TABLE IF NOT EXISTS arsip.dispo_tupim (
        id SERIAL PRIMARY KEY,
        kode_surat VARCHAR(50) REFERENCES arsip.surat_masuk(kode_surat) ON DELETE CASCADE, -- Col B
        tujuan_catatan TEXT, -- Gabungan Col C-H yang berisi data
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
***REMOVED***
    run_sql(cur, sql_dispo_tupim, "Buat tabel 'arsip.dispo_tupim'")
    
    # 5. Tabel Disposisi Ses
    sql_dispo_ses = """
    CREATE TABLE IF NOT EXISTS arsip.dispo_ses (
        id SERIAL PRIMARY KEY,
        kode_surat VARCHAR(50) REFERENCES arsip.surat_masuk(kode_surat) ON DELETE CASCADE, -- Col B
        tujuan_catatan TEXT, -- Gabungan Col C-H yang berisi data
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
***REMOVED***
    run_sql(cur, sql_dispo_ses, "Buat tabel 'arsip.dispo_ses'")
    
    # 6. View Kesatuan
    sql_view = """
    CREATE OR REPLACE VIEW arsip.v_korespondensi_utuh AS
    SELECT 
        sm.kode_surat,
        sm.pengirim,
        sm.no_surat,
        sm.tgl_surat,
        sm.tgl_terima,
        sm.perihal,
        sm.file_link,
        sm.disposisi_awal,
        COALESCE(string_agg(DISTINCT dd.catatan_dirjen, ' | '), '') AS catatan_dirjen,
        COALESCE(string_agg(DISTINCT dt.tujuan_catatan, ' | '), '') AS disposisi_tupim,
        COALESCE(string_agg(DISTINCT ds.tujuan_catatan, ' | '), '') AS disposisi_ses
    FROM arsip.surat_masuk sm
    LEFT JOIN arsip.dispo_dirjen dd ON sm.kode_surat = dd.kode_surat
    LEFT JOIN arsip.dispo_tupim dt ON sm.kode_surat = dt.kode_surat
    LEFT JOIN arsip.dispo_ses ds ON sm.kode_surat = ds.kode_surat
    GROUP BY 
        sm.kode_surat, sm.pengirim, sm.no_surat, sm.tgl_surat, 
        sm.tgl_terima, sm.perihal, sm.file_link, sm.disposisi_awal;
***REMOVED***
    run_sql(cur, sql_view, "Buat VIEW 'arsip.v_korespondensi_utuh'")

    print("\n=== Selesai ===")

conn.close()
