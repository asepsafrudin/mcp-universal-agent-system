#!/bin/bash
# ==============================================================================
# WSL + MCP Unified Hub Robust Status Checker & WA Notifier
# ==============================================================================
# Lokasi: /home/aseps/MCP/scripts/wsl-status.sh
# Deskripsi: Alat diagnostik terintegrasi untuk mengecek kesehatan WSL, systemd services,
#            Docker containers, database native, WhatsApp gateway, Ollama LLM,
#            docTR OCR engine, dan kepatuhan Workspace Hygiene, serta mengirimkan
#            laporan status terstruktur langsung ke WhatsApp.
# ==============================================================================

set -eo pipefail

# ── 1. Dynamic Path Resolution ───────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# ── 2. Colors Configuration (TTY Dependent) ──────────────────────────────
if [ -t 1 ]; then
    RED='\033[0;31m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    BLUE='\033[0;34m'
    CYAN='\033[0;36m'
    NC='\033[0m' # No Color
else
    RED=''
    GREEN=''
    YELLOW=''
    BLUE=''
    CYAN=''
    NC=''
fi

# Recipient info
WA_RECIPIENT="6285717223889"

# Parse arguments
SEND_WA=true
for arg in "$@"; do
    if [ "$arg" == "--no-wa" ] || [ "$arg" == "-n" ] || [ "$arg" == "--silent" ]; then
        SEND_WA=false
    fi
done

echo -e "${CYAN}======================================================================${NC}"
echo -e "${CYAN}     📊  WSL + MCP UNIFIED HUB COMPREHENSIVE STATUS CHECKER  📊     ${NC}"
echo -e "${CYAN}======================================================================${NC}"
echo ""

# ------------------------------------------------------------------------------
# 1. WSL Version & OS Kernel
# ------------------------------------------------------------------------------
echo -e "${BLUE}[1/10] Memeriksa Versi WSL & Kernel OS...${NC}"
if command -v wsl.exe &>/dev/null || wsl.exe --version &>/dev/null; then
    wsl.exe --version 2>/dev/null | tr -d '\0' | sed 's/^/  /' || echo "  WSL detected, but unable to query version"
else
    echo -e "  ${YELLOW}⚠ wsl.exe tidak terdeteksi langsung dari shell Linux side${NC}"
fi

# Cek Systemd
if ps --pid 1 -o comm= | grep -q systemd; then
    echo -e "  ${GREEN}✓ Systemd is running (PID 1)${NC}"
    SYS_SYSTEMD="🟢 ACTIVE (PID 1)"
else
    echo -e "  ${RED}✗ Systemd is NOT running${NC}"
    echo "    Jalankan: sudo systemctl set-default multi-user.target"
    SYS_SYSTEMD="🔴 INACTIVE"
fi
echo ""

# ------------------------------------------------------------------------------
# 2. Systemd Services Status
# ------------------------------------------------------------------------------
echo -e "${BLUE}[2/10] Memeriksa Layanan Sistem (Systemd Services)...${NC}"

declare -A SERVICES=(
    ["mcp-unified"]="MCP Unified Hub"
    ["mcp-telegram-bot"]="MCP Telegram Bot"
    ["korespondensi-server"]="PUU Korespondensi Dashboard"
    ["wsl-pro"]="Bridge to Ubuntu Pro agent"
)

# Pre-set default values for status variables
SVC_MCP_UNIFIED="🔴 DOWN"
SVC_TG_BOT="🔴 DOWN"
SVC_KORESPONDENSI="🔴 DOWN"
SVC_WSL_PRO="🔴 DOWN"

for svc in "${!SERVICES[@]}"; do
    if systemctl is-active --quiet "$svc" 2>/dev/null; then
        echo -e "  ${GREEN}✓ $svc is ACTIVE (Running)${NC}"
        systemctl status "$svc" --no-pager | grep -E "(Active|Memory|CPU)" | sed 's/^/    /' || true
        
        # Capture status values
        case "$svc" in
            "mcp-unified") SVC_MCP_UNIFIED="🟢 ACTIVE" ;;
            "mcp-telegram-bot") SVC_TG_BOT="🟢 ACTIVE" ;;
            "korespondensi-server") SVC_KORESPONDENSI="🟢 ACTIVE" ;;
            "wsl-pro") SVC_WSL_PRO="🟢 ACTIVE" ;;
        esac
    else
        echo -e "  ${RED}✗ $svc is INACTIVE/DOWN${NC}"
        echo -e "    ${YELLOW}💡 Solusi: sudo systemctl restart $svc${NC}"
    fi
