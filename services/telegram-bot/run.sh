#!/bin/bash

# Telegram Bot Runner
#
# Usage:
#   ./run.sh          # Run with config/env/.env.* (hierarchical, since 2026-07-07)
#   ./run.sh --daemon # Run in background
#
# Environment loading: uses scripts/load_env.py to load config/env/.env.*
# Legacy fallback: /home/aseps/MCP/.env (akan dihapus 2026-10)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
REPO_ROOT="/home/aseps/MCP"
LOCAL_ENV=".env"

# Load environment via scripts/load_env.py
if [ -f "$REPO_ROOT/scripts/load_env.py" ]; then
    export PYTHONPATH="$REPO_ROOT:${PYTHONPATH:-}"
    eval "$(python3 "$REPO_ROOT/scripts/load_env.py" --quiet 2>/dev/null && echo)"
    # Fallback: jika load_env tidak support --quiet dengan eval, gunakan pendekatan manual
    if [ -z "$TELEGRAM_BOT_TOKEN" ] && [ -z "$TG_BOT_TOKEN" ]; then
        # Source file domain langsung
        for f in "$REPO_ROOT/config/env/"*.env*; do
            [ -f "$f" ] && set -a && . "$f" && set +a
        done
    fi
fi

# Legacy fallback: jika file root .env masih ada (untuk backward compat)
if [ -f "$REPO_ROOT/.env" ] && [ -z "$TELEGRAM_BOT_TOKEN" ] && [ -z "$TG_BOT_TOKEN" ]; then
    set -a
    . "$REPO_ROOT/.env"
    set +a
fi

# Check if local .env exists (override)
if [ -f "$LOCAL_ENV" ]; then
    set -a
    . "$LOCAL_ENV"
    set +a
fi

# Verify required env vars
if [ -z "$TELEGRAM_BOT_TOKEN" ] && [ -z "$TG_BOT_TOKEN" ]; then
    echo "❌ Error: TELEGRAM_BOT_TOKEN not found in any env source!"
    echo "Expected: config/env/.env.messaging or legacy /home/aseps/MCP/.env"
    exit 1
fi

# Check if python-telegram-bot is installed
if ! python3 -c "import telegram" 2>/dev/null; then
    echo "📦 Installing python-telegram-bot..."
    pip3 install python-telegram-bot aiohttp --break-system-packages 2>/dev/null || pip3 install python-telegram-bot aiohttp
fi

# Export PYTHONPATH
export PYTHONPATH="${SCRIPT_DIR}/../../..:${PYTHONPATH}"

echo "🤖 Starting Telegram Bot..."
echo "================================"

# Guard against duplicate start if managed by systemd
if systemctl is-active --quiet mcp-telegram-bot.service 2>/dev/null; then
    echo "⚠️  Telegram Bot is already running as a systemd service."
    echo "Manual start aborted to prevent conflict."
    exit 0
fi

if [ "$1" == "--daemon" ] || [ "$1" == "-d" ]; then
    # Run in background
    nohup python3 run.py > telegram_bot.log 2>&1 &
    PID=$!
    echo $PID > telegram_bot.pid
    echo "✅ Bot started in background (PID: $PID)"
    echo "📝 Log file: telegram_bot.log"
    echo ""
    echo "Commands:"
    echo "  tail -f telegram_bot.log    # View logs"
    echo "  kill $PID                   # Stop bot"
else
    # Run in foreground
    echo "Press Ctrl+C to stop"
    echo ""
    python3 run.py
fi
