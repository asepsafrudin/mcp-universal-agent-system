#!/bin/bash
# ======================================================================
# 🚀 SERENA AGENT WORKSPACE MANAGER & LIFECYCLE CONTROLLER
# ======================================================================
# Location: /home/aseps/MCP/scripts/serena_manager.sh
# Perms: chmod +x
# Usage: ./serena_manager.sh [start|stop|restart|status|audit|log|help]
# ======================================================================

set -e

# Nonaktifkan exit-on-error sementara untuk health check loop
# (kita handle exit code secara manual)

# Configuration
PROJECT_ROOT="/home/aseps/MCP"
SERENA_BIN="${PROJECT_ROOT}/.venv/bin/serena-mcp-server"
PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
AUDIT_SCRIPT="${PROJECT_ROOT}/scripts/serena_audit.py"
HEALTH_SCRIPT="${PROJECT_ROOT}/scripts/serena_health_check.py"
SERENA_PORT="${SERENA_PORT:-8018}"
PID_FILE="/tmp/serena_mcp.pid"
LOG_FILE="/tmp/serena_mcp.log"

# Colors for premium UI styling
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0;37m' # No Color
BOLD='\033[1m'

# Heading banner
show_banner() {
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${BOLD}      🧬  SERENA MCP AGENT & PROCESS WORKSPACE CONTROLLER  🧬      ${NC}"
    echo -e "${CYAN}======================================================================${NC}"
}

# Verify environments
check_environment() {
    if [ ! -f "${SERENA_BIN}" ]; then
        echo -e "${RED}❌ Error: Serena MCP binary not found at ${SERENA_BIN}${NC}"
        echo -e "${YELLOW}👉 Make sure the virtualenv is properly set up in ${PROJECT_ROOT}/.venv${NC}"
        exit 1
    fi
}

start_server() {
    check_environment
    echo -e "${BLUE}⏳ Probing active Serena server instances...${NC}"
    
    if [ -f "${PID_FILE}" ]; then
        local pid
        pid=$(cat "${PID_FILE}" 2>/dev/null || true)
        if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
            echo -e "${YELLOW}⚠️  Serena MCP is already running under PID ${pid}.${NC}"
            echo -e "${YELLOW}👉 If you wish to restart, run: $0 restart${NC}"
            return 0
        fi
    fi

    # Fallback to check active processes
    local active_pid
    active_pid=$(pgrep -f "serena-mcp-server" || true)
    if [ -n "${active_pid}" ]; then
        echo -e "${YELLOW}⚠️  Found running serena process (PID: ${active_pid}) without a pid file.${NC}"
        echo "${active_pid}" > "${PID_FILE}"
        echo -e "${GREEN}✅ Re-associated PID file with active process ${active_pid}.${NC}"
        return 0
    fi

    echo -e "${GREEN}🚀 Launching Serena MCP Server in background...${NC}"
    
    # Run the server in the background using Server-Sent Events (SSE) mode on port 8018
    nohup "${SERENA_BIN}" start-mcp-server --transport sse --port "${SERENA_PORT}" --open-web-dashboard False > "${LOG_FILE}" 2>&1 &
    local new_pid=$!
    echo "${new_pid}" > "${PID_FILE}"

    echo -e "${BLUE}⏳ Menunggu Serena siap (polling aktif, maks 90s)...${NC}"

    # Readiness check aktif via serena_health_check.py (bukan sleep statis)
    # Cek lokal SSE port 8018 (default)
    local SERENA_LOCAL_URL="http://localhost:${SERENA_PORT}/sse"
    local ready=false
    set +e  # nonaktifkan exit-on-error selama polling
    for i in $(seq 1 45); do
        # Cek apakah proses masih hidup
        if ! kill -0 "${new_pid}" 2>/dev/null; then
            echo -e "${RED}❌ Proses PID ${new_pid} crash sebelum siap.${NC}"
            echo -e "${RED}   Log terakhir:${NC}"
            tail -n 15 "${LOG_FILE}"
            rm -f "${PID_FILE}"
            exit 1
        fi
        # HTTP polling ke endpoint
        if "${PYTHON_BIN}" "${HEALTH_SCRIPT}" --url "${SERENA_LOCAL_URL}" --quiet 2>/dev/null; then
            ready=true
            break
        fi
        sleep 2
    done
    set -e  # aktifkan kembali exit-on-error

    if [ "${ready}" = "true" ]; then
        echo -e "${GREEN}✅ Serena MCP Server successfully started!${NC}"
        echo -e "${BLUE}   • PID : ${new_pid}${NC}"
        echo -e "${BLUE}   • Log : ${LOG_FILE}${NC}"
        echo -e "${BLUE}   • URL : ${SERENA_LOCAL_URL}${NC}"
    else
        echo -e "${RED}❌ Serena tidak merespons setelah 90s. Last few lines of log:${NC}"
        tail -n 15 "${LOG_FILE}"
        exit 1
    fi
}

