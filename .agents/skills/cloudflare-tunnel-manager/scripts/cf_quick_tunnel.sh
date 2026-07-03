#!/bin/bash
# ============================================
# Cloudflare Quick Tunnel Automator v2.0
# ============================================
# Membuat Quick Tunnel (*.trycloudflare.com) ke localhost.
# Otomatis menangani:
#   - Pencarian binary cloudflared secara dinamis
#   - Validasi port target aktif
#   - Injeksi allowedHosts pada Vite config
#   - Cleanup tunnel lama
#
# Usage:
#   ./cf_quick_tunnel.sh [PORT]        # Default: 3000
#   ./cf_quick_tunnel.sh 5173          # Tunnel ke port 5173
#
# Requires: cloudflared (https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/)
# ============================================

set -euo pipefail

PORT=${1:-3000}
LOG_DIR="/home/aseps/MCP/logs"
LOG_FILE="${LOG_DIR}/quick_tunnel_${PORT}.log"
MAX_WAIT_SECONDS=15

echo "====================================="
echo "☁️  Cloudflare Quick Tunnel v2.0"
echo "====================================="
echo "[*] Target Port: $PORT"
echo ""

# ── 0. Pastikan log directory ada ──────────────────────────────────
mkdir -p "$LOG_DIR"

# ── 1. Cari binary cloudflared secara dinamis ─────────────────────
find_cloudflared() {
    # Prioritas: PATH global > lokasi project yang diketahui
    if command -v cloudflared &>/dev/null; then
        echo "$(command -v cloudflared)"
        return 0
    fi

    # Fallback: cek lokasi-lokasi yang diketahui
    local KNOWN_PATHS=(
        "/usr/local/bin/cloudflared"
        "/usr/bin/cloudflared"
        "$HOME/.cloudflared/bin/cloudflared"
        "/home/aseps/MCP/DASHTU-SUPD-II/cloudflared"
    )

    for path in "${KNOWN_PATHS[@]}"; do
        if [ -x "$path" ]; then
            echo "$path"
            return 0
        fi
    done

    return 1
}

CLOUDFLARED_BIN=$(find_cloudflared) || {
    echo "❌ FATAL: cloudflared binary tidak ditemukan!"
    echo ""
    echo "   Instalasi:"
    echo "     # Debian/Ubuntu:"
    echo "     curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null"
    echo "     echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' | sudo tee /etc/apt/sources.list.d/cloudflared.list"
    echo "     sudo apt-get update && sudo apt-get install cloudflared"
    echo ""
    echo "     # Atau download langsung:"
    echo "     wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared"
    echo "     chmod +x cloudflared && sudo mv cloudflared /usr/local/bin/"
    exit 1
}
echo "[✓] cloudflared ditemukan: $CLOUDFLARED_BIN"

# ── 2. Validasi port target aktif ─────────────────────────────────
echo "[*] Memeriksa apakah port $PORT aktif..."
if ss -lptn "sport = :${PORT}" 2>/dev/null | grep -q ":${PORT}"; then
    PROCESS_INFO=$(ss -lptn "sport = :${PORT}" | grep ":${PORT}" | head -1 | sed 's/.*users:(("//' | sed 's/".*//')
    echo "[✓] Port $PORT aktif (proses: ${PROCESS_INFO:-unknown})"
else
    echo "⚠️  WARNING: Tidak ada aplikasi yang berjalan di port $PORT!"
    echo "   Pastikan aplikasi Anda sudah berjalan sebelum membuat tunnel."
    echo "   Contoh: npm run dev, python -m http.server $PORT, dll."
    echo ""
    echo "   Melanjutkan pembuatan tunnel (akan menunggu aplikasi)..."
fi

# ── 3. Patch vite.config jika ada ─────────────────────────────────
patch_vite_config() {
    local CONFIG_FILE="$1"
    if [ ! -f "$CONFIG_FILE" ]; then
        return
    fi

    if grep -q "allowedHosts" "$CONFIG_FILE"; then
        echo "[*] $CONFIG_FILE sudah memiliki allowedHosts."
    else
        echo "[*] Menginjeksi allowedHosts: true ke $CONFIG_FILE..."
        # Cari pattern 'server: {' atau 'server:{' dan inject allowedHosts
        if grep -q "server:" "$CONFIG_FILE"; then
            sed -i 's/server:\s*{/server: {\n    allowedHosts: true,/g' "$CONFIG_FILE"
            echo "[✓] Injeksi allowedHosts berhasil."
        else
            echo "[*] Tidak ditemukan block 'server:' di $CONFIG_FILE. Skip injeksi."
        fi
    fi
}

# Cek vite.config.ts dan vite.config.js
if [ -f "vite.config.ts" ]; then
    patch_vite_config "vite.config.ts"
elif [ -f "vite.config.js" ]; then
    patch_vite_config "vite.config.js"
elif [ -f "vite.config.mts" ]; then
    patch_vite_config "vite.config.mts"
else
    echo "[*] Tidak ada vite.config ditemukan di direktori ini. Skip patch Vite."
fi

# ── 4. Hentikan tunnel Quick yang sudah ada ───────────────────────
echo "[*] Menghentikan Quick Tunnels lama..."
pkill -f "cloudflared tunnel --url" 2>/dev/null && echo "[✓] Tunnel lama dihentikan." || echo "[*] Tidak ada tunnel lama."
sleep 1

# ── 5. Rotasi log file lama ───────────────────────────────────────
if [ -f "$LOG_FILE" ]; then
    mv "$LOG_FILE" "${LOG_FILE}.$(date +%Y%m%d-%H%M%S).bak"
fi

# ── 6. Mulai tunnel baru ──────────────────────────────────────────
echo "[*] Memulai Cloudflare Quick Tunnel ke port $PORT..."
nohup "$CLOUDFLARED_BIN" tunnel --url "http://localhost:$PORT" --protocol quic > "$LOG_FILE" 2>&1 &
TUNNEL_PID=$!

echo "[*] Tunnel PID: $TUNNEL_PID"
echo "[*] Menunggu Cloudflare menugaskan URL (max ${MAX_WAIT_SECONDS}s)..."

# ── 7. Ekstrak URL publik ─────────────────────────────────────────
URL=""
for i in $(seq 1 "$MAX_WAIT_SECONDS"); do
    URL=$(grep -ao "https://[a-zA-Z0-9\-]*\.trycloudflare\.com" "$LOG_FILE" 2>/dev/null | head -n 1)
    if [ -n "$URL" ]; then
        break
    fi
    sleep 1
done

echo ""
if [ -n "$URL" ]; then
    echo "====================================="
    echo "✅ SUKSES! Tunnel aktif."
    echo "🌍 Public URL: $URL"
    echo "📋 Log file:   $LOG_FILE"
    echo "🔧 PID:        $TUNNEL_PID"
    echo "====================================="
    echo ""
    echo "Untuk menghentikan: kill $TUNNEL_PID"
else
    echo "====================================="
    echo "❌ GAGAL! Tidak bisa mendapatkan URL."
    echo "📋 Periksa log: $LOG_FILE"
    echo "====================================="
    echo ""
    echo "── Log Output ──"
    cat "$LOG_FILE" 2>/dev/null || echo "(log kosong)"
fi