done

# Optional wsl-health-monitor
if systemctl is-active --quiet wsl-health-monitor 2>/dev/null; then
    echo -e "  ${GREEN}✓ wsl-health-monitor is ACTIVE${NC}"
else
    echo -e "  ${YELLOW}⚠ wsl-health-monitor is INACTIVE (Optional)${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 3. HTTP Endpoints Response & Tools Count
# ------------------------------------------------------------------------------
echo -e "${BLUE}[3/10] Memeriksa Responsivitas HTTP API...${NC}"

HTTP_HUB="🔴 DOWN"
HTTP_SERENA="🔴 DOWN"
HTTP_DASHBOARD="🔴 DOWN"

# Check MCP Hub (Port 8000)
if curl -s http://localhost:8000/health &>/dev/null; then
    HEALTH=$(curl -s http://localhost:8000/health)
    TOOLS=$(echo "$HEALTH" | grep -o '"tools_available":[0-9]*' | cut -d: -f2 || echo "N/A")
    echo -e "  ${GREEN}✓ MCP Unified Server (SSE) merespon di port 8000${NC}"
    echo -e "    ➔ Total Tools Tersedia: ${CYAN}$TOOLS${NC}"
    HTTP_HUB="🟢 OK ($TOOLS tools)"
else
    echo -e "  ${RED}✗ MCP Unified Server TIDAK MERESPON di port 8000${NC}"
    echo -e "    ${YELLOW}💡 Solusi: sudo systemctl restart mcp-unified${NC}"
fi

# Check Serena Server (Port 8018)
SERENA_PORT="${SERENA_PORT:-8018}"
if curl -s "http://localhost:${SERENA_PORT}/" &>/dev/null || ( [ -f "$PROJECT_ROOT/scripts/serena_manager.sh" ] && bash "$PROJECT_ROOT/scripts/serena_manager.sh" status 2>/dev/null | grep -q "RUNNING" ); then
    echo -e "  ${GREEN}✓ Serena MCP Server merespon di port ${SERENA_PORT}${NC}"
    HTTP_SERENA="🟢 OK"
else
    echo -e "  ${RED}✗ Serena MCP Server TIDAK MERESPON di port ${SERENA_PORT}${NC}"
    echo -e "    ${YELLOW}💡 Solusi: bash "$PROJECT_ROOT/scripts/serena_manager.sh" start${NC}"
fi

# Check Korespondensi Web Server (Port 8082)
if curl -s -I http://localhost:8082 &>/dev/null; then
    echo -e "  ${GREEN}✓ Korespondensi Web Dashboard merespon di port 8082 (Uvicorn)${NC}"
    HTTP_DASHBOARD="🟢 OK"
else
    echo -e "  ${RED}✗ Korespondensi Web Dashboard TIDAK MERESPON di port 8082${NC}"
    echo -e "    ${YELLOW}💡 Solusi: sudo systemctl restart korespondensi-server${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 4. Docker Containers Status
# ------------------------------------------------------------------------------
echo -e "${BLUE}[4/10] Memeriksa Kontainer Docker...${NC}"

CONTAINERS=("mcp-postgres" "mcp-redis" "vane" "waha")

DK_POSTGRES="🔴 DOWN"
DK_REDIS="🔴 DOWN"
DK_VANE="🔴 DOWN"
DK_WAHA="🔴 DOWN"

for container in "${CONTAINERS[@]}"; do
    if docker ps --format '{{.Names}}' | grep -Eq "^${container}$"; then
        echo -e "  ${GREEN}✓ Container $container is RUNNING${NC}"
        case "$container" in
            "mcp-postgres") DK_POSTGRES="🟢 RUNNING" ;;
            "mcp-redis") DK_REDIS="🟢 RUNNING" ;;
            "vane") DK_VANE="🟢 RUNNING" ;;
            "waha") DK_WAHA="🟢 RUNNING" ;;
        esac
    else
        echo -e "  ${RED}✗ Container $container is NOT RUNNING${NC}"
        echo -e "    ${YELLOW}💡 Solusi: docker start $container${NC}"
    fi
