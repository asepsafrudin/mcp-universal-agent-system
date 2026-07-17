#!/usr/bin/env python3
"""
Migration: Static Schema Separation (Opsi A)
==============================================
- Buat schema 'static' di PostgreSQL
- Pindahkan 12 tabel regulasi & referensi ke schema 'static'
- Buat backward-compatible READ-ONLY views di schema 'public'
- Tidak ada perubahan kode aplikasi (views transparan)
"""
import os
import sys
from dotenv import load_dotenv

workspace_path = "/home/aseps/MCP"
load_dotenv(os.path.join(workspace_path, ".env"))

db_host = os.getenv("PG_HOST", "localhost")
db_port = os.getenv("PG_PORT", "5433")
db_name = os.getenv("PG_DATABASE", "mcp_knowledge")
db_user = os.getenv("PG_USER", "mcp_user")
db_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

try:
    import psycopg
    conn = psycopg.connect(
        host=db_host, port=int(db_port),
        dbname=db_name, user=db_user, password=db_password,
        autocommit=False
    )
    print("✅ Koneksi database berhasil")
except Exception as e:
    print(f"❌ Gagal koneksi: {e}")
    sys.exit(1)

# Daftar tabel statis yang akan dipindah
STATIC_TABLES = [
    "uu23_metadata",
    "uu23_bab",
    "uu23_pasal",
    "uu23_ayat",
    "uu23_butir",
    "uu23_lampiran_bidang",
    "uu23_lampiran_sub_urusan",
    "uu23_lampiran_kewenangan",
    "uu23_lampiran_kewenangan_butir",
    "dari_lookup",
    "staff_details",
    "korespondensi_source_config",
]

def run(cur, conn, step_name, sql):
    try:
        cur.execute(sql)
        conn.commit()
        print(f"  ✅ {step_name}")
        return True
    except Exception as e:
        conn.rollback()
        print(f"  ❌ {step_name}: {e}")
        return False

with conn.cursor() as cur:

    # ── Phase 4A.1: Buat schema static ────────────────────────
    print("\n=== Phase 4A.1: Buat schema 'static' ===")
    run(cur, conn, "CREATE SCHEMA static", "CREATE SCHEMA IF NOT EXISTS static;")

    # ── Phase 4A.2: Pindahkan tabel ke schema static ──────────
    print("\n=== Phase 4A.2: Pindahkan tabel ke schema 'static' ===")
    for table in STATIC_TABLES:
        # Cek apakah tabel masih di public
        cur.execute("""
            SELECT table_schema FROM information_schema.tables
            WHERE table_name = %s AND table_schema = 'public' AND table_type = 'BASE TABLE';
    ***REMOVED***, (table,))
        result = cur.fetchone()
        if result:
            run(cur, conn, f"Move {table} → static.{table}",
                f"ALTER TABLE public.{table} SET SCHEMA static;")
        else:
            # Check if already in static
            cur.execute("""
                SELECT table_schema FROM information_schema.tables
                WHERE table_name = %s AND table_schema = 'static';
        ***REMOVED***, (table,))
            if cur.fetchone():
                print(f"  ⏭️  {table}: sudah di schema 'static', skip")
            else:
                print(f"  ⚠️  {table}: tidak ditemukan di public atau static")

    # ── Phase 4A.3: Buat backward-compatible READ-ONLY views ──
    print("\n=== Phase 4A.3: Buat backward-compatible views di 'public' ===")
    for table in STATIC_TABLES:
        # Drop existing view if any (might be old)
        run(cur, conn, f"Drop old view public.{table} if exists",
            f"DROP VIEW IF EXISTS public.{table};")
        # Create read-only view
        run(cur, conn, f"Create view public.{table} → static.{table}",
            f"CREATE OR REPLACE VIEW public.{table} AS SELECT * FROM static.{table};")

    # ── Phase 4A.4: Grant permissions ─────────────────────────
    print("\n=== Phase 4A.4: Set permissions ===")
    run(cur, conn, "Grant USAGE on schema static to mcp_user",
        "GRANT USAGE ON SCHEMA static TO mcp_user;")
    run(cur, conn, "Grant SELECT on all tables in schema static to mcp_user",
        "GRANT SELECT ON ALL TABLES IN SCHEMA static TO mcp_user;")

    # ── Verification ──────────────────────────────────────────
    print("\n=== Verifikasi ===")
    cur.execute("""
        SELECT table_name, table_schema, table_type
        FROM information_schema.tables
        WHERE table_name = ANY(%s)
        ORDER BY table_schema, table_name;
***REMOVED***, (STATIC_TABLES,))
    rows = cur.fetchall()
    print(f"  Ditemukan {len(rows)} entri:")
    for r in rows:
        icon = "🪨" if r[1] == 'static' else "👁️"
        print(f"  {icon} {r[1]}.{r[0]} [{r[2]}]")

    print("\n✅ Phase 4A selesai!")

conn.close()
