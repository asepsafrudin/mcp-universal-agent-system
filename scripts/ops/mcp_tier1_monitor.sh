#!/bin/bash
# MCP Tier 1 Monitor & Self-Heal Script
# Dijalankan setiap 5 menit oleh cron
# Urutan:
#   1) Tier 1 health check deterministik (--defer-alerts bila perlu self-heal dulu)
#   2) Non-sudo self-heal/reconcile state unit user yang telah sehat
#   3) Re-probe + Tier 2 triase AI (bila masih ada error log) + 1x Digest Alert WA

set -e

MCP_ROOT="/home/aseps/MCP"
PYTHON_BIN="${MCP_ROOT}/.venv/bin/python3"
LOG_DIR="${MCP_ROOT}/logs"
STATUS_FILE="${LOG_DIR}/health_status.json"

echo "========================================="
echo "MCP Tier 1 Monitor Starting: $(date)"
echo "========================================="

# Step 1: Pre-check health (tunda kirim alert WA sampai kesempatan self-heal selesai)
echo "[1/3] Running initial Tier 1 health check..."
set +e
"${PYTHON_BIN}" "${MCP_ROOT}/scripts/mcp_health_monitor.py" --no-alert --no-triage
HEALTH_EXIT=$?
set -e

echo "Initial health check exit code: ${HEALTH_EXIT}"

# Step 2: Jalankan self-heal non-sudo bila ada critical (1) atau warning runner (2)
if [ "${HEALTH_EXIT}" -eq 1 ] || [ "${HEALTH_EXIT}" -eq 2 ]; then
    echo "[2/3] Issues detected (exit=${HEALTH_EXIT}). Running non-sudo self-heal..."
    set +e
    "${PYTHON_BIN}" "${MCP_ROOT}/scripts/ops/mcp_self_heal.py"
    HEAL_EXIT=$?
    set -e
    echo "Self-heal exit code: ${HEAL_EXIT}"

    echo "[3/3] Re-verifying status, Tier 2 triage (if error persists), and consolidated alert..."
    set +e
    "${PYTHON_BIN}" "${MCP_ROOT}/scripts/mcp_health_monitor.py"
    FINAL_EXIT=$?
    set -e
    echo "Final health check exit code: ${FINAL_EXIT}"
else
    echo "[2/3] All services healthy; reconciling recovery state..."
    set +e
    "${PYTHON_BIN}" "${MCP_ROOT}/scripts/ops/mcp_self_heal.py"
    HEAL_EXIT=$?
    set -e
    echo "Recovery state reconciliation exit code: ${HEAL_EXIT}"

    echo "[3/3] Flushing recovery/pending digest if any..."
    set +e
    "${PYTHON_BIN}" "${MCP_ROOT}/scripts/mcp_health_monitor.py"
    FINAL_EXIT=$?
    set -e
    echo "[3/3] Completed (exit=${FINAL_EXIT})."
fi

if [ ! -f "${STATUS_FILE}" ]; then
    echo "⚠️ Status file not found: ${STATUS_FILE}"
fi
