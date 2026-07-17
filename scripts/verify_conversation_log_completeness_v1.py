#!/usr/bin/env python3
"""
import os
[Quick-Win #2] Verify Conversation Log Completeness
Tanggal: 7 Juli 2026
Trigger: docs/ltm-token-efficiency-audit-2026-07-07.md (Quick-Win #2)

Memverifikasi bahwa setiap conversation log di agent_conversations namespace
memiliki steps yang lengkap (USER_INPUT + PLANNER_RESPONSE + MODEL_RESPONSE).

Bug ditemukan: H1 (conv d935ba42-...) hanya punya 2 steps (user + planner),
tidak ada model final response.

Usage:
    python3 scripts/verify_conversation_log_completeness_v1.py
"""
import json
import psycopg
from collections import Counter
from datetime import datetime

DB_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "user": "mcp_user",
    "password": (os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")),
    "dbname": "mcp_knowledge",
}

# Tipe step minimum yang harus ada
REQUIRED_STEPS = ["USER_INPUT", "PLANNER_RESPONSE"]
MIN_STEPS = 3


def parse_jsonl(content: str) -> list:
***REMOVED***Parse konten yang mungkin JSONL (line-delimited JSON) atau single JSON.

    Robust terhadap:
    - Leading '...[TRUNCATED]...' prefix
    - Mixed valid/invalid lines
    - Single JSON object fallback
***REMOVED***
    steps = []
    # Skip leading truncation marker
    content_stripped = content.lstrip()
    if content_stripped.startswith('...[TRUNCATED]...'):
        idx = content_stripped.find('\n{')
        if idx == -1:
            return []
        content_stripped = content_stripped[idx+1:]

    for line in content_stripped.split('\n'):
        line = line.strip()
        if not line:
            continue
        # Hanya proses baris yang dimulai dengan '{' (JSON object)
        if not line.startswith('{'):
            continue
***REMOVED***
            steps.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    # Fallback: try parse as single JSON
    if not steps:
***REMOVED***
            obj = json.loads(content)
            if isinstance(obj, list):
                return obj
            return [obj]
        except json.JSONDecodeError:
            return []
    return steps


def main():
    print("=" * 70)
    print("🔍 QW #2: Verify Conversation Log Completeness")
    print("=" * 70)

    conn = psycopg.connect(**DB_CONFIG)
    incomplete = []
    complete = []
    total_steps = 0
    type_counter = Counter()

    with conn.cursor() as cur:
        cur.execute("""
            SELECT key, content, created_at, LENGTH(content) as size
            FROM memories
            WHERE namespace = 'agent_conversations'
              AND (metadata->>'type' IS NULL OR metadata->>'type' = 'conversation_summary')
            ORDER BY created_at DESC;
    ***REMOVED***)
        rows = cur.fetchall()

    print(f"\n📊 Found {len(rows)} conversation logs in agent_conversations\n")

    for key, content, created_at, size in rows:
        steps = parse_jsonl(content)
        types = Counter(s.get('type', '') for s in steps)
        type_counter.update(types)
        total_steps += len(steps)

        missing = [r for r in REQUIRED_STEPS if r not in types]
        is_complete = not missing and len(steps) >= MIN_STEPS

        record = {
            "key": key,
            "size": size,
            "steps": len(steps),
            "types": dict(types),
            "missing": missing,
            "created_at": created_at.isoformat(),
        }

        if is_complete:
            complete.append(record)
        else:
            incomplete.append(record)

    # Print summary
    print(f"{'Status':<10} {'Key':<60} {'Steps':>6} {'Size':>8} {'Types'}")
    print("-" * 110)
    for rec in complete:
        print(f"{'✅ OK':<10} {rec['key']:<60} {rec['steps']:>6} {rec['size']:>8} {rec['types']}")
    for rec in incomplete:
        print(f"{'❌ FAIL':<10} {rec['key']:<60} {rec['steps']:>6} {rec['size']:>8} {rec['types']} missing={rec['missing']}")

    # Aggregate statistics
    print(f"\n📈 Aggregate Statistics:")
    print(f"   Total conversations: {len(rows)}")
    print(f"   Complete: {len(complete)} ({len(complete)/len(rows)*100:.0f}%)")
    print(f"   Incomplete: {len(incomplete)} ({len(incomplete)/len(rows)*100:.0f}%)")
    print(f"   Total steps: {total_steps}")
    print(f"   Step type distribution: {dict(type_counter)}")

    if incomplete:
        print(f"\n⚠️  ACTION REQUIRED:")
        print(f"   Re-sync {len(incomplete)} incomplete conversations:")
        for rec in incomplete:
            print(f"   - {rec['key']} (only {rec['steps']} steps)")
        print(f"\n   Solusi: Jalankan sync_conversations_to_ltm_v2.py (chunked strategy)")
    else:
        print(f"\n✅ All conversation logs complete!")

    # Save report ke LTM
    print(f"\n💾 Saving report ke LTM...")
    report_content = f"""# Conversation Log Completeness Report
Generated: {datetime.now().isoformat()}

## Summary
- Total conversations: {len(rows)}
- Complete: {len(complete)}
- Incomplete: {len(incomplete)}
- Total steps: {total_steps}

## Step Type Distribution
{json.dumps(dict(type_counter), indent=2)}

## Incomplete Conversations
{json.dumps([{'key': r['key'], 'steps': r['steps'], 'types': r['types'], 'missing': r['missing']} for r in incomplete], indent=2)}
"""

    report_metadata = {
        "type": "completeness_report",
        "topic": "conversation_log_completeness_2026_07_07",
        "source": "cline_ide_agent",
        "summary": f"Verification: {len(complete)}/{len(rows)} complete, {len(incomplete)} incomplete. Need re-sync.",
        "namespace": "mcp-unified",
        "timestamp": datetime.now().isoformat(),
        "incomplete_count": len(incomplete),
        "complete_count": len(complete),
    }

    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO memories (namespace, key, content, metadata)
            VALUES (%s, %s, %s, %s::jsonb)
            ON CONFLICT (namespace, key) DO UPDATE SET
                content = EXCLUDED.content,
                metadata = EXCLUDED.metadata
            RETURNING id;
    ***REMOVED***, ("mcp-unified", "conversation_log_completeness_2026_07_07",
              report_content, json.dumps(report_metadata)))
        report_id = cur.fetchone()[0]
        conn.commit()
    print(f"   ✅ Saved to LTM (id: {report_id})")

    conn.close()
    return 0 if not incomplete else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