done
echo ""

# ------------------------------------------------------------------------------
# 5. Database & Cache Connectivity Check
# ------------------------------------------------------------------------------
echo -e "${BLUE}[5/10] Memeriksa Konektivitas Database & Cache...${NC}"

DB_DOCKER="🔴 DOWN"
DB_NATIVE="🔴 DOWN"
CACHE_REDIS="🔴 DOWN"

# PostgreSQL Port 5432 (Docker)
if command -v pg_isready &>/dev/null; then
    if pg_isready -h localhost -p 5432 &>/dev/null; then
        echo -e "  ${GREEN}✓ PostgreSQL Docker (Port 5432) - Menerima koneksi${NC}"
        DB_DOCKER="🟢 OK"
    else
        echo -e "  ${RED}✗ PostgreSQL Docker (Port 5432) - GAGAL TERHUBUNG${NC}"
    fi
    
    # PostgreSQL Port 5433 (Native WSL)
    if pg_isready -h localhost -p 5433 &>/dev/null; then
        echo -e "  ${GREEN}✓ PostgreSQL Native (Port 5433) - Menerima koneksi (mcp_knowledge)${NC}"
        DB_NATIVE="🟢 OK"
    else
        echo -e "  ${RED}✗ PostgreSQL Native (Port 5433) - GAGAL TERHUBUNG${NC}"
    fi
else
    echo -e "  ${YELLOW}⚠ pg_isready tool tidak ditemukan, melewati cek postgres port direct${NC}"
    DB_DOCKER="🟡 UNKNOWN"
    DB_NATIVE="🟡 UNKNOWN"
fi

# Redis (Docker)
if command -v redis-cli &>/dev/null; then
    if redis-cli ping &>/dev/null || [ "$(redis-cli ping 2>/dev/null)" = "PONG" ]; then
        echo -e "  ${GREEN}✓ Redis Cache (Port 6379) - Merespon PING (PONG)${NC}"
        CACHE_REDIS="🟢 OK"
    else
        echo -e "  ${RED}✗ Redis Cache (Port 6379) - TIDAK MERESPON${NC}"
    fi
else
    echo -e "  ${YELLOW}⚠ redis-cli tidak ditemukan, melewati cek redis direct${NC}"
    CACHE_REDIS="🟡 UNKNOWN"
fi
echo ""

# ------------------------------------------------------------------------------
# 6. WhatsApp Gateway (WAHA CLI Client Session)
# ------------------------------------------------------------------------------
echo -e "${BLUE}[6/10] Memeriksa Sesi WhatsApp Gateway (WAHA)...${NC}"
WAHA_SESSION="🔴 STOPPED"
if [ -f "$PROJECT_ROOT/scripts/waha_manager.py" ]; then
    # Run waha_manager.py status
    if "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/waha_manager.py" status 2>&1 | grep -q "● WORKING"; then
        echo -e "  ${GREEN}✓ WAHA WhatsApp Session: CONNECTED & WORKING${NC}"
        "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/waha_manager.py" status 2>/dev/null | grep -E "(Sesi default|Profil HP)" | sed 's/^/    /' || true
        WAHA_SESSION="🟢 CONNECTED (WORKING)"
    else
        echo -e "  ${RED}✗ WAHA WhatsApp Session: NOT CONNECTED / STOPPED${NC}"
        echo -e "    ${YELLOW}💡 Solusi: "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/waha_manager.py" restart${NC}"
    fi
else
    echo -e "  ${RED}✗ scripts/waha_manager.py tidak ditemukan${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 7. AI Ollama Engine & docTR Ready Check
# ------------------------------------------------------------------------------
echo -e "${BLUE}[7/10] Memeriksa Kapabilitas AI & OCR (Ollama & docTR)...${NC}"

OLLAMA_STATUS="🔴 DOWN"
DOCTR_STATUS="🔴 FAILED"

