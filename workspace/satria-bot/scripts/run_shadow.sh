#!/usr/bin/env bash
# Menjalankan Satria Cognitive Webhook (mode shadow) di 127.0.0.1:8105.
# Env dimuat dari config/env/ (tanpa hardcode secret).
set -euo pipefail

MCP_ROOT="/home/aseps/MCP"
SATRIA_ROOT="${MCP_ROOT}/workspace/satria-bot"

set -a
source "${MCP_ROOT}/config/env/.env.core"
source "${MCP_ROOT}/config/env/.env.messaging"
set +a

export SATRIA_MODE="${SATRIA_MODE:-shadow}"
export SATRIA_PORT="${SATRIA_PORT:-8105}"

# Tolak start jika port sudah dipakai (hindari instance ganda).
if ss -tln | grep -qE "127\.0\.0\.1:${SATRIA_PORT}\b|:${SATRIA_PORT}\s"; then
  echo "[run_shadow] Port ${SATRIA_PORT} sudah dipakai. Hentikan instance lama terlebih dahulu." >&2
  exit 1
fi

exec "${MCP_ROOT}/.venv/bin/python" "${SATRIA_ROOT}/src/main.py"
