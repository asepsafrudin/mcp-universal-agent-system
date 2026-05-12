#!/usr/bin/env python3
import asyncio
import json
import os
import sys
from datetime import datetime

# Add mcp-unified to path for memory modules
sys.path.insert(0, '/home/aseps/MCP/mcp-unified')
try:
    from memory.longterm import pool, ensure_pool_open
except ImportError:
    print("Error: Could not import memory modules from mcp-unified.")
    sys.exit(1)

async def get_stats():
    await ensure_pool_open()
    stats = {}
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            # 1. Count by namespace
            await cur.execute("SELECT namespace, COUNT(*) FROM memories GROUP BY namespace")
            rows = await cur.fetchall()
            stats['namespaces'] = {row[0]: row[1] for row in rows}
            
            # 2. Total count
            stats['total_memories'] = sum(stats['namespaces'].values())
            
            # 3. Latest entry
            await cur.execute("SELECT created_at FROM memories ORDER BY created_at DESC LIMIT 1")
            row = await cur.fetchone()
            stats['last_update'] = row[0].isoformat() if row else "N/A"

    # 4. Check Ontology
    ontology_path = '/home/aseps/MCP/docs/00-meta/ontology.json'
    if os.path.exists(ontology_path):
        with open(ontology_path, 'r') as f:
            onto = json.load(f)
            stats['ontology'] = {
                'concepts': len(onto.get('ontology', {}).get('concepts', {})),
                'patterns': len(onto.get('ontology', {}).get('patterns', {})),
                'rules': len(onto.get('ontology', {}).get('rules', {}))
            }
    else:
        stats['ontology'] = "Missing"

    # 5. Check Logs for Layer 2 status
    log_path = '/home/aseps/MCP/logs/knowledge_abstraction.log'
    if os.path.exists(log_path):
        with open(log_path, 'r') as f:
            lines = f.readlines()
            last_lines = "".join(lines[-5:])
            if "Synthesis Error" in last_lines or "Failed" in last_lines:
                stats['abstraction_status'] = "FAIL (See logs)"
            elif "Success" in last_lines or "Synthesized" in last_lines:
                stats['abstraction_status'] = "SUCCESS"
            else:
                stats['abstraction_status'] = "UNKNOWN"
    else:
        stats['abstraction_status'] = "No log found"

    return stats

def print_report(stats):
    print("=== MEMORY DISTILLATION STATUS REPORT ===")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total LTM Entries: {stats['total_memories']}")
    print(f"Last LTM Update: {stats['last_update']}")
    print("\n--- Namespaces ---")
    for ns, count in stats['namespaces'].items():
        print(f"- {ns}: {count} entries")
    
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
        print(f"Error generating report: {e}")