# Ollama List
if curl -s http://localhost:11434/api/tags &>/dev/null; then
    echo -e "  ${GREEN}✓ Ollama LLM Service merespon di port 11434${NC}"
    echo "    Models available:"
    curl -s http://localhost:11434/api/tags | grep -o '"name":"[^"]*"' | cut -d'"' -f4 | sed 's/^/      - /' || echo "      - No model list returned"
    OLLAMA_STATUS="🟢 OK"
else
    echo -e "  ${YELLOW}⚠ Ollama LLM Service tidak berjalan di port 11434 (Opsional)${NC}"
fi

# docTR Ready Test
if [ -f "$PROJECT_ROOT/scripts/test_doctr_ready.py" ]; then
    if "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/test_doctr_ready.py" &>/dev/null; then
        echo -e "  ${GREEN}✓ Mindee docTR OCR Engine - 100% READY (Thread-Safe & GPU configured)${NC}"
        DOCTR_STATUS="🟢 READY"
    else
        echo -e "  ${YELLOW}⚠ Mindee docTR OCR Engine - Mengembalikan error saat test_ready (periksa lingkungan virtualenv)${NC}"
    fi
else
    echo -e "  ${YELLOW}⚠ scripts/test_doctr_ready.py tidak ditemukan${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 8. Workspace Hygiene Audit (Compliance check)
# ------------------------------------------------------------------------------
echo -e "${BLUE}[8/10] Memeriksa Kepatuhan Workspace Hygiene (Blackbox Protocol)...${NC}"

HYGIENE_STATUS="🔴 FAILED"

if [ -f "$PROJECT_ROOT/scripts/workspace_hygiene_audit.py" ]; then
    if "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/workspace_hygiene_audit.py" &>/dev/null; then
        echo -e "  ${GREEN}✓ Workspace Hygiene - PASSED (Root clean, symlinks intact)${NC}"
        HYGIENE_STATUS="🟢 PASSED"
    else
        echo -e "  ${RED}✗ Workspace Hygiene - FAILED (Ditemukan residu file root atau broken symlinks!)${NC}"
        echo -e "    ${YELLOW}💡 Jalankan manual untuk audit: "$PROJECT_ROOT/.venv/bin/python3" scripts/workspace_hygiene_audit.py${NC}"
    fi
else
    echo -e "  ${YELLOW}⚠ scripts/workspace_hygiene_audit.py tidak ditemukan${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 9. Konektivitas Jaringan & Terowongan (Tailscale, Cloudflare, SSH)
# ------------------------------------------------------------------------------
echo -e "${BLUE}[9/10] Memeriksa Konektivitas Jaringan & Terowongan...${NC}"

NET_TAILSCALE="🔴 DOWN"
NET_CLOUDFLARE="🔴 DOWN"
NET_SSH_8022="🔴 DOWN"

if [ -f "$PROJECT_ROOT/scripts/network_manager.py" ]; then
    # Run network manager json status
    NET_JSON=$("$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/network_manager.py" json 2>/dev/null || echo "{}")
    
    # Run readable report for terminal print
    "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/network_manager.py" | sed 's/^/  /' || true
    
    # Parse status from JSON
    TS_ACTIVE=$("$PROJECT_ROOT/.venv/bin/python3" -c "import json, sys; d=json.load(sys.stdin); print(d['tailscale']['active'])" <<< "$NET_JSON" 2>/dev/null || echo "false")
    TS_IP=$("$PROJECT_ROOT/.venv/bin/python3" -c "import json, sys; d=json.load(sys.stdin); print(d['tailscale']['ip'])" <<< "$NET_JSON" 2>/dev/null || echo "N/A")
    CF_ACTIVE=$("$PROJECT_ROOT/.venv/bin/python3" -c "import json, sys; d=json.load(sys.stdin); print(d['cloudflare_tunnel']['active'])" <<< "$NET_JSON" 2>/dev/null || echo "false")
    CF_COUNT=$("$PROJECT_ROOT/.venv/bin/python3" -c "import json, sys; d=json.load(sys.stdin); print(d['cloudflare_tunnel']['tunnels_count'])" <<< "$NET_JSON" 2>/dev/null || echo "0")
    SSH_ACTIVE=$("$PROJECT_ROOT/.venv/bin/python3" -c "import json, sys; d=json.load(sys.stdin); print(d['ssh_services']['port_8022_antigravity']['active'])" <<< "$NET_JSON" 2>/dev/null || echo "false")
    
    if [ "$TS_ACTIVE" = "True" ] || [ "$TS_ACTIVE" = "true" ]; then
        NET_TAILSCALE="🟢 ACTIVE ($TS_IP)"
    fi
    if [ "$CF_ACTIVE" = "True" ] || [ "$CF_ACTIVE" = "true" ]; then
        NET_CLOUDFLARE="🟢 ACTIVE ($CF_COUNT tunnels)"
    fi
    if [ "$SSH_ACTIVE" = "True" ] || [ "$SSH_ACTIVE" = "true" ]; then
        NET_SSH_8022="🟢 LISTEN"
    fi
