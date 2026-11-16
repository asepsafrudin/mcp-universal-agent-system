#!/usr/bin/env bash
# run_runpod_mcp.sh — Launcher untuk RunPod MCP Server.
#
# Memuat RUNPOD_API_KEY dari config/env/ lalu mengekspornya ke proses
# `@runpod/mcp-server`, agar TIDAK ada key literal ter-hardcode di
# mcp_config.json (pola sama dengan run_github_mcp.sh).
#
# Usage (dari ~/.gemini/config/mcp_config.json):
#     "command": "/bin/bash",
#     "args": ["/home/aseps/MCP/scripts/run_runpod_mcp.sh"]
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"

# Muat RUNPOD_API_KEY dari file env konsolidasi (prioritas .env.cloud).
for env_file in \
    "${REPO_ROOT}/config/env/.env.cloud" \
    "${REPO_ROOT}/config/env/.env.workspace" \
    "${REPO_ROOT}/config/env/.env.integrations" \
    "${REPO_ROOT}/.env"; do
    if [[ -f "${env_file}" && -z "${RUNPOD_API_KEY:-}" ]]; then
        while IFS= read -r line; do
            case "${line}" in
                RUNPOD_API_KEY=*)
                    val="${line#RUNPOD_API_KEY=}"
                    val="${val%\"}"; val="${val#\"}"
                    val="${val%\'}"; val="${val#\'}"
                    export RUNPOD_API_KEY="${val}"
                    ;;
            esac
        done < "${env_file}"
    fi
done

if [[ -z "${RUNPOD_API_KEY:-}" ]]; then
    echo "[run_runpod_mcp] ERROR: RUNPOD_API_KEY tidak ditemukan di config/env/ (mis. .env.cloud)" >&2
    exit 1
fi

# Jalankan RunPod MCP Server (key diteruskan via environment)
exec npx -y @runpod/mcp-server@latest
