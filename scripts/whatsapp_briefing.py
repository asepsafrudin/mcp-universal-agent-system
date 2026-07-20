#!/usr/bin/env python3
# ==============================================================================
# [DEPRECATED] MCP WhatsApp Fun Morning Briefing Script
# ==============================================================================
# Lokasi: /home/aseps/MCP/scripts/whatsapp_briefing.py
# PERINGATAN: SCRIPT INI SUDAH DEPRECATED (TASK-108).
# Semua tugas rutin briefing kini ditangani oleh orchestrator (Baileys) via
# services/whatsapp-bot-ai/index.js (cron-node) dan briefing.js.
# ==============================================================================

import os
import sys
import asyncio
import logging
from pathlib import Path
from dotenv import load_dotenv

# Penyelarasan Path Proyek
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

# Load runtime secrets & env
try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
except ImportError:
    load_dotenv(PROJECT_ROOT / ".env")
    load_dotenv(PROJECT_ROOT / "core/mcp-unified/.env")

from integrations.whatsapp.client import get_whatsapp_client

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stderr)
    ]
)
logger = logging.getLogger("whatsapp-briefing")

# Configuration
API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
RECIPIENT_JID = os.getenv("WHATSAPP_BRIEFING_RECIPIENT", "6281343733332-1606811696@g.us")
SESSION_NAME = os.getenv("WHATSAPP_SESSION", "default")

async def generate_briefing_content() -> str:
***REMOVED***Menghasilkan briefing humor & brainstorming harian menggunakan Gemini."""
    logger.info("Menghubungi Gemini untuk menghasilkan briefing...")
    
    if not API_KEY:
        raise ValueError("Error: GEMINI_API_KEY atau GOOGLE_API_KEY tidak ditemukan di environment.")

    # Import SDK google-genai
    from google import genai
    client = genai.Client(api_key=API_KEY)
    
    prompt = (
        "Buatkan pesan briefing pagi hari kerja yang seru, hangat, dan memotivasi untuk tim software engineering & data di unit 'Bagian PUU'. "
        "Pesan ini ditujukan untuk dikirim via WhatsApp Group, jadi buat formatnya rapi dengan emoji, poin-poin (bullet), dan cetak tebal (bold/bintang) khas WhatsApp.\n\n"
        "Struktur pesan WAJIB mengandung elemen berikut:\n"
        "1. Sapaan pagi yang ceria dan menyemangati (misal: 'Selamat pagi tim Bagian PUU! 🌹').\n"
        "2. Satu jokes garing/ringan penyemangat pagi (bertema pemrograman, bug, AI, database, atau dinamika kehidupan kantor). Buat sesantai dan se-lucu mungkin agar tim tersenyum.\n"
        "3. Satu ide brainstorming ringan atau 'fun tech thought of the day' (misalnya konsep AI absurd, ide fitur konyol tapi berguna, atau pertanyaan diskusi seru/unik untuk memicu kreativitas pagi).\n"
        "4. Kalimat motivasi singkat yang asyik agar tim berenergi memulai hari.\n\n"
        "Gunakan gaya bahasa santai/casual (menggunakan panggilan 'teman-teman' atau 'tim'), jangan terlalu formal, tetapi tetap sopan. Hindari placeholder seperti [Nama] atau [Tanggal]. "
        "Panjang total pesan antara 120-250 kata agar nyaman dibaca di layar HP."
    )
    
    response = await client.aio.models.generate_content(
        model=MODEL_ID,
        contents=prompt
    )
    
    if not response.text:
        raise ValueError("Gemini mengembalikan respons kosong.")
        
    return response.text.strip()

async def main():
    logger.info("Memulai proses briefing WhatsApp pagi...")
    
    # 1. Cek Sesi WAHA
    wa_client = get_whatsapp_client()
    try:
        session_info = await wa_client.get_session(SESSION_NAME)
        status = session_info.get("status", "UNKNOWN")
        logger.info(f"Status sesi WAHA '{SESSION_NAME}': {status}")
        
        if status != "WORKING":
            logger.error(f"Sesi WAHA tidak dalam status 'WORKING'. Status saat ini: {status}")
            sys.exit(1)
    except Exception as e:
        logger.error(f"Gagal memeriksa status sesi WAHA: {e}")
        sys.exit(1)

    # 2. Generasi Konten
    try:
        briefing_text = await generate_briefing_content()
        logger.info("Konten briefing berhasil dihasilkan.")
        print("--- KONTEN BRIEFING ---", file=sys.stderr)
        print(briefing_text, file=sys.stderr)
        print("-----------------------", file=sys.stderr)
    except Exception as e:
        logger.error(f"Gagal menghasilkan konten via Gemini: {e}")
        sys.exit(1)

    # 3. Kirim ke WhatsApp JID
    try:
        logger.info(f"Mengirim briefing ke JID: {RECIPIENT_JID}")
        res = await wa_client.send_message(
            chat_id=RECIPIENT_JID,
            text=briefing_text,
            session_name=SESSION_NAME
        )
        msg_id = res.get("id", {}).get("id", "N/A")
        logger.info(f"Pesan berhasil dikirim! ID Pesan: {msg_id}")
    except Exception as e:
        logger.error(f"Gagal mengirim pesan via WAHA: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
