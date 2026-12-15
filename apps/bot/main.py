"""Klien Telegram Bot ringan menuju `services/ai-orchestrator` (`/api/v1/chat`).

Dipisahkan ke `apps/bot/` pada PRD v3.1 Fase 4.2b (`TASK-358`, `FINDING-11` Opsi B).
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
import sys

import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path(__file__).resolve().parents[2],
)
if str(MCP_ROOT) not in sys.path:
    sys.path.insert(0, str(MCP_ROOT))

from scripts.load_env import load_env  # noqa: E402

load_env()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

FASTAPI_URL = os.getenv("AI_ORCHESTRATOR_URL", "http://127.0.0.1:8001/api/v1/chat")


def _webhook_headers() -> dict[str, str]:
    secret = os.getenv("WEBHOOK_SECRET") or os.getenv("MCP_WEBHOOK_SECRET") or ""
    return {"X-Webhook-Secret": secret} if secret else {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is not None:
        await update.message.reply_text(
            "👋 Halo! Saya adalah agen AI. Kirimkan pesan apa saja dan saya akan memprosesnya."
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if update.message is None or user is None:
        return
    message_text = update.message.text or ""

    thinking_msg = await update.message.reply_text(
        "🤔 *Sedang berpikir...*",
        parse_mode="Markdown",
    )

    try:
        async with httpx.AsyncClient() as client:
            payload = {
                "platform": "telegram",
                "user_id": str(user.id),
                "message": message_text,
                "webhook_url": str(thinking_msg.message_id),
            }
            res = await client.post(
                FASTAPI_URL,
                json=payload,
                headers=_webhook_headers(),
                timeout=5.0,
            )

            if res.status_code in (200, 202):
                await thinking_msg.edit_text(
                    "⏳ *Pesan dalam antrean AI. Mohon tunggu...*",
                    parse_mode="Markdown",
                )
            else:
                await thinking_msg.edit_text(
                    f"❌ *Gagal masuk antrean:* HTTP {res.status_code}",
                    parse_mode="Markdown",
                )
    except Exception as exc:  # noqa: BLE001
        logger.error("Gagal memanggil FastAPI: %s", type(exc).__name__)
        await thinking_msg.edit_text(
            "❌ *Sistem AI terpadu (FastAPI) sedang tidak aktif atau sibuk.*",
            parse_mode="Markdown",
        )


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN tidak ditemukan di env!")
        return

    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Mulai polling Telegram Bot (Dumb Client Mode)...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
