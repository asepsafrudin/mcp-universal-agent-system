import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import httpx
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

FASTAPI_URL = "http://localhost:8001/api/v1/chat"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("👋 Halo! Saya adalah agen AI. Kirimkan pesan apa saja dan saya akan memprosesnya.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    message_text = update.message.text

    thinking_msg = await update.message.reply_text("🤔 *Sedang berpikir...*", parse_mode="Markdown")

    try:
        async with httpx.AsyncClient() as client:
            payload = {
                "platform": "telegram",
                "user_id": str(user.id),
                "message": message_text,
                "webhook_url": str(thinking_msg.message_id)
            }
            res = await client.post(
                FASTAPI_URL, 
                json=payload, 
                headers={"X-Webhook-Secret": os.getenv("WEBHOOK_SECRET")}, 
                timeout=5.0
            )
            
            if res.status_code == 200:
                await thinking_msg.edit_text("⏳ *Pesan dalam antrean AI. Mohon tunggu...*", parse_mode="Markdown")
            else:
                await thinking_msg.edit_text(f"❌ *Gagal masuk antrean:* HTTP {res.status_code}", parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Gagal memanggil FastAPI: {e}")
        await thinking_msg.edit_text("❌ *Sistem AI terpadu (FastAPI) sedang tidak aktif atau sibuk.*", parse_mode="Markdown")

def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN tidak ditemukan di .env!")
        return

    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Mulai polling Telegram Bot (Dumb Client Mode)...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
