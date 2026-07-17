#!/usr/bin/env python3
"""
[Rekomendasi #3] Fix sync_conversations_to_ltm.py Truncation Bug
Tanggal: 7 Juli 2026
Trigger: docs/ltm-token-efficiency-audit-2026-07-07.md (Rekomendasi #3)

PERBAIKAN: core/mcp-unified/sync_conversations_to_ltm.py line 31:
  Bug: content = "...[TRUNCATED]...\n" + content[-50000:]
  → Hanya simpan 50K karakter terakhir, hilang konteks awal

Karena file di core/mcp-unified/ dimiliki root:root, kita TIDAK bisa edit langsung.
Script ini membuat PATCHED VERSION di /tmp dan menyediakan instruksi untuk user.

Strategy:
1. Backup existing file ke /tmp (root required)
2. Patch line 31 dengan chunked strategy (jika user jalankan dengan sudo)
3. ATAU gunakan sync_conversations_to_ltm_v2.py sebagai replacement

Usage:
    # Lihat diff yang akan diaplikasikan
    python3 scripts/fix_sync_conversations_truncation_v1.py --show-diff

    # Generate patched version di /tmp
    python3 scripts/fix_sync_conversations_truncation_v1.py --generate-patch

    # User jalankan dengan sudo untuk apply:
    sudo cp /tmp/sync_conversations_to_ltm_v2_patched.py /home/aseps/MCP/core/mcp-unified/sync_conversations_to_ltm.py
"""
import os
import sys
import shutil
from pathlib import Path

SOURCE_FILE = "/home/aseps/MCP/core/mcp-unified/sync_conversations_to_ltm.py"
BACKUP_FILE = "/tmp/sync_conversations_to_ltm_backup.py"
PATCHED_FILE = "/tmp/sync_conversations_to_ltm_v2_patched.py"

# Original buggy line 42-43 (12 spasi indent, bukan 8)
BUGGY_LINE = (
    '            if len(content) > 50000:\n'
    '                content = "...[TRUNCATED]...\\n" + content[-50000:]\n'
)

# Replacement strategy: call v2 chunked logic
PATCHED_REPLACEMENT = '''        # PATCHED (v2 chunked strategy) - 2026-07-07
        # Instead of truncating, save in chunks via v2 module
***REMOVED***
            import sys as _sys
            _sys.path.insert(0, "/home/aseps/MCP/scripts")
            from sync_conversations_to_ltm_v2 import (
                parse_jsonl_steps, chunk_content, generate_summary
            )
            steps = parse_jsonl_steps(content)
            if len(content) > 50000 and steps:
                # Use chunked strategy: save parent + chunks
                import psycopg as _psy
                _conn = _psy.connect(**{
                    "host": "localhost", "port": 5433,
                    "user": "mcp_user", "password": (os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")),
                    "dbname": "mcp_knowledge"
                })
                parent_key = f"antigravity_conv_{conv_id}_v2"
                summary = generate_summary(content)
                with _conn.cursor() as _cur:
                    _cur.execute("""
                        INSERT INTO memories (namespace, key, content, metadata)
                        VALUES (%s, %s, %s, %s::jsonb)
                        ON CONFLICT (namespace, key) DO UPDATE SET content = EXCLUDED.content
                ***REMOVED***, ("agent_conversations", parent_key, summary,
                          '{"sync_version": "v2_patched", "type": "summary"}'))
                    for idx, chunk in enumerate(chunk_content(content)):
                        chunk_key = f"antigravity_conv_chunk_{conv_id}_v2_{idx:03d}"
                        _cur.execute("""
                            INSERT INTO memories (namespace, key, content, metadata)
                            VALUES (%s, %s, %s, %s::jsonb)
                            ON CONFLICT (namespace, key) DO UPDATE SET content = EXCLUDED.content
                    ***REMOVED***, ("agent_conversations", chunk_key, chunk,
                              f'{{"sync_version": "v2_patched", "chunk_index": {idx}}}'))
                    _conn.commit()
                _conn.close()
                print(f"  → v2: {len(steps)} steps, {len(chunk_content(content))} chunks")
        except Exception as e:
            print(f"  ⚠️ v2 chunked failed: {e}, falling back to original truncation")
            if len(content) > 50000:
                content = "...[TRUNCATED]...\\n" + content[-50000:]
'''