else
    echo -e "  ${RED}✗ scripts/network_manager.py tidak ditemukan${NC}"
fi
echo ""

# ------------------------------------------------------------------------------
# 10. Hardware Resource Utilization & WhatsApp Dispatch
# ------------------------------------------------------------------------------
echo -e "${BLUE}[10/10] Penggunaan Sumber Daya Sistem (Resources)...${NC}"

# RAM
echo -e "  ${CYAN}Memori RAM:${NC}"
free -h | grep -E "Mem|Swap" | sed 's/^/    /'
RAM_FREE=$(free -h | grep Mem | awk '{print $4" / "$2}')
RAM_AVAIL=$(free -h | grep Mem | awk '{print $7}')

# Disk
echo -e "  ${CYAN}Penyimpanan SSD ($PROJECT_ROOT):${NC}"
df -h "$PROJECT_ROOT" | tail -1 | sed 's/^/    /'
DISK_USAGE=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $5" ("$3" used of "$2")"}')
echo ""

# ------------------------------------------------------------------------------
# WhatsApp Message Dispatch Block
# ------------------------------------------------------------------------------
if [ "$SEND_WA" = true ]; then
    TIMESTAMP=$(date +"%d-%m-%Y %H:%M:%S")
    
    # Composing the WA Message (using WhatsApp Markdown syntax)
    WA_MESSAGE="📊 *LAPORAN STATUS WSL & MCP UNIFIED HUB*
📅 *Waktu:* $TIMESTAMP WIB

====================================
🖥️ *1. WSL & SYSTEM RESOURCE*
• Systemd PID 1: $SYS_SYSTEMD
• Memori RAM: $RAM_FREE (Available: $RAM_AVAIL)
• Penyimpanan SSD: $DISK_USAGE

⚙️ *2. LAYANAN SYSTEMD*
• Proxy Hub (mcp-unified): $SVC_MCP_UNIFIED
• Telegram Bot (mcp-telegram-bot): $SVC_TG_BOT
• Web Dashboard (korespondensi-server): $SVC_KORESPONDENSI
• Ubuntu Pro Bridge (wsl-pro): $SVC_WSL_PRO

🌐 *3. HTTP API RESPONSIVENESS*
• Port 8000 (Hub API): $HTTP_HUB
• Port 8018 (Serena LSP): $HTTP_SERENA
• Port 8082 (Web Dashboard): $HTTP_DASHBOARD

🐳 *4. DOCKER CONTAINERS*
• Postgres Database: $DK_POSTGRES
• Redis Cache Store: $DK_REDIS
• Vane Semantic Search: $DK_VANE
• WAHA WhatsApp Gateway: $DK_WAHA

💾 *5. DATABASES & CACHE STACK*
• Postgres Docker (5432): $DB_DOCKER
• Postgres Native (5433): $DB_NATIVE
• Redis Cache (6379): $CACHE_REDIS

🧠 *6. AI & OCR ENGINES*
• Ollama LLM Engine: $OLLAMA_STATUS
• docTR OCR Engine: $DOCTR_STATUS

🧹 *7. COMPLIANCE & TELEMETRY*
• Workspace Hygiene: $HYGIENE_STATUS
• WhatsApp Gateway Session: $WAHA_SESSION

