#!/usr/bin/env bash
# run_datacloud_mcp_wrapper.sh — Wrapper to wait for datacloud sockets before starting the proxy.
set -euo pipefail

SOCKET_ID="$1" # e.g. "dataAgentKit-antigravityide"
PROXY_SCRIPT="/home/aseps/.antigravity-ide-server/extensions/googlecloudtools.datacloud-0.8.1-universal/mcp_servers/cli/mcp_proxy_bundle.js"
SOCKET_PATH="/tmp/datacloud-mcp-${SOCKET_ID}.sock"

# Poll until the socket file exists, up to 60 seconds (600 attempts * 0.1s)
attempts=0
while [[ ! -S "${SOCKET_PATH}" ]]; do
    if (( attempts >= 600 )); then
        echo "[run_datacloud_mcp_wrapper] ERROR: Socket ${SOCKET_PATH} not found after 60 seconds" >&2
        exit 1
    fi
    sleep 0.1
    attempts=$((attempts + 1))
done

# Socket exists, start the proxy
exec node "${PROXY_SCRIPT}" "${SOCKET_ID}"