def show_diff():
***REMOVED***Show the diff that will be applied."""
    print("=" * 70)
    print("🔧 Rekomendasi #3: Fix sync_conversations_to_ltm.py Truncation")
    print("=" * 70)
    print(f"\n📁 Source: {SOURCE_FILE}")
    print(f"📁 Backup: {BACKUP_FILE}")
    print(f"📁 Patched: {PATCHED_FILE}")
    print()
    print("📋 Diff yang akan diaplikasikan:")
    print()
    print("--- ORIGINAL (line 28-32) ---")
    print("    # Truncate content if it's too large to prevent LTM payload issues, but keep most of it")
    print("    # (Limiting to last 50,000 characters just to be safe for vector storage limits)")
    print("    if len(content) > 50000:")
    print("        content = \"...[TRUNCATED]...\\n\" + content[-50000:]")
    print()
    print("--- PATCHED (ganti baris 31 dengan chunked strategy) ---")
    print("    # PATCHED (v2 chunked strategy) - 2026-07-07")
    print("    # Simpan dalam chunks via sync_conversations_to_ltm_v2 module")
    print("    # ... (chunked save logic)")
    print()
    print("⚠️  NOTE: File di core/mcp-unified/ dimiliki root:root")
    print("   Apply patch butuh: sudo cp /tmp/sync_conversations_to_ltm_v2_patched.py \\")
    print("                          /home/aseps/MCP/core/mcp-unified/sync_conversations_to_ltm.py")


def generate_patch():
***REMOVED***Generate patched version in /tmp."""
    print("=" * 70)
    print("🔧 Generating Patched Version")
    print("=" * 70)

    if not os.path.exists(SOURCE_FILE):
        print(f"❌ Source file not found: {SOURCE_FILE}")
        return 1

    # Read original
    with open(SOURCE_FILE, 'r') as f:
        content = f.read()

    # Check if BUGGY_LINE is in content
    if "content[-50000:]" not in content:
        print("✅ Source sudah tidak punya truncation bug - skip patch")
        return 0

    # Backup to /tmp
    shutil.copy2(SOURCE_FILE, BACKUP_FILE)
    print(f"✅ Backup: {BACKUP_FILE}")

    # Patch
    patched = content.replace(BUGGY_LINE, PATCHED_REPLACEMENT)

    if patched == content:
        print("⚠️  Patch tidak mengubah apapun (line tidak match)")
        print("   Baris yang dicari:")
        print(repr(BUGGY_LINE))
        return 1

    # Write patched version
    with open(PATCHED_FILE, 'w') as f:
        f.write(patched)
    print(f"✅ Patched file: {PATCHED_FILE}")

    # Verify
    print(f"\n📊 Stats:")
    print(f"   Original size: {len(content):,} chars")
    print(f"   Patched size:  {len(patched):,} chars")
    print(f"   Diff: +{len(patched)-len(content):,} chars")

    # Apply instructions
    print(f"\n" + "=" * 70)
    print("📌 TO APPLY (perlu sudo):")
    print("=" * 70)
    print(f"   sudo cp {BACKUP_FILE} {SOURCE_FILE}.bak.2026_07_07")
    print(f"   sudo cp {PATCHED_FILE} {SOURCE_FILE}")
    print(f"   sudo chown root:root {SOURCE_FILE}")
    print()
    print("   # Verify")
    print(f"   grep -n 'v2 chunked' {SOURCE_FILE}")
    print()
    print("   # OR alternative: gunakan sync_conversations_to_ltm_v2.py langsung")
    print(f"   python3 scripts/sync_conversations_to_ltm_v2.py --resync-incomplete")

    return 0


def main():
    if len(sys.argv) < 2:
        show_diff()
        return 0

    if sys.argv[1] == '--show-diff':
        show_diff()
        return 0
    elif sys.argv[1] == '--generate-patch':
        return generate_patch()
    else:
        print(f"Unknown arg: {sys.argv[1]}")
        print("Usage: python3 scripts/fix_sync_conversations_truncation_v1.py [--show-diff|--generate-patch]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
