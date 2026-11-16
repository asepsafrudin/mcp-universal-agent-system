#!/usr/bin/env python3
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# ── 1. Redirect stdout to stderr globally during initialization & execution ──
_orig_stdout = sys.stdout
sys.stdout = sys.stderr

# ── 2. Dynamic Path Resolution ─────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = next((str(p) for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), os.path.dirname(os.path.dirname(SCRIPT_DIR)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'core', 'mcp-unified'))

try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
    from memory.longterm import pool, ensure_pool_open
except Exception as e:
    sys.stderr.write(f"Failed to import core modules: {str(e)}\n")
    sys.exit(1)

async def get_stats():
    await ensure_pool_open()
    stats = {}
    
    # 1. Fetch memory count per namespace from PostgreSQL
    try:
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                # Count by namespace
                await cur.execute("SELECT namespace, COUNT(*) FROM memories GROUP BY namespace")
                rows = await cur.fetchall()
                stats['namespaces'] = {row[0]: row[1] for row in rows}
                
                # Total count
                stats['total_memories'] = sum(stats['namespaces'].values())
                
                # Latest entry timestamp
                await cur.execute("SELECT created_at FROM memories ORDER BY created_at DESC LIMIT 1")
                row = await cur.fetchone()
                stats['last_update'] = row[0].isoformat() if row else "N/A"
    except Exception as e:
        sys.stderr.write(f"Database error in memory check: {str(e)}\n")
        stats['namespaces'] = {}
        stats['total_memories'] = 0
        stats['last_update'] = "Error reading DB"

    # 2. Check Ontology file
    ontology_path = os.path.join(PROJECT_ROOT, 'storage', 'admin_data', 'ontology', 'ontology.json')
    if os.path.exists(ontology_path):
        try:
            with open(ontology_path, 'r') as f:
                onto = json.load(f)
                stats['ontology'] = {
                    'concepts': len(onto.get('ontology', {}).get('concepts', {})),
                    'patterns': len(onto.get('ontology', {}).get('patterns', {})),
                    'rules': len(onto.get('ontology', {}).get('rules', {}))
                }
        except Exception as e:
            sys.stderr.write(f"Error parsing ontology: {str(e)}\n")
            stats['ontology'] = "Error parsing file"
    else:
        stats['ontology'] = "Missing"

    # 3. Check Abstraction log status
    log_path = os.path.join(PROJECT_ROOT, 'logs', 'knowledge_abstraction.log')
    if os.path.exists(log_path):
        try:
            with open(log_path, 'r') as f:
                lines = f.readlines()
                last_lines = "".join(lines[-5:])
                if "Synthesis Error" in last_lines or "Failed" in last_lines:
                    stats['abstraction_status'] = "FAIL (See logs)"
                elif "Success" in last_lines or "Synthesized" in last_lines:
                    stats['abstraction_status'] = "SUCCESS"
                else:
                    stats['abstraction_status'] = "UNKNOWN"
        except Exception as e:
            sys.stderr.write(f"Error reading abstraction log: {str(e)}\n")
            stats['abstraction_status'] = "Error reading log"
    else:
        stats['abstraction_status'] = "No log found"

    return stats

def print_report(stats):
    # Restore stdout right before printing the report
    global sys
    sys.stdout = _orig_stdout
    
    print("=== MEMORY DISTILLATION STATUS REPORT ===")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total LTM Entries: {stats['total_memories']}")
    print(f"Last LTM Update: {stats['last_update']}")
    print("\n--- Namespaces ---")
    if stats['namespaces']:
        for ns, count in stats['namespaces'].items():
            print(f"- {ns}: {count} entries")
    else:
        print("- (No namespaces active or DB offline)")
    
    print("\n--- Knowledge Layer (Ontology) ---")
    if isinstance(stats['ontology'], dict):
        print(f"- Concepts: {stats['ontology']['concepts']}")
        print(f"- Patterns: {stats['ontology']['patterns']}")
        print(f"- Rules: {stats['ontology']['rules']}")
    else:
        print(f"- Status: {stats['ontology']}")
    
    print("\n--- Abstraction Pipeline (Layer 2) ---")
    print(f"- Status: {stats['abstraction_status']}")
    print("==========================================")

if __name__ == "__main__":
    try:
        results = asyncio.run(get_stats())
        print_report(results)
    except Exception as e:
        sys.stdout = _orig_stdout
        print(f"Error generating report: {e}")
