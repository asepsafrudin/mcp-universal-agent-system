#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
ENV_FILE="$REPO_ROOT/config/env/.env.satria-mcp"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "File environment tidak ditemukan: $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

export PYTHONPATH="$REPO_ROOT/services/satria-mcp/src"
exec "$REPO_ROOT/.venv/bin/python" -m uvicorn server:app \
  --host "${SATRIA_MCP_HOST:-127.0.0.1}" \
  --port "${SATRIA_MCP_PORT:-8107}"