stop_server() {
    echo -e "${YELLOW}⏳ Stopping Serena MCP Server...${NC}"
    
    local stopped=false
    
    # 1. Try stopping using PID file
    if [ -f "${PID_FILE}" ]; then
        local pid
        pid=$(cat "${PID_FILE}" 2>/dev/null || true)
        if [ -n "${pid}" ]; then
            if kill -0 "${pid}" 2>/dev/null; then
                kill "${pid}" 2>/dev/null || kill -9 "${pid}" 2>/dev/null
                echo -e "${GREEN}✅ Terminated process ${pid} using PID file.${NC}"
                stopped=true
            fi
        fi
        rm -f "${PID_FILE}"
    fi

    # 2. Hard kill using pgrep/pkill
    local active_pids
    active_pids=$(pgrep -f "serena-mcp-server" || true)
    if [ -n "${active_pids}" ]; then
        for p in ${active_pids}; do
            kill "${p}" 2>/dev/null || kill -9 "${p}" 2>/dev/null
            echo -e "${GREEN}✅ Terminated running process ${p} via pkill.${NC}"
            stopped=true
        done
    fi

    if [ "${stopped}" = "true" ]; then
        echo -e "${GREEN}✅ Serena stopped successfully.${NC}"
    else
        echo -e "${BLUE}ℹ️  No active Serena MCP Server processes were running.${NC}"
    fi
}

show_status() {
    local running=false
    local pid=""
    
    if [ -f "${PID_FILE}" ]; then
        pid=$(cat "${PID_FILE}" 2>/dev/null || true)
        if [ -n "${pid}" ] && kill -0 "${pid}" 2>/dev/null; then
            running=true
        fi
    fi

    # Cross check
    local active_pids
    active_pids=$(pgrep -f "serena-mcp-server" || true)
    if [ -n "${active_pids}" ]; then
        running=true
        pid="${active_pids}"
    fi

    echo -e "\n${BOLD}📊 CURRENT OPERATIONAL STATUS:${NC}"
    if [ "${running}" = "true" ]; then
        echo -e "   • State   : ${GREEN}● RUNNING${NC}"
        echo -e "   • PID(s)  : ${BOLD}${pid}${NC}"
        echo -e "   • Path    : ${SERENA_BIN}"
        echo -e "   • Logs    : ${LOG_FILE}"
    else
        echo -e "   • State   : ${RED}○ STOPPED (Available)${NC}"
        echo -e "   • Path    : ${SERENA_BIN}"
    fi
    echo ""
}

show_logs() {
    if [ -f "${LOG_FILE}" ]; then
        echo -e "\n${BOLD}📄 LAST 25 LINES OF LOGS (${LOG_FILE}):${NC}"
        echo -e "${YELLOW}----------------------------------------------------------------------${NC}"
        tail -n 25 "${LOG_FILE}"
        echo -e "${YELLOW}----------------------------------------------------------------------${NC}"
    else
        echo -e "${YELLOW}⚠️  No log file found at ${LOG_FILE}${NC}"
    fi
}

run_audit() {
    if [ -f "${AUDIT_SCRIPT}" ]; then
        echo -e "${BLUE}🧠 Executing Deep Workspace & Process Efficiency Audit...${NC}"
        "${PYTHON_BIN}" "${AUDIT_SCRIPT}"
    else
        echo -e "${RED}❌ Error: Audit script not found at ${AUDIT_SCRIPT}${NC}"
        exit 1
    fi
}

show_help() {
    echo -e "Usage: $0 {start|stop|restart|status|audit|log|help}"
    echo ""
    echo -e "${BOLD}Commands:${NC}"
    echo -e "  ${GREEN}start${NC}    - Launch the Serena MCP server in the background"
    echo -e "  ${RED}stop${NC}     - Terminate all running Serena MCP server instances"
    echo -e "  ${YELLOW}restart${NC}  - Restart the Serena MCP server"
    echo -e "  ${BLUE}status${NC}   - Check if Serena is active and show process info"
    echo -e "  ${PURPLE}audit${NC}    - Run the deep process and script efficiency audit"
    echo -e "  ${CYAN}log${NC}      - View the latest lines from the server log file"
    echo -e "  ${NC}help${NC}     - Display this help information"
    echo ""
}

# Main Command Router
MODE="${1:-status}"

show_banner

case "${MODE}" in
    start)
        start_server
        ;;
    stop)
        stop_server
        ;;
    restart)
        stop_server
        sleep 1
        start_server
        ;;
    status)
        show_status
        ;;
    audit)
        run_audit
        ;;
    log)
        show_logs
        ;;
    help|-h|--help)
        show_help
        ;;
    *)
        echo -e "${RED}Error: Unknown command '${MODE}'${NC}"
        show_help
        exit 1
        ;;
esac

exit 0
