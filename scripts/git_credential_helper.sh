#!/usr/bin/env bash
# git_credential_helper.sh — git credential helper backed by config/env.
#
# WHY THIS EXISTS
# The GitHub PAT used to be embedded directly in the remote URL, which meant it
# sat in plaintext in .git/config for both the hub and the core submodule, and
# `git remote -v` printed it on request. TASK-154 moved the value into
# config/env/ (mode 600) and this helper feeds git from there instead.
#
# The helper searches for `GITHUB_PAT=` across config/env/.env.* (priority:
# .env.workspace, then the rest), so the token may live in any consolidated
# config/env file (e.g. .env.integrations). Override with:
#   MCP_GITHUB_ENV_FILE=/path/to/.env.x     (explicit single file)
#   MCP_GITHUB_ENV_DIR=/path/to/env         (directory to scan)
#
# Wire it up with:
#   git config credential.helper '/home/aseps/MCP/scripts/git_credential_helper.sh'
#
# The helper writes the token on stdout only because that is the git credential
# protocol. Do not run it by hand in a shared shell.
set -uo pipefail

ENV_DIR="${MCP_GITHUB_ENV_DIR:-/home/aseps/MCP/config/env}"
GIT_USERNAME="${MCP_GITHUB_USERNAME:-asepsafrudin}"

# Candidate env files, in priority order.
candidates=()
if [[ -n "${MCP_GITHUB_ENV_FILE:-}" ]]; then
    candidates+=("${MCP_GITHUB_ENV_FILE}")
else
    candidates+=("${ENV_DIR}/.env.workspace")
    for f in "${ENV_DIR}"/.env.*; do
        case "$f" in
            *.example|*.backup*|*.bak*|*.deprecated*) continue ;;
        esac
        [[ "$f" == "${ENV_DIR}/.env.workspace" ]] && continue
        candidates+=("$f")
    done
fi

token=""
for f in "${candidates[@]}"; do
    [[ -f "$f" ]] || continue
    # -m1 so a duplicate cannot leak a second value. Tolerate "KEY = value" spacing.
    token="$(grep -m1 -E '^[[:space:]]*GITHUB_PAT[[:space:]]*=' "$f" 2>/dev/null | cut -d= -f2-)"
    token="$(printf '%s' "${token}" | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//')"
    if [[ -n "${token}" ]]; then
        break
    fi
done

# strip surrounding quotes and any trailing CR
token="${token%$'\r'}"
token="${token%\"}"
token="${token#\"}"
token="${token%\'}"
token="${token#\'}"

if [[ -z "${token}" ]]; then
    echo "git_credential_helper: no GITHUB_PAT found in ${ENV_DIR}/.env.* (or MCP_GITHUB_ENV_FILE)" >&2
    exit 1
fi

echo "username=${GIT_USERNAME}"
echo "password=${token}"
