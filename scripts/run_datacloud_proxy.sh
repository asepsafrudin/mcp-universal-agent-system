#!/usr/bin/env bash
# run_datacloud_proxy.sh — Resilient launcher for Antigravity IDE Datacloud MCP proxies
# Menunggu unix socket siap (hingga 60 detik) untuk mencegah ENOENT saat IDE cold startup.
set -euo pipefail

SERVICE="${1:-dataAgentKit-antigravityide}"
SOCKET="/tmp/datacloud-mcp-${SERVICE}.sock"
PROXY_BUNDLE="/home/aseps/.antigravity-ide-server/extensions/googlecloudtools.datacloud-1.0.0-universal/mcp_servers/cli/mcp_proxy_bundle.js"

# Tunggu socket muncul jika belum ada
TIMEOUT=60
ELAPSED=0
while [[ ! -S "${SOCKET}" && ${ELAPSED} -lt ${TIMEOUT} ]]; do
  sleep 1
  ELAPSED=$((ELAPSED + 1))
done

if [[ ! -f "${PROXY_BUNDLE}" ]]; then
  echo "[run_datacloud_proxy] ERROR: mcp_proxy_bundle.js tidak ditemukan di ${PROXY_BUNDLE}" >&2
  exit 1
fi

exec node "${PROXY_BUNDLE}" "${SERVICE}"