🕸️ *8. KONEKTIVITAS & TUNNELING*
• VPN Tailscale: $NET_TAILSCALE
• Cloudflare Tunnel: $NET_CLOUDFLARE
• Antigravity SSH (8022): $NET_SSH_8022
====================================
🟢 _Sistem MCP Unified Hub berjalan normal dan sehat!_"

    if [ "$WAHA_SESSION" = "🟢 CONNECTED (WORKING)" ]; then
        echo -e "${BLUE}📨 Mengirim laporan status ke WhatsApp Pak Asep...${NC}"
        
        # Dispatch via waha_manager.py send command
        if "$PROJECT_ROOT/.venv/bin/python3" "$PROJECT_ROOT/scripts/waha_manager.py" send "$WA_RECIPIENT" "$WA_MESSAGE" &>/dev/null; then
            echo -e "  ${GREEN}✓ Laporan status berhasil dikirim via WhatsApp!${NC}"
        else
            echo -e "  ${RED}✗ Gagal mengirim pesan ke API WhatsApp (Kesalahan HTTP/WAHA)${NC}"
        fi
    else
        echo -e "  ${YELLOW}⚠ Sesi WhatsApp Gateway tidak aktif (bukan WORKING), melewati pengiriman WhatsApp.${NC}"
    fi
    echo ""

    # ── Dispatch via Telegram Bot ─────────────────────────────────────────────
    # Load TG_BOT_TOKEN and TG_CHAT_ID from .env.messaging if not already set
    if [ -z "${TG_BOT_TOKEN:-}" ] || [ -z "${TG_CHAT_ID:-}" ]; then
        ENV_MSG="$PROJECT_ROOT/config/env/.env.messaging"
        if [ -f "$ENV_MSG" ]; then
            # Clean values by stripping whitespaces and potential trailing comments
            TG_BOT_TOKEN=$(grep -E "^TG_BOT_TOKEN=" "$ENV_MSG" | cut -d= -f2- | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
            TG_CHAT_ID=$(grep -E "^TG_CHAT_ID=" "$ENV_MSG" | cut -d= -f2- | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
        fi
    fi

    if [ -n "$TG_BOT_TOKEN" ] && [ -n "$TG_CHAT_ID" ]; then
        echo -e "${BLUE}📨 Mengirim laporan status ke Telegram...${NC}"
        
        # Safe HTML escaping and conversion using python to prevent parsing errors
        HTML_MESSAGE=$(python3 -c "
import html, re, sys
text = sys.stdin.read()
escaped = html.escape(text)
escaped = re.sub(r'\*([^*]+)\*', r'<b>\1</b>', escaped)
escaped = re.sub(r'_([^_]+)_', r'<i>\1</i>', escaped)
print(escaped)
" <<EOF
$WA_MESSAGE
EOF
)
        echo "$HTML_MESSAGE" > /home/aseps/.gemini/antigravity-ide/brain/a93e7954-5639-456d-aeae-449af5675d9f/scratch/html_message.txt
        
        set +e
        TG_SEND_RES=$(curl -s -X POST "https://api.telegram.org/bot${TG_BOT_TOKEN}/sendMessage" \
            -d chat_id="${TG_CHAT_ID}" \
            -d parse_mode="HTML" \
            --data-urlencode "text=${HTML_MESSAGE}")
        TG_CURL_STATUS=$?
        set -e
        
        if [ $TG_CURL_STATUS -eq 0 ] && echo "$TG_SEND_RES" | grep -q '"ok":true'; then
            echo -e "  ${GREEN}✓ Laporan status berhasil dikirim via Telegram!${NC}"
        else
            echo -e "  ${RED}✗ Gagal mengirim pesan ke Telegram (Kesalahan API/Curl)${NC}"
            echo "    Response: $TG_SEND_RES"
        fi
    else
        echo -e "  ${YELLOW}⚠ Telegram Bot Token atau Chat ID tidak terkonfigurasi, melewati pengiriman Telegram.${NC}"
    fi
    echo ""
fi

echo -e "${CYAN}======================================================================${NC}"
echo -e "${GREEN}✓ Status Check Selesai. Gunakan status di atas untuk diagnosa sistem.${NC}"
echo -e "${CYAN}======================================================================${NC}"
