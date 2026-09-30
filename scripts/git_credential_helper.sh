#!/usr/bin/env bash
# git_credential_helper.sh — git credential helper backed by config/env.
#
# WHY THIS EXISTS
# The GitHub PAT used to be embedded directly in the remote URL, which meant it
# sat in plaintext in .git/config for both the hub and the core submodule, and
# `git remote -v` printed it on request. TASK-154 moved the value into the
# single consolidated location (config/env/.env.workspace, mode 600) and this
# helper feeds git from there instead.
#
# Wire it up with:
#   git config credential.helper '/home/aseps/MCP/scripts/git_credential_helper.sh'
#
# The helper never prints the token itself; it writes it on stdout only because
# that is the git credential protocol. Do not run it by hand in a shared shell.
set -uo pipefail

ENV_FILE="${MCP_GITHUB_ENV_FILE:-/home/aseps/MCP/config/env/.env.workspace}"
GIT_USERNAME="${MCP_GITHUB_USERNAME:-asepsafrudin}"

token=""
if [[ -f "${ENV_FILE}" ]]; then
    # Only the line we need; -m1 so a duplicate cannot leak a second value.
    token="$(grep -m1 '^GITHUB_PAT=' "${ENV_FILE}" 2>/dev/null | cut -d= -f2-)"
    # strip surrounding quotes and any trailing CR
    token="${token%$'\r'}"
    token="${token%\"}"
    token="${token#\"}"
    token="${token%\'}"
    token="${token#\'}"
fi

if [[ -z "${token}" ]]; then
    echo "git_credential_helper: no GITHUB_PAT found in ${ENV_FILE}" >&2
    exit 1
fi

echo "username=${GIT_USERNAME}"
echo "password=${token}"