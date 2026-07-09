"""
Message Handlers

Handler untuk text messages dengan Agentic AI processing.
LLM dapat memanggil tools secara otonom (Function Calling).
"""

import logging
import re
from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, filters

from .base import BaseHandler
from ..utils.formatters import MessageFormatter

logger = logging.getLogger(__name__)

# Keyword yang butuh tool/data eksternal → aktifkan agentic mode
AGENTIC_KEYWORDS = [
    # Data queries
    'berapa', 'jumlah', 'total', 'hitung', 'statistik', 'data',
    'tampilkan', 'list', 'daftar', 'cari', 'temukan',
    # Surat & korespondensi
    'surat', 'korespondensi', 'disposisi', 'laporan', 'rekap',
    'masuk', 'keluar', 'dashboard', 'nomor surat', 'perihal', 'pengirim',
    'penerima', 'tujuan', 'agenda', 'klasifikasi', 'posisi',
    # Tasks & Database
    'task', 'tugas', 'pending', 'selesai', 'progress', 'database',
    'dokumen', 'arsip', 'file',
    # Waktu (sudah dari system prompt, tapi jaga-jaga)
    'hari ini', 'bulan ini', 'tahun ini', 'terbaru', 'terakhir',
]

SMALLTALK_KEYWORDS = {
    'halo', 'hai', 'hi', 'pagi', 'siang', 'sore', 'malam',
    'terima kasih', 'makasih', 'ok', 'oke', 'sip', 'mantap'
}


def _should_use_agentic(message: str) -> bool:
***REMOVED***
    Deteksi apakah pesan butuh Agentic mode (function calling).
    Jika tidak ada keyword data/query, gunakan mode chat biasa (lebih cepat).
***REMOVED***
    msg_lower = (message or '').lower().strip()
    if not msg_lower:
        return False

    # 1) Smalltalk pendek tidak perlu tool call (lebih cepat)
    if msg_lower in SMALLTALK_KEYWORDS:
        return False

    # 2) Kata kunci eksplisit -> agentic
    if any(kw in msg_lower for kw in AGENTIC_KEYWORDS):
        return True

    # 3) Pola nomor surat/kode klasifikasi umum (contoh: 500.4/123, B-123/PUU/III/2026)
    if re.search(r'\b\d{1,4}(?:\.\d+)?/\w+', msg_lower):
        return True

    # 4) Jika user bertanya (kalimat berakhiran ?) atau kalimat cukup informatif,
    # aktifkan agentic agar LLM leluasa memanggil tool korespondensi bila perlu.
    if '?' in msg_lower or len(msg_lower.split()) >= 4:
        return True

    # Default: non-agentic
    return False


class MessageHandlers(BaseHandler):
***REMOVED***Handlers untuk text messages dengan Agentic AI."""

    def register(self):
    ***REMOVED***Register message handlers."""
        # Text messages (non-command)
        self.bot.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_message)
        )
        logger.info("Registered message handlers (with Agentic support)")

    async def handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    ***REMOVED***Handle incoming text messages and forward them to Unified Backend."""
        import httpx
        user = update.effective_user
        message_text = update.message.text

        # Check authorization
        if not self.is_user_allowed(user.id):
            return

        # Update session
        if user.id not in self.bot.user_sessions:
            self.bot.user_sessions[user.id] = {
                "started_at": __import__('datetime').datetime.now().isoformat(),
                "message_count": 0,
            }
        self.bot.user_sessions[user.id]["message_count"] += 1

        thinking_msg = await update.message.reply_text("🤔 *Sedang mengirim ke AI Orchestrator...*", parse_mode="Markdown")

***REMOVED***
            # Kirim request ke FastAPI
            async with httpx.AsyncClient() as client:
                payload = {
                    "platform": "telegram",
                    "user_id": str(user.id),
                    "message": message_text,
                    # Beritahu backend ID pesan mana yang harus diedit
                    "webhook_url": f"{thinking_msg.message_id}" 
                }
                res = await client.post("http://localhost:8001/api/v1/chat", json=payload, timeout=5.0)
                
                if res.status_code == 200:
                    await thinking_msg.edit_text("⏳ *Pesan dalam antrean AI. Mohon tunggu...*", parse_mode="Markdown")
                else:
                    await thinking_msg.edit_text(f"❌ *Gagal masuk antrean:* HTTP {res.status_code}", parse_mode="Markdown")
        except Exception as e:
            self.logger.error(f"Gagal memanggil FastAPI: {e}")
            await thinking_msg.edit_text("❌ *Sistem AI terpadu (FastAPI) sedang tidak aktif atau sibuk.*", parse_mode="Markdown")
