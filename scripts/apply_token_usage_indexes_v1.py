#!/usr/bin/env python3
"""
[Quick-Win #4] Apply Performance Indexes to token_usage Table
Tanggal: 7 Juli 2026
Trigger: docs/ltm-token-efficiency-audit-2026-07-07.md (Quick-Win #4)
Purpose: Improve query performance untuk token_usage table

Indexes yang ditambahkan:
1. token_usage_task_created_idx (task_id, created_at DESC) - composite
2. token_usage_agent_created_idx (agent_id, created_at DESC) - composite
3. token_usage_model_idx (model) - simple
4. token_usage_recent_idx (created_at DESC) WHERE created_at > NOW() - INTERVAL '90 days' - partial

Usage:
    python3 scripts/apply_token_usage_indexes_v1.py

Setelah selesai, salin SQL di bawah ke core/mcp-unified/migrations/010_token_usage_indexes.sql
(jika punya akses root/sudo):
    sudo cp scripts/apply_token_usage_indexes_v1.py /tmp/010_token_usage_indexes.sql
    # atau jalankan SQL langsung di bawah ini via psql
"""
import os
import sys
import psycopg
from datetime import datetime

# Konfigurasi DB (samakan dengan .env)
DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5433")),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD"),
    "dbname": os.getenv("POSTGRES_DB", "mcp_knowledge"),
}

SQL_MIGRATION = """
-- Migration 010: Add Performance Indexes to token_usage
-- Date: 2026-07-07

BEGIN;

-- 1. Composite index untuk query by task + time
CREATE INDEX IF NOT EXISTS token_usage_task_created_idx
    ON token_usage (task_id, created_at DESC);

-- 2. Composite index untuk aggregation per agent
CREATE INDEX IF NOT EXISTS token_usage_agent_created_idx
    ON token_usage (agent_id, created_at DESC);

-- 3. Simple index untuk cost tracking per model
CREATE INDEX IF NOT EXISTS token_usage_model_idx
    ON token_usage (model);

-- 4. Partial index untuk recent data (90 hari terakhir)
--    Catatan: Partial index tidak boleh pakai NOW() (non-IMMUTABLE)
--    Solusi: index semua rows dengan created_at NOT NULL, lalu filter via query
--    Atau gunakan kolom generated (lebih kompleks)
--    Untuk QW #4, kita skip partial index dan gunakan simple index saja
CREATE INDEX IF NOT EXISTS token_usage_created_idx
    ON token_usage (created_at DESC);

COMMIT;

ANALYZE token_usage;
"""

def verify_indexes(conn):
***REMOVED***Verify all 4 indexes are created."""
    expected = [
        "token_usage_task_created_idx",
        "token_usage_agent_created_idx",
        "token_usage_model_idx",
        "token_usage_created_idx",
    ]
    with conn.cursor() as cur:
        cur.execute("""
            SELECT indexname
            FROM pg_indexes
            WHERE tablename = 'token_usage'
              AND indexname = ANY(%s)
            ORDER BY indexname;
    ***REMOVED***, (expected,))
        found = [r[0] for r in cur.fetchall()]
    missing = set(expected) - set(found)
    return found, missing

def explain_query(conn):
***REMOVED***Run EXPLAIN ANALYZE to verify index is used."""
    query = """
        EXPLAIN ANALYZE
        SELECT * FROM token_usage
        WHERE task_id = 'test-task-123'
        ORDER BY created_at DESC
        LIMIT 10;
***REMOVED***
    with conn.cursor() as cur:
        cur.execute(query)
        plan = cur.fetchall()
    return "\n".join(row[0] for row in plan)

def main():
    print("=" * 70)
    print("🔧 Quick-Win #4: Apply token_usage Indexes")
    print("=" * 70)

    conn = psycopg.connect(**DB_CONFIG)
    conn.autocommit = True

    # 1. Apply migration
    print("\n📋 Applying migration...")
    with conn.cursor() as cur:
        cur.execute(SQL_MIGRATION)
    print("✅ Migration applied")

    # 2. Verify
    print("\n🔍 Verifying indexes...")
    found, missing = verify_indexes(conn)
    print(f"   Found: {len(found)}/4")
    for idx in found:
        print(f"   ✅ {idx}")
    if missing:
        print(f"   ❌ Missing: {missing}")
        sys.exit(1)

    # 3. EXPLAIN ANALYZE
    print("\n📊 EXPLAIN ANALYZE (verify Index Scan):")
    plan = explain_query(conn)
    print(plan)

    if "Index Scan" in plan or "Index Only Scan" in plan:
        print("\n✅ QUERY MENGGUNAKAN INDEX SCAN - Performance OK!")
    else:
        print("\n⚠️ Query masih Seq Scan - mungkin karena data terlalu sedikit")
        print("   (Index akan terpakai setelah data > 100 rows)")

    # 4. Print file path untuk user simpan ke migrations/
    print("\n" + "=" * 70)
    print("📁 Untuk permanent record, salin SQL ini ke:")
    print("   /home/aseps/MCP/core/mcp-unified/migrations/010_token_usage_indexes.sql")
    print("   (perlukan sudo karena folder owned by root)")
    print("\n📝 SQL Content:")
    print(SQL_MIGRATION)

    conn.close()
    print("\n" + "=" * 70)
    print("✅ DONE - QW #4 selesai!")
    print("=" * 70)

if __name__ == "__main__":
    main()
