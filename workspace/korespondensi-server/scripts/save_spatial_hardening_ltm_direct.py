
import asyncio
import json
import os
import sys
import psycopg

async def main():
    try:
        # DB Settings
        conn_str = "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge"
        
        experience = {
            "task": "Spatial OCR Hardening & AI Summary Refinement",
            "accomplishments": [
                "Hardened spatial anchoring in document_parser_v3_hybrid.py to prioritize Page 1 metadata.",
                "Fixed ETL migration (finalize_to_unified_db.py) to handle malformed date strings and prevent crashes.",
                "Moved leaked AI summaries from signer_name to context_summary in the database.",
                "Implemented aggressive cleaning of AI summaries to remove OCR boilerplate noise.",
                "Updated frontend templates (puu-vault.html, arsip-korespondensi.html) with improved summary UI and pre-line formatting."
            ],
            "status": "Success",
            "timestamp": "2026-05-07T17:40:00+07:00"
        }
        
        key = "experience_spatial_ocr_hardening_20260507"
        namespace = "korespondensi_server"
        content = json.dumps(experience, indent=2)
        metadata = {
            "type": "experience_report",
            "tags": ["ocr", "spatial", "cleaning", "database", "frontend"],
            "author": "Antigravity AI"
        }
        
        async with await psycopg.AsyncConnection.connect(conn_str) as conn:
            async with conn.cursor() as cur:
                await cur.execute("""
                INSERT INTO memories (namespace, key, content, metadata)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (namespace, key) DO UPDATE SET
                    content = EXCLUDED.content,
                    metadata = EXCLUDED.metadata,
                    created_at = CURRENT_TIMESTAMP
                """, (namespace, key, content, json.dumps(metadata)))
                print(f"Memory saved successfully to namespace '{namespace}' with key '{key}'.")
        
    except Exception as e:
        print(f"Error saving memory: {e}")

if __name__ == "__main__":
    asyncio.run(main())
