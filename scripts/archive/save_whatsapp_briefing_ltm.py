import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Setup paths
PROJECT_ROOT = "/home/aseps/MCP/core/mcp-unified"
sys.path.insert(0, PROJECT_ROOT)

from memory.longterm import memory_save, pool

async def main():
    try:
        await pool.open()
        
        experience = {
            "task": "WhatsApp Morning Fun Briefing Automation Implementation",
            "accomplishments": [
                "Initialized and verified WAHA WhatsApp API gateway session ('default') to be WORKING status, linked to user's phone +6285717223889.",
                "Discovered JID for WhatsApp group '🌹Bagian PUU 🌹' (JID: '6281343733332-1606811696@g.us') via WAHA list_chats API.",
                "Added variables WHATSAPP_BRIEFING_RECIPIENT and USER_PHONE_NUMBER to /home/aseps/MCP/.env.",
                "Created scripts/whatsapp_briefing.py to query Gemini API (via google-genai SDK) for lightweight morning greetings, IT jokes, and brainstorming questions, and deliver them to WAHA.",
                "Manually executed and verified scripts/whatsapp_briefing.py, successfully delivering the first AI briefing message to the '🌹Bagian PUU 🌹' WhatsApp group.",
                "Created systemd service (whatsapp-briefing.service) and systemd timer (whatsapp-briefing.timer) files under infrastructure/systemd/.",
                "Sudo-installed and enabled the whatsapp-briefing.timer in systemd to run every Monday-Friday at 08:00 AM local time."
            ],
            "status": "WhatsApp daily fun briefing automated via systemd timer and fully validated",
            "timestamp": datetime.now().isoformat()
        }
        
        result = await memory_save(
            key="experience_whatsapp_fun_briefing_20260525",
            content=json.dumps(experience, indent=2),
            namespace="mcp-unified",
            metadata={
                "type": "operational_report",
                "tags": ["waha", "whatsapp", "gemini", "briefing", "systemd", "automation"],
                "author": "Antigravity AI (Lead Agent)"
            }
        )
        print(f"✅ WhatsApp briefing implementation progress successfully saved to LTM: {result}")
        
    except Exception as e:
        print(f"❌ Error saving progress: {e}")
    finally:
        await pool.close()

if __name__ == "__main__":
    asyncio.run(main())
