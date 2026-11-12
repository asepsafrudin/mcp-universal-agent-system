#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
ENV_FILE="$REPO_ROOT/config/env/.env.satria-tunnel"
CLOUDFLARED_BIN="/home/aseps/.local/bin/cloudflared"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "File environment tunnel tidak ditemukan: $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

export TUNNEL_TOKEN="$CF_TUNNEL_SATRIA_TOKEN"
export NO_AUTOUPDATE=true
exec "$CLOUDFLARED_BIN" tunnel run
