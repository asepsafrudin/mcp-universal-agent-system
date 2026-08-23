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
ENV_WORKSPACE="${REPO_ROOT}/config/env/.env.workspace"

# Load GITHUB_PAT dari .env.workspace (tanpa menimpa env yang sudah ada)
if [[ -f "${ENV_WORKSPACE}" ]]; then
    # shellcheck disable=SC1090
    set -a
    # Hanya ambil baris GITHUB_PAT untuk menghindari side-effect variabel lain
    while IFS= read -r line; do
        case "${line}" in
            GITHUB_PAT=*)
                export "${line}"
                ;;
        esac
    done < "${ENV_WORKSPACE}"
    set +a
fi

# Fallback: jika GITHUB_PAT tidak ada, coba dari environment
if [[ -z "${GITHUB_PAT:-}" ]]; then
    echo "[run_github_mcp] ERROR: GITHUB_PAT tidak ditemukan di ${ENV_WORKSPACE}" >&2
    exit 1
fi

# Export sebagai GITHUB_PERSONAL_ACCESS_TOKEN untuk GitHub MCP Server
export GITHUB_PERSONAL_ACCESS_TOKEN="${GITHUB_PAT}"

# Jalankan GitHub MCP Server via Docker
exec docker run -i --rm \
    -e GITHUB_PERSONAL_ACCESS_TOKEN \
    ghcr.io/github/github-mcp-server