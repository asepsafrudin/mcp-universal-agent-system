#!/usr/bin/env bash
# Script untuk menjalankan Cloudflare Quick Tunnel menuju frontend port 3005 (atau custom port)

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLOUDFLARED="$DIR/cloudflared"
PORT="${1:-3005}"
LOG_FILE="$DIR/cloudflare_tunnel.log"

if [ ! -f "$CLOUDFLARED" ]; then
    echo "❌ Error: cloudflared binary tidak ditemukan di $DIR"
    exit 1
fi

chmod +x "$CLOUDFLARED"

echo "========================================================"
echo "🌐 Cloudflare Tunnel - PUU Korespondensi Web Hub"
echo "========================================================"
echo "🎯 Menghubungkan http://localhost:$PORT ke internet..."

"$CLOUDFLARED" tunnel --url "http://localhost:$PORT" 2>&1 | tee "$LOG_FILE"
