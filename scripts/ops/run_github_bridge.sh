#!/usr/bin/env bash
# Launcher GitHub MCP bridge. Loads GITHUB_PAT from .env root.
set -euo pipefail
REPO_ROOT="/home/aseps/MCP"
# Load from consolidated config/env/ files first, then fallback to root .env
for f in "${REPO_ROOT}/config/env/.env.integrations" "${REPO_ROOT}/config/env/.env.cloud" "${REPO_ROOT}/.env"; do
  if [[ -f "${f}" ]]; then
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
    done < "${f}"
  fi
done

if [[ -z "${GITHUB_PAT:-}" ]]; then
  echo "[run_github_bridge] ERROR: GITHUB_PAT not found" >&2; exit 1
fi
export PYTHONPATH="${REPO_ROOT}"
cd "${REPO_ROOT}"
exec "${REPO_ROOT}/.venv/bin/python" -m servers.bridge.github_server