#!/usr/bin/env bash
# Sinkronkan `context_servers` Zed dari `.mcp.json` (setara `make zed-mcp ZED_ONLY=core,memory`).
# Dipanggil oleh pre-commit hook (.pre-commit-config.yaml) saat `.mcp.json` atau generator berubah.
#
# - Default: Zed di Windows + proyek via WSL (target settings Windows, jembatan wsl.exe).
# - Lewati diam-diam bila settings Zed tidak ada (mis. CI / Linux tanpa WSL).
# - Idempoten: tidak menulis backup bila settings sudah sinkron.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-$ROOT/.venv/bin/python}"
[ -x "$PY" ] || PY=python3

SETTINGS="${ZED_SETTINGS:-}"
WSL_FLAG=""
if [ -z "$SETTINGS" ]; then
  for f in /mnt/c/Users/*/AppData/Roaming/Zed/settings.json; do
    if [ -f "$f" ]; then
      SETTINGS="$f"
      WSL_FLAG="--wsl"
      break
    fi
  done
fi
if [ -z "$SETTINGS" ] && [ -f "$HOME/.config/zed/settings.json" ]; then
  SETTINGS="$HOME/.config/zed/settings.json"
fi

if [ -z "$SETTINGS" ]; then
  echo "zed-mcp: settings Zed tidak ditemukan — skip sinkronisasi"
  exit 0
fi

ZED_ONLY="${ZED_ONLY:-core,memory}"
exec "$PY" scripts/ops/zed_mcp_snippet.py --apply $WSL_FLAG \
  --zed-settings "$SETTINGS" --only "$ZED_ONLY"
