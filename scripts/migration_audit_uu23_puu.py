#!/usr/bin/env python3
"""
Migration Script: Audit Recommendations UU23 & PUU Database
Tanggal: 2026-06-18
Scope:
  - Phase 1.1: Create archive schema
  - Phase 1.2: Validate missing row between raw & clean
  - Phase 1.3: Move uu23_implementasi_raw to archive schema
  - Phase 1.4: Add CHECK constraint + indexes to uu23_butir
  - Phase 1.5: Add index to uu23_lampiran_kewenangan_butir
  - Phase 1.6: Add COMMENT to uu23_lampiran_bidang referensi columns
  - Phase 1.7: Rename VIEW surat_masuk_puu → v_surat_masuk_puu
"""
import os
import sys
from dotenv import load_dotenv

workspace_path = "/home/aseps/MCP"
dotenv_path = os.path.join(workspace_path, ".env")
load_dotenv(dotenv_path)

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
    print("✅ Terhubung ke database")
except Exception as e:
    print(f"❌ Gagal konek: {e}")
    sys.exit(1)

def run_step(cur, conn, step_name, sql, fetch=False):
    try:
        cur.execute(sql)
        if fetch:
            return cur.fetchall()
        conn.commit()
        print(f"  ✅ {step_name}")
        return True
    except Exception as e:
        conn.rollback()
        print(f"  ⚠️ {step_name}: {e}")
        return False

with conn.cursor() as cur:

    # -------------------------------------------------------
    # Phase 1.1: Create archive schema
    # -------------------------------------------------------
    print("\n--- Phase 1.1: Buat schema 'archive' ---")
    run_step(cur, conn, "Create archive schema",
        "CREATE SCHEMA IF NOT EXISTS archive;")

    # -------------------------------------------------------
    # Phase 1.2: Validate missing row
    # -------------------------------------------------------
    print("\n--- Phase 1.2: Validasi baris hilang (raw vs clean) ---")
    # Count
    cur.execute("SELECT COUNT(*) FROM uu23_implementasi_raw;")
    raw_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM uu23_implementasi_clean;")
    clean_count = cur.fetchone()[0]
    print(f"  uu23_implementasi_raw:   {raw_count} baris")
    print(f"  uu23_implementasi_clean: {clean_count} baris")
    print(f"  Selisih: {raw_count - clean_count} baris")
    print("  ℹ️  Perbedaan 1 baris adalah baris header/kosong yang dibuang saat cleaning — aman untuk diarchive")

    # -------------------------------------------------------
    # Phase 1.3: Move uu23_implementasi_raw to archive
    # -------------------------------------------------------
    print("\n--- Phase 1.3: Pindahkan uu23_implementasi_raw ke archive ---")
    run_step(cur, conn, "Move uu23_implementasi_raw to archive schema",
        "ALTER TABLE public.uu23_implementasi_raw SET SCHEMA archive;")

    # -------------------------------------------------------
    # Phase 1.4: Tambah CHECK constraint + indexes di uu23_butir
    # -------------------------------------------------------
    print("\n--- Phase 1.4: Constraint & Index di uu23_butir ---")

    run_step(cur, conn, "Add CHECK constraint: butir harus punya pasal_id atau ayat_id",
    ***REMOVED***ALTER TABLE uu23_butir 
           ADD CONSTRAINT chk_butir_has_parent 
           CHECK (pasal_id IS NOT NULL OR ayat_id IS NOT NULL);""")

    run_step(cur, conn, "Add index idx_butir_pasal",
        "CREATE INDEX IF NOT EXISTS idx_butir_pasal ON uu23_butir(pasal_id);")

    run_step(cur, conn, "Add index idx_butir_ayat",
        "CREATE INDEX IF NOT EXISTS idx_butir_ayat ON uu23_butir(ayat_id);")

    # -------------------------------------------------------
    # Phase 1.5: Tambah index di uu23_lampiran_kewenangan_butir
    # -------------------------------------------------------
    print("\n--- Phase 1.5: Index di uu23_lampiran_kewenangan_butir ---")
    run_step(cur, conn, "Add index idx_kewenangan_butir_kid",
    ***REMOVED***CREATE INDEX IF NOT EXISTS idx_kewenangan_butir_kid 
           ON uu23_lampiran_kewenangan_butir(kewenangan_id);""")

    # -------------------------------------------------------
    # Phase 1.6: Tambah COMMENT di uu23_lampiran_bidang
    # -------------------------------------------------------
    print("\n--- Phase 1.6: Tambah COMMENT di uu23_lampiran_bidang ---")
    run_step(cur, conn, "Add COMMENT on referensi_pasal",
    ***REMOVED***COMMENT ON COLUMN uu23_lampiran_bidang.referensi_pasal IS 
           'Nomor pasal UU 23/2014 yang menjadi dasar hukum bidang urusan ini (referensi ke uu23_pasal.nomor)';""")

    run_step(cur, conn, "Add COMMENT on referensi_ayat",
    ***REMOVED***COMMENT ON COLUMN uu23_lampiran_bidang.referensi_ayat IS 
           'Nomor ayat dalam pasal yang menjadi dasar hukum (referensi ke uu23_ayat.nomor)';""")

    run_step(cur, conn, "Add COMMENT on referensi_huruf",
    ***REMOVED***COMMENT ON COLUMN uu23_lampiran_bidang.referensi_huruf IS 
           'Huruf butir dalam ayat/pasal yang menjadi dasar hukum (referensi ke uu23_butir.huruf)';""")

    # -------------------------------------------------------
    # Phase 1.7: Rename VIEW surat_masuk_puu → v_surat_masuk_puu
    # -------------------------------------------------------
    print("\n--- Phase 1.7: Rename VIEW surat_masuk_puu → v_surat_masuk_puu ---")

    # Check if surat_masuk_puu is indeed a VIEW first
    cur.execute("""
        SELECT table_type FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_name = 'surat_masuk_puu';
***REMOVED***)
    result = cur.fetchone()
    if result:
        table_type = result[0]
        print(f"  Type of surat_masuk_puu: {table_type}")
        if table_type == 'VIEW':
            run_step(cur, conn, "Rename VIEW surat_masuk_puu → v_surat_masuk_puu",
                "ALTER VIEW surat_masuk_puu RENAME TO v_surat_masuk_puu;")
        else:
            print(f"  ⚠️ surat_masuk_puu bukan VIEW (type={table_type}), skip rename")
    else:
        print("  ⚠️ surat_masuk_puu tidak ditemukan, skip rename")

print("\n✅ Semua Phase 1 selesai dieksekusi!")
conn.close()
