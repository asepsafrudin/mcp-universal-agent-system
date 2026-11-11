#!/usr/bin/env python3
import os
import sys
from dotenv import load_dotenv

load_dotenv('/home/aseps/MCP/workspace/korespondensi-server/.env')

import psycopg

dsn = os.getenv("DATABASE_URL", "postgresql://mcp_user:mcp_password_2024@127.0.0.1:5433/mcp_knowledge")

print(f"Connecting to {dsn}...")
with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        print("Adding columns to lembar_disposisi if not exist...")
        cur.execute("""
            ALTER TABLE lembar_disposisi
            ADD COLUMN IF NOT EXISTS nomor_surat TEXT,
            ADD COLUMN IF NOT EXISTS tanggal_surat DATE,
            ADD COLUMN IF NOT EXISTS perihal TEXT,
            ADD COLUMN IF NOT EXISTS no_agenda_ses TEXT,
            ADD COLUMN IF NOT EXISTS tindakan JSONB DEFAULT '[]'::jsonb,
            ADD COLUMN IF NOT EXISTS ketua_tim JSONB DEFAULT '[]'::jsonb,
            ADD COLUMN IF NOT EXISTS anggota_tim JSONB DEFAULT '[]'::jsonb,
            ADD COLUMN IF NOT EXISTS catatan_disposisi TEXT,
            ADD COLUMN IF NOT EXISTS penanggung_jawab TEXT DEFAULT 'LADY DIANA HANDAYANI, MH',
            ADD COLUMN IF NOT EXISTS tanggal_disposisi_puu DATE,
            ADD COLUMN IF NOT EXISTS file_scan_url TEXT,
            ADD COLUMN IF NOT EXISTS sumber_surat TEXT DEFAULT 'eksternal';
        """)
        conn.commit()
        print("Migration applied successfully!")

        cur.execute("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'lembar_disposisi' 
            ORDER BY ordinal_position;
        """)
        cols = cur.fetchall()
        print(f"Total columns now: {len(cols)}")
        for c in cols:
            print(f" - {c[0]}: {c[1]}")
