#!/bin/bash
# ========================================================
# Script: check_baileys_islatest.sh
# Tujuan: Memantau indikator "isLatest: false" pada
#         log whatsapp-bot-ai (Baileys) sebagai peringatan
#         awal pergeseran protokol WhatsApp.
# ========================================================

# Load environment variables for Telegram
ENV_FILE="/home/aseps/MCP/config/env/.env.messaging"
if [ -f "$ENV_FILE" ]; then
    source "$ENV_FILE"
else
    echo "Error: $ENV_FILE not found"
    exit 1
fi

TOKEN="${TG_BOT_TOKEN:-$TELEGRAM_BOT_TOKEN}"
CHAT_ID="${TG_CHAT_ID:-$TELEGRAM_CHAT_ID}"

send_alert() {
    local message="$1"
    if [ -n "$TOKEN" ] && [ -n "$CHAT_ID" ]; then
        # REVIEW-FIX TASK-109: --max-time agar jaringan lambat tidak
        # menggantung cron job.
        curl -s --max-time 10 -X POST "https://api.telegram.org/bot${TOKEN}/sendMessage" \
            -d chat_id="${CHAT_ID}" \
            -d text="${message}" \
            -d parse_mode="Markdown" > /dev/null
    else
        echo "Telegram config missing. Alert: $message"
    fi
}

# 1. Cek isLatest: false dalam 24 jam terakhir
IS_LATEST_COUNT=$(journalctl -u whatsapp-bot-ai --since "24 hours ago" | grep -c "isLatest: false")

if [ "$IS_LATEST_COUNT" -gt 0 ]; then
    send_alert "🚨 *Baileys Alert:* Terdeteksi \`isLatest: false\` sebanyak ${IS_LATEST_COUNT} kali dalam 24 jam terakhir. Ini indikasi protokol WhatsApp mungkin mulai usang. Harap jadwalkan update versi Baileys."
fi

# 2. Cek reconnect berlebihan (loop 440/515) dalam 1 jam terakhir
# REVIEW-FIX TASK-109: pola lama ("connection closed|connecting to WA") mengincar
# log internal Baileys — tetapi bot memakai logger pino level 'silent', sehingga
# pola itu TIDAK PERNAH muncul di journal. Pasca PATCH STABILITAS P1, reconnect
# tercatat sebagai "Koneksi terputus." (1x per close event) dan "[Reconnect]".
RECONNECT_COUNT=$(journalctl -u whatsapp-bot-ai --since "1 hour ago" | grep -c "Koneksi terputus.")

if [ "$RECONNECT_COUNT" -gt 5 ]; then
    send_alert "⚠️ *Baileys Warning:* Terjadi reconnect sebanyak ${RECONNECT_COUNT} kali dalam 1 jam terakhir. Periksa apakah bot terkena ban, logged out, atau error jaringan."
fi

echo "Check complete."
