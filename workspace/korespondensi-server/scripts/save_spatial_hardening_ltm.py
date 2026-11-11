
import asyncio
import json
import os
import sys

PROJECT_ROOT = "/home/aseps/MCP/core/mcp-unified"
sys.path.insert(0, PROJECT_ROOT)

from memory.longterm import memory_save, pool

async def main():
    try:
        # Force DB settings for this session
        os.environ["PGHOST"] = "localhost"
        os.environ["PGPORT"] = "5433"
        os.environ["PGDATABASE"] = "mcp_knowledge"
        os.environ["PGUSER"] = "mcp_user"
        os.environ["PGPASSWORD"] = "mcp_password_2024"
        
        await pool.open()
        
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
            "timestamp": "2026-05-07T17:35:00+07:00"
        }
        
        result = await memory_save(
            key="experience_spatial_ocr_hardening_20260507",
            content=json.dumps(experience, indent=2),
            namespace="korespondensi_server",
            metadata={
                "type": "experience_report",
                "tags": ["ocr", "spatial", "cleaning", "database", "frontend"],
                "author": "Antigravity AI"
            }
        )
        print(f"Memory saved: {result}")
        
    finally:
        await pool.close()

if __name__ == "__main__":
    asyncio.run(main())
