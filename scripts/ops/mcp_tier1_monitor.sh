#!/bin/bash
# MCP Tier 1 Monitor & Self-Heal Script
# Dijalankan setiap 5 menit oleh cron
# Melakukan health check, save status, dan trigger self-heal jika perlu

set -e

MCP_ROOT="/home/aseps/MCP"
PYTHON_BIN="${MCP_ROOT}/.venv/bin/python3"
LOG_DIR="${MCP_ROOT}/logs"
STATUS_FILE="${LOG_DIR}/health_status.json"

echo "========================================="
echo "MCP Tier 1 Monitor Starting: $(date)"
echo "========================================="

# Step 1: Run health check
echo "[1/3] Running health check..."
set +e
${PYTHON_BIN} ${MCP_ROOT}/scripts/mcp_health_monitor.py
HEALTH_EXIT=$?
set -e

echo "Health check exit code: ${HEALTH_EXIT}"

# Step 2: Check if healing needed
if [ ${HEALTH_EXIT} -eq 1 ]; then
    echo "[2/3] Critical issues detected! Running self-heal..."
    set +e
    ${PYTHON_BIN} ${MCP_ROOT}/scripts/ops/mcp_self_heal.py
    HEAL_EXIT=$?
    set -e
    echo "Self-heal exit code: ${HEAL_EXIT}"
else
    echo "[2/3] No critical issues, skipping self-heal"
fi

# Step 3: Verify status after healing
echo "[3/3] Verifying final status..."
if [ -f "${STATUS_FILE}" ]; then
    echo "Current health status:"
    cat ${STATUS_FILE} | python3 -m json.tool 2>/dev/null || cat ${STATUS_FILE}
else
    echo "⚠️ Status file not found"
fi

echo "========================================="
echo "MCP Tier 1 Monitor Completed: $(date)"
echo "========================================="