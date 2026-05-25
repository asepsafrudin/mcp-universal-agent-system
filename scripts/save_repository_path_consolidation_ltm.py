import asyncio
import json
import sys
from datetime import datetime

# Set up project root in python path
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")

from memory.longterm import memory_save, pool

async def main():
    try:
        await pool.open()
        
        ltm_record = {
            "task": "Repository Path Consolidation to core/mcp-unified",
            "project": "mcp-unified",
            "accomplishments": [
                "Updated all editor and workspace-level MCP configurations: VSCode (.vscode/mcp.json), Gemini (.gemini/settings.json), Cursor (.cursor/mcp.json), and workflows (.agents/workflows/config-precedence.md).",
                "Updated path definitions and imports in several background/utility scripts: korespondensi-server/src/services/ingestion_service.py, korespondensi-server/src/mcp_server.py, korespondensi-server/scripts/report_puu_mailmerge_health.py, korespondensi-server/scripts/save_spatial_hardening_ltm.py, korespondensi-server/scripts/report_puu_posisi_mapping.py, korespondensi-server/scripts/mailmerge_puu_surat.py, scripts/update_tgl_diterima_puu.py, suite/xlsx-gdrive-workflow/extract_all_arsip.py, suite/xlsx-gdrive-workflow/src/server.py, suite/xlsx-gdrive-workflow/ollama_ocr.py.",
                "Updated systemd service configurations and template files: mcp-unified.service, mcp-scheduler.service, legal-agent-notify.service, legal-agent-scheduler.service, mcp-telegram-bot.service, and scripts/install_services.sh.",
                "Verified and confirmed mcp-unified.service and mcp-telegram-bot.service are running stably after configuration reloads."
            ],
            "verification": "All services checked via journalctl showing normal startup, auto-discovery completed, and active telegram polling.",
            "status": "Completed & Verified",
            "timestamp": datetime.now().isoformat()
        }
        
        result = await memory_save(
            key="repository_path_consolidation_20260521",
            content=json.dumps(ltm_record, indent=2),
            namespace="mcp_unified_system",
            metadata={
                "type": "configuration_consolidation",
                "tags": ["systemd", "configs", "paths", "consolidation", "verification"],
                "author": "Antigravity AI (Lead Agent)"
            }
        )
        print(f"✅ LTM Memory successfully saved: {result}")
        
    except Exception as e:
        print(f"❌ Error saving LTM Memory: {e}")
    finally:
        await pool.close()

if __name__ == "__main__":
    asyncio.run(main())
