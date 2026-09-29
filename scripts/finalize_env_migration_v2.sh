#!/usr/bin/env bash
# finalize_env_migration_v2.sh — finish the TASK-154 credential migration.
#
# Does three things, in order, aborting on the first unsafe condition:
#   1. install the corrected unit files into /etc/systemd/system  (needs root)
#   2. verify NO installed unit still references the root .env
#   3. rename /home/aseps/MCP/.env -> .env.deprecated.YYYYMMDD    (rollback copy)
#   4. re-verify that credentials still load and nothing was lost
#
# Step 3 is the reason this must be a human-run step: it is irreversible in the
# sense that 7 installed services would fail to start if any of them still
# required the root .env (their EnvironmentFile has no `-` prefix). The script
# refuses to rename until step 2 proves the file is no longer referenced.
#
# Usage:
#   bash scripts/finalize_env_migration_v2.sh             # dry-run, no sudo needed
#   sudo bash scripts/finalize_env_migration_v2.sh --apply
#
# Rollback:  mv /home/aseps/MCP/.env.deprecated.YYYYMMDD /home/aseps/MCP/.env
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
UNIT_DIR="/etc/systemd/system"
ROOT_ENV="${REPO_ROOT}/.env"
STAMP="$(date +%Y%m%d)"
DEPRECATED="${ROOT_ENV}.deprecated.${STAMP}"
PYTHON="${REPO_ROOT}/.venv/bin/python"
SYNC_SCRIPT="${REPO_ROOT}/scripts/sync_systemd_env_v2.sh"

DRY_RUN=1
[[ "${1:-}" == "--apply" ]] && DRY_RUN=0

hr() { printf '%s\n' "------------------------------------------------------------"; }
step() { echo; hr; echo "STEP $1 — $2"; hr; }

if [[ "${DRY_RUN}" == "0" && "${EUID}" -ne 0 ]]; then
    echo "ERROR: --apply requires root. Re-run with: sudo bash $0 --apply" >&2
    exit 1
fi

echo "=== TASK-154 finalize env migration ==="
echo "mode: $([[ ${DRY_RUN} == 1 ]] && echo 'DRY-RUN' || echo 'APPLY')"
echo "root .env: ${ROOT_ENV}"
if [[ -e "${DEPRECATED}" ]]; then
    echo "note: ${DEPRECATED} already exists — will not overwrite"
fi

# ---------------------------------------------------------------- step 1
step 1 "install corrected unit files into ${UNIT_DIR}"
if [[ "${DRY_RUN}" == "1" ]]; then
    bash "${SYNC_SCRIPT}" || { echo "ABORT: source sync dry-run failed"; exit 1; }
    echo
    echo "(dry-run: would now run 'sudo bash ${SYNC_SCRIPT} --apply')"
else
    bash "${SYNC_SCRIPT}" --apply || { echo "ABORT: unit install failed"; exit 1; }
fi

# ---------------------------------------------------------------- step 2
step 2 "verify no installed unit still references the root .env"
if [[ "${DRY_RUN}" == "1" ]]; then
    echo "would check: grep -rl 'MCP/\.env' ${UNIT_DIR}/*.service"
    LEFTOVER="$(grep -rl 'MCP/\.env' "${UNIT_DIR}"/*.service 2>/dev/null || true)"
else
    LEFTOVER="$(grep -rl 'MCP/\.env' "${UNIT_DIR}"/*.service 2>/dev/null || true)"
fi

if [[ -n "${LEFTOVER}" ]]; then
    echo "these installed units still reference the root .env:"
    echo "${LEFTOVER}" | sed 's/^/   /'
    echo
    if [[ "${DRY_RUN}" == "1" ]]; then
        echo "EXPECTED DURING DRY-RUN — step 1 (apply) installs the corrected units."
        echo "After 'sudo ... --apply', step 2 re-checks and aborts if anything remains."
    else
        echo "ABORT — fix these before renaming ${ROOT_ENV}."
        echo "Renaming now would make those services fail to start (their"
        echo "EnvironmentFile has no '-' prefix, so a missing file is fatal)."
        exit 1
    fi
else
    echo "OK — no installed unit references the root .env"
fi

# ---------------------------------------------------------------- step 3
step 3 "rename root .env to a deprecated rollback copy"
if [[ ! -e "${ROOT_ENV}" ]]; then
    echo "root .env not present — nothing to rename"
elif [[ -e "${DEPRECATED}" ]]; then
    echo "target already exists, leaving ${ROOT_ENV} untouched:"
    echo "   ${DEPRECATED}"
elif [[ "${DRY_RUN}" == "1" ]]; then
    echo "would rename:"
    echo "   ${ROOT_ENV}"
    echo "   -> ${DEPRECATED}"
else
    mv "${ROOT_ENV}" "${DEPRECATED}"
    chmod 600 "${DEPRECATED}"
    echo "renamed -> ${DEPRECATED}"
fi

# ---------------------------------------------------------------- step 4
step 4 "re-verify credentials still load without the root .env"
if [[ "${DRY_RUN}" == "1" ]]; then
    echo "would run: cd ${REPO_ROOT} && ${PYTHON} scripts/check_env_health_v2.py"
else
    cd "${REPO_ROOT}"
    MCP_ENV_NO_ROOT=1 "${PYTHON}" scripts/check_env_health_v2.py || true
    echo
    echo "sanity: is any key still missing?"
    MCP_ENV_NO_ROOT=1 "${PYTHON}" - <<'PY'
import os, sys
sys.path.insert(0, "/home/aseps/MCP")
from scripts.load_env import load_env
load_env(verbose=False)
required = ["PG_PASSWORD", "POSTGRES_PASSWORD", "REDIS_URL", "DATABASE_URL",
            "GITHUB_PAT", "TELEGRAM_BOT_TOKEN", "GEMINI_API_KEY", "MCP_SERVER_URL"]
missing = [k for k in required if not os.getenv(k)]
print("required keys missing:", missing if missing else "NONE")
raise SystemExit(1 if missing else 0)
PY
fi

# ---------------------------------------------------------------- summary
echo
hr
if [[ "${DRY_RUN}" == "1" ]]; then
    echo "DRY-RUN complete. To apply:"
    echo "    sudo bash ${REPO_ROOT}/scripts/finalize_env_migration_v2.sh --apply"
else
    echo "DONE."
    echo "rollback : mv ${DEPRECATED} ${ROOT_ENV}"
    echo "verify   : grep -rl 'MCP/\\.env' ${UNIT_DIR}/*.service   # expect no output"
    echo "verify   : systemctl status mcp-unified mcp-telegram-bot living-archive"
fi