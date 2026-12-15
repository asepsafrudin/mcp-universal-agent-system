# Telegram Bot Client (`apps/bot/`)

Klien Telegram Bot ringan (`apps/bot/main.py`) yang meneruskan pesan pengguna secara
asinkron ke `services/ai-orchestrator` (`POST http://127.0.0.1:8001/api/v1/chat`,
`platform="telegram"`, autentikasi `X-Webhook-Secret`).

Dipisahkan ke `apps/bot/` pada PRD v3.1 Fase 4.2b (`TASK-358`, `FINDING-11` Opsi B).
Artefak bot monolitik lama yang bergantung pada `core/mcp-unified` / `integrations.telegram`
diarsipkan ke `archive/telegram-bot-legacy/`.

## Menjalankan & Menguji

```bash
# Jalankan unit test (offline, mock HTTP & Telegram Update):
/home/aseps/MCP/.venv/bin/python -m pytest apps/bot/tests -q

# Jalankan bot (butuh TELEGRAM_BOT_TOKEN & WEBHOOK_SECRET di config/env/):
/home/aseps/MCP/.venv/bin/python apps/bot/main.py
```

## Rollback

Kembalikan commit Fase 4.2b apabila ingin memulihkan struktur `services/telegram-bot/`.
