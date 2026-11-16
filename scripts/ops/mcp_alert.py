#!/usr/bin/env python3
"""
MCP Alert Notification System
Mengirim notifikasi melalui WhatsApp (WAHA) atau Telegram saat service critical down.

Usage:
    python3 mcp_alert.py --service mcp-unified-sse --status down --message "Service tidak merespons"
    python3 mcp_alert.py --service postgresql-main --status recovered --message "Service telah pulih"
"""

import os
import sys
import asyncio
import subprocess
import argparse
from datetime import datetime
from pathlib import Path

# Add project root to path
project_root = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(project_root / "core" / "mcp-unified"))

try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
    from integrations.whatsapp.client import get_whatsapp_client
    HAS_WAHA = True
except ImportError:
    HAS_WAHA = False

# Alert recipients (configure via env)
ALERT_PHONE = os.getenv("MCP_ALERT_PHONE", "6281234567890")  # Default placeholder
ALERT_TELEGRAM_CHAT = os.getenv("MCP_ALERT_TELEGRAM_CHAT", "")


def format_alert_message(service, status, message, details=None):
    """Format alert message for notification."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    status_emoji = {
        "down": "🔴",
        "critical": "🔴",
        "warning": "🟡",
        "recovered": "🟢",
        "healthy": "✅",
        "healed": "✅"
    }
    
    emoji = status_emoji.get(status.lower(), "⚠️")
    
    msg = f"{emoji} *MCP ALERT*\n"
    msg += f"━━━━━━━━━━━━━━━━\n"
    msg += f"⏰ *Waktu:* {timestamp}\n"
    msg += f"🔧 *Service:* {service}\n"
    msg += f"📊 *Status:* {status.upper()}\n"
    msg += f"💬 *Detail:* {message}\n"
    
    if details:
        msg += f"\n📋 *Detail Teknis:*\n"
        for k, v in details.items():
            msg += f"   • {k}: {v}\n"
    
    msg += f"━━━━━━━━━━━━━━━━\n"
    msg += f"🤖 *MCP Unified Auto-Monitor*"
    
    return msg


async def send_whatsapp_alert(message):
    """Send alert via WhatsApp using WAHA/Baileys integration."""
    if not HAS_WAHA:
        print("⚠️ WAHA integration not available")
        return False
    
    try:
        client = get_whatsapp_client()
        clean_number = "".join(filter(str.isdigit, ALERT_PHONE))
        if not clean_number.startswith("62") and clean_number.startswith("0"):
            clean_number = "62" + clean_number[1:]
        chat_id = f"{clean_number}@c.us"
        
        await client.send_message(chat_id, message)
        print(f"✅ WhatsApp alert sent to {ALERT_PHONE}")
        return True
    except Exception as e:
        print(f"❌ Failed to send WhatsApp alert: {e}")
        return False


def send_telegram_alert(message):
    """Send alert via Telegram bot."""
    if not ALERT_TELEGRAM_CHAT:
        print("⚠️ Telegram chat ID not configured")
        return False
    
    try:
        # Try using telegram-bridge if available
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        if not bot_token:
            print("⚠️ TELEGRAM_BOT_TOKEN not set")
            return False
            
        import requests
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": ALERT_TELEGRAM_CHAT,
            "text": message,
            "parse_mode": "Markdown"
        }
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print(f"✅ Telegram alert sent to {ALERT_TELEGRAM_CHAT}")
            return True
        else:
            print(f"❌ Telegram API error: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Failed to send Telegram alert: {e}")
        return False


async def send_alert(service, status, message, details=None):
    """Send alert through available channels."""
    formatted_msg = format_alert_message(service, status, message, details)
    
    results = []
    
    # Try WhatsApp first (primary)
    if HAS_WAHA:
        results.append(await send_whatsapp_alert(formatted_msg))
    
    # Try Telegram (secondary/fallback)
    if ALERT_TELEGRAM_CHAT:
        results.append(send_telegram_alert(formatted_msg))
    
    # If neither available, just log
    if not HAS_WAHA and not ALERT_TELEGRAM_CHAT:
        print(f"📝 ALERT (log only): {service} - {status} - {message}")
        return True
    
    return any(results)


def main():
    parser = argparse.ArgumentParser(description="MCP Alert Notification System")
    parser.add_argument("--service", required=True, help="Service name")
    parser.add_argument("--status", required=True, choices=["down", "critical", "warning", "recovered", "healthy", "healed"], help="Status")
    parser.add_argument("--message", required=True, help="Alert message")
    parser.add_argument("--details", help="Additional details as JSON string")
    
    args = parser.parse_args()
    
    details = None
    if args.details:
        import json
        try:
            details = json.loads(args.details)
        except:
            pass
    
    # Run async send
    success = asyncio.run(send_alert(args.service, args.status, args.message, details))
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()