#!/usr/bin/env bash
# run_github_mcp_npx.sh — Launcher for GitHub MCP Server via npx.
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
ENV_WORKSPACE="${REPO_ROOT}/config/env/.env.workspace"

# Load GITHUB_PAT from .env.workspace
if [[ -f "${ENV_WORKSPACE}" ]]; then
    set -a
    while IFS= read -r line; do
        case "${line}" in
            GITHUB_PAT=*)
                export "${line}"
                ;;
        esac
    done < "${ENV_WORKSPACE}"
    set +a
fi

if [[ -z "${GITHUB_PAT:-}" ]]; then
    echo "[run_github_mcp_npx] ERROR: GITHUB_PAT not found in ${ENV_WORKSPACE}" >&2
    exit 1
fi

export GITHUB_PERSONAL_ACCESS_TOKEN="${GITHUB_PAT}"

# Run GitHub MCP Server via npx
exec npx -y @modelcontextprotocol/server-github
