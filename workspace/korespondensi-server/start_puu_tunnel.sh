#!/usr/bin/env bash
# ==============================================================================
# Cloudflare Named Tunnel: puu.supd2.net
# Menghubungkan Frontend Vite (port 3005) & API Hub (port 8082) ke domain resmi PUU
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLOUDFLARED="$DIR/cloudflared"
LOG_FILE="$DIR/logs/puu_tunnel.log"

mkdir -p "$DIR/logs"

# Token Named Tunnel Cloudflare Zero Trust (puu.supd2.net)
TUNNEL_TOKEN="eyJhIjoiOTM1MzVmMzJiM2FkOTZjZDM0ZGQzNzRmNWNmNDdjZWUiLCJ0IjoiMzc4M2Y3MmMtNmI0Zi00ZTI3LTlkYTMtNjY4Njk2YzAyOGMyIiwicyI6IllUa3lNakk0TXpVdFlUVmhZaTAwTm1VekxUZ3hNak10TW1Zd01HWTFaVGxrWWpKaCJ9"

if [ ! -f "$CLOUDFLARED" ]; then
    echo "❌ Error: binary cloudflared tidak ditemukan di $DIR"
    exit 1
fi

chmod +x "$CLOUDFLARED"

echo "========================================================"
echo "🏛️ CLOUDFLARE FIXED TUNNEL — puu.supd2.net"
echo "========================================================"
echo "🎯 Domain Publik : https://puu.supd2.net"
echo "🎯 Target Lokal  : http://localhost:3005 (Frontend + API Proxy)"
echo "📜 Log File      : $LOG_FILE"
echo "========================================================"

exec "$CLOUDFLARED" tunnel run --token "$TUNNEL_TOKEN"
