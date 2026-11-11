#!/usr/bin/env bash
# git_credential_helper_ghs.sh — credential helper untuk repositori GHS-Sukaasih
set -uo pipefail

ENV_FILE="/home/aseps/MCP/config/env/.env.remote-access"
if [[ ! -f "${ENV_FILE}" ]]; then
    echo "git_credential_helper_ghs: file ${ENV_FILE} tidak ditemukan" >&2
    exit 1
fi

token="$(grep -m1 "^GITHUB_PAT_GHS=" "${ENV_FILE}" 2>/dev/null | cut -d= -f2-)"
# Strip quotes and spaces
token="$(printf '%s' "${token}" | tr -d \"\'\"\"\"'\r\n ')"

if [[ -z "${token}" ]]; then
    echo "git_credential_helper_ghs: no GITHUB_PAT_GHS found in ${ENV_FILE}" >&2
    exit 1
fi

echo "username=GHS-Sukaasih"
echo "password=${token}"

