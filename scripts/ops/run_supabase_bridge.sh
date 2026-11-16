#!/usr/bin/env bash
# Launcher Supabase MCP bridge. Loads SUPABASE_* from .env root.
set -euo pipefail
REPO_ROOT="/home/aseps/MCP"
# Load from consolidated config/env/ files first, then fallback to root .env
for f in "${REPO_ROOT}/config/env/.env.cloud" "${REPO_ROOT}/config/env/.env.integrations" "${REPO_ROOT}/.env"; do
  if [[ -f "${f}" ]]; then
    while IFS= read -r line; do
      case "${line}" in
        SUPABASE_URL=*|SUPABASE_KEY=*|SUPABASE_TOKEN=*|SB_URL=*|SB_KEY=*|SB_TOKEN=*)
          export "${line}"
          if [[ "${line}" == SB_URL=* && -z "${SUPABASE_URL:-}" ]]; then
            export SUPABASE_URL="${line#*=}"
          fi
          if [[ "${line}" == SB_KEY=* && -z "${SUPABASE_KEY:-}" ]]; then
            export SUPABASE_KEY="${line#*=}"
          fi
          if [[ "${line}" == SB_TOKEN=* && -z "${SUPABASE_TOKEN:-}" ]]; then
            export SUPABASE_TOKEN="${line#*=}"
          fi
          ;;
      esac
    done < "${f}"
  fi
done

if [[ -z "${SUPABASE_URL:-}" || -z "${SUPABASE_KEY:-}" ]]; then
  echo "[run_supabase_bridge] ERROR: SUPABASE_URL/SUPABASE_KEY not found" >&2; exit 1
fi
export PYTHONPATH="${REPO_ROOT}"
cd "${REPO_ROOT}"
exec "${REPO_ROOT}/.venv/bin/python" -m servers.bridge.supabase_server