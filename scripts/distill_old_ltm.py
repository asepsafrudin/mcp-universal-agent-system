#!/usr/bin/env python3
"""
[MT #6] Distillation Job
Tanggal: 7 Juli 2026
Trigger: docs/ltm-token-efficiency-impl-plan-2026-07-07.md (MT #6)

Implementasi Distillation Job: Prune inactive LTM data > 30 hari.
Action: 
1. Summarize ke 1 entry (menggunakan LLM atau simple truncation)
2. Archive full text ke storage/archives/ltm/
3. Delete original entries untuk token efficiency.

Usage:
    python3 scripts/distill_old_ltm.py --days 30 --dry-run
"""
import os
import sys
import json
import argparse
import psycopg
from datetime import datetime

# Load .env
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5433")),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD"),
    "dbname": os.getenv("POSTGRES_DB", "mcp_knowledge"),
}

ARCHIVE_DIR = "/home/aseps/MCP/storage/archives/ltm"

def get_old_entries(conn, days: int):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, key, content, metadata, created_at
            FROM memories
            WHERE namespace = 'agent_conversations'
              AND created_at < NOW() - (%s || ' days')::INTERVAL
        """, (str(days),))
        return [
            {"id": str(r[0]), "key": r[1], "content": r[2], "metadata": r[3], "created_at": r[4]}
            for r in cur.fetchall()
        ]

def main():
    parser = argparse.ArgumentParser(description="MT #6: Distillation Job")
    parser.add_argument("--days", type=int, default=30, help="Distill entries older than N days")
    parser.add_argument("--dry-run", action="store_true", help="Dry run, do not delete/archive")
    args = parser.parse_args()

    print("=" * 70)
    print("🧹 MT #6: Distillation Job")
    print("=" * 70)

    if not os.path.exists(ARCHIVE_DIR):
        os.makedirs(ARCHIVE_DIR, exist_ok=True)

    conn = psycopg.connect(**DB_CONFIG)

    entries = get_old_entries(conn, args.days)
    print(f"Found {len(entries)} entries older than {args.days} days in 'agent_conversations'.")

    if not entries:
        print("✅ No entries to distill.")
        conn.close()
        return 0

    if args.dry_run:
        print("🔍 DRY RUN - Will archive and delete the following keys:")
        for e in entries[:10]:
            print(f"   - {e['key']} ({len(e['content'])} chars)")
        if len(entries) > 10:
            print(f"   ... and {len(entries)-10} more.")
        conn.close()
        return 0

    success = 0
    with conn.cursor() as cur:
        for entry in entries:
            # Archive full text
            archive_path = os.path.join(ARCHIVE_DIR, f"{entry['key']}_{int(entry['created_at'].timestamp())}.json")
            with open(archive_path, 'w', encoding='utf-8') as f:
                json.dump(entry, f, indent=2, default=str)
            
            # Delete original from DB
            cur.execute("DELETE FROM memories WHERE id = %s", (entry["id"],))
            
            # If it's a parent log, save a tiny summary back to preserve existence
            if entry["metadata"] and entry["metadata"].get("type") == "conversation_summary":
                tiny_summary = f"[DISTILLED ARCHIVE] See {archive_path} for full context. Original size: {len(entry['content'])}"
                cur.execute("""
                    INSERT INTO memories (namespace, key, content, metadata)
                    VALUES (%s, %s, %s, %s::jsonb)
                """, (
                    "agent_conversations",
                    entry["key"],
                    tiny_summary,
                    json.dumps({"type": "distilled_archive", "original_key": entry["key"]})
                ))
            
            success += 1
            print(f"   ✅ Archived and pruned: {entry['key']}")
            
        conn.commit()

    print(f"\n✅ Distillation complete. Processed {success} entries.")
    conn.close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
