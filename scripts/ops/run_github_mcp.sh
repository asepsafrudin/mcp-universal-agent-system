#!/usr/bin/env bash
# run_github_mcp.sh — Launcher untuk GitHub MCP Server via Cline.
#
# Memuat GITHUB_PAT dari config/env/.env.workspace lalu mengekspornya sebagai
# GITHUB_PERSONAL_ACCESS_TOKEN untuk docker run. Menghindari hardcoded token
# di cline_mcp_settings.json.
#
# Usage (dari cline_mcp_settings.json):
#     "command": "/bin/bash",
#     "args": ["/home/aseps/MCP/scripts/run_github_mcp.sh"]
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
# Load GITHUB_PAT dari file env konsolidasi
for env_file in "${REPO_ROOT}/config/env/.env.integrations" "${REPO_ROOT}/config/env/.env.workspace" "${REPO_ROOT}/config/env/.env.cloud" "${REPO_ROOT}/.env"; do
    if [[ -f "${env_file}" && -z "${GITHUB_PAT:-}" ]]; then
        while IFS= read -r line; do
            case "${line}" in
                GITHUB_PAT=*|GITHUB_PERSONAL_ACCESS_TOKEN=*|GITHUB_TOKEN=*)
                    export "${line}"
                    if [[ "${line}" == GITHUB_PERSONAL_ACCESS_TOKEN=* && -z "${GITHUB_PAT:-}" ]]; then
                        export GITHUB_PAT="${line#*=}"
                    fi
                    if [[ "${line}" == GITHUB_PAT=* && -z "${GITHUB_PERSONAL_ACCESS_TOKEN:-}" ]]; then
                        export GITHUB_PERSONAL_ACCESS_TOKEN="${line#*=}"
                    fi
                    ;;
            esac
        done < "${env_file}"
    fi
done

# Fallback: jika GITHUB_PAT tidak ada, coba dari environment
if [[ -z "${GITHUB_PAT:-}" ]]; then
    echo "[run_github_mcp] ERROR: GITHUB_PAT tidak ditemukan di config/env/.env.integrations atau .env.workspace" >&2
    exit 1
fi

# Export sebagai GITHUB_PERSONAL_ACCESS_TOKEN untuk GitHub MCP Server
export GITHUB_PERSONAL_ACCESS_TOKEN="${GITHUB_PAT}"

# Jalankan GitHub MCP Server via Docker
# --memory/--memory-swap: batas wajib agar kontainer ini tidak menelan RAM
# tanpa kendali di dalam VM WSL (insiden kernel panic 2026-12-01).
# Lihat storage/reports/INVESTIGASI-vscode-crash-wsl-20261201.md.
exec docker run -i --rm \
    --memory 256m \
    --memory-swap 384m \
    -e GITHUB_PERSONAL_ACCESS_TOKEN \
    ghcr.io/github/github-mcp-server