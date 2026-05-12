#!/bin/bash
# =================================================================
# Aria Telegram Log Checker
# Melihat riwayat percakapan terbaru dari systemd journal
# =================================================================

LINES=${1:-50}

echo "🔍 Mencari $LINES log percakapan Telegram terbaru..."
echo "-----------------------------------------------------------------"

# Filter untuk Request, Respon Gemini CLI, dan pengiriman pesan
journalctl -u mcp-telegram-bot.service -n "$LINES" --no-pager | \
grep -E "Request|Menjalankan Gemini CLI|editMessageText|sendMessage|ERROR" | \
sed -E 's/.*mcp-telegram-bot\[[0-9]+\]: //' | \
sed -E 's/.*integrations\.telegram\.services\.gemini_cli_service - INFO - //' | \
sed -E 's/.*integrations\.telegram\.middleware\.logging - INFO - //'

echo "-----------------------------------------------------------------"
echo "Selesai."
