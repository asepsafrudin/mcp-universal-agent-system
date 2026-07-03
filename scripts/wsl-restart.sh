#!/bin/bash
# ============================================
# WSL + MCP Force Restart Script
# ============================================
# Script untuk restart paksa WSL dan MCP services
# Usage: ./wsl-restart.sh [--full]
#
# Options:
#   --full    Restart entire WSL instance (Windows side)
# ============================================

set -e

# Colors configuration (TTY Dependent)
if [ -t 1 ]; then
    RED='\033[0;31m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    BLUE='\033[0;34m'
    CYAN='\033[0;36m'
    NC='\033[0m'
else
    RED=''
    GREEN=''
    YELLOW=''
    BLUE=''
    CYAN=''
    NC=''
fi

FULL_RESTART=false

# Parse arguments
if [ "$1" == "--full" ]; then
    FULL_RESTART=true
fi

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}   WSL + MCP Force Restart   ${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

if [ "$FULL_RESTART" = true ]; then
    echo -e "${YELLOW}⚠ FULL WSL RESTART requested${NC}"
    echo "This will shutdown and restart the entire WSL instance."
    echo ""
    read -p "Continue? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
    
    echo -e "${BLUE}Shutting down WSL...${NC}"
    wsl.exe --shutdown
    
    echo -e "${BLUE}Waiting 5 seconds...${NC}"
    sleep 5
    
    echo -e "${BLUE}Starting WSL...${NC}"
    wsl.exe -d Ubuntu -- bash -c "echo 'WSL Restarted'"
    
    echo -e "${GREEN}✓ WSL restarted. Please re-run this script without --full to start services.${NC}"
    exit 0
fi

# Preflight check: Check if sudo can be run passwordless
if ! sudo -n true 2>/dev/null; then
    echo -e "${RED}✗ Sudo requires a password. Auto-restart cannot proceed without user interaction.${NC}"
    echo -e "Silakan jalankan perintah ini secara manual di terminal Anda untuk merestart layanan:"
    echo -e "  ${CYAN}sudo systemctl restart mcp-unified${NC}"
    exit 1
fi

# Normal restart - just services
echo -e "${BLUE}Step 1: Stopping MCP services...${NC}"
sudo systemctl stop wsl-health-monitor 2>/dev/null || true
sudo systemctl stop mcp-unified 2>/dev/null || true
echo -e "${GREEN}✓ Services stopped${NC}"

echo ""
echo -e "${BLUE}Step 2: Checking dependencies...${NC}"

# Check PostgreSQL
if ! docker ps | grep -q mcp-postgres; then
    echo -e "${YELLOW}⚠ Starting PostgreSQL (mcp-postgres)...${NC}"
    docker start mcp-postgres 2>/dev/null || echo "  Container not found, may need manual setup"
else
    echo -e "${GREEN}✓ PostgreSQL is running${NC}"
fi

# Check Redis
if ! docker ps | grep -q mcp-redis; then
    echo -e "${YELLOW}⚠ Starting Redis (mcp-redis)...${NC}"
    docker start mcp-redis 2>/dev/null || echo "  Container not found, may need manual setup"
else
    echo -e "${GREEN}✓ Redis is running${NC}"
fi

# Check Vane AI Search
if ! docker ps | grep -q vane; then
    echo -e "${YELLOW}⚠ Starting Vane AI Search (vane)...${NC}"
    docker start vane 2>/dev/null || echo "  Container not found, may need manual setup"
else
    echo -e "${GREEN}✓ Vane AI Search is running${NC}"
fi

# Check WAHA (WhatsApp)
if ! docker ps | grep -q waha; then
    echo -e "${YELLOW}⚠ Starting WAHA WhatsApp Gateway (waha)...${NC}"
    docker start waha 2>/dev/null || echo "  Container not found, may need manual setup"
else
    echo -e "${GREEN}✓ WAHA WhatsApp Gateway is running${NC}"
fi

echo ""
echo -e "${BLUE}Step 3: Starting MCP services...${NC}"
sudo systemctl daemon-reload
sudo systemctl start mcp-unified
sleep 3

# Verify MCP started
if systemctl is-active --quiet mcp-unified; then
    echo -e "${GREEN}✓ mcp-unified started${NC}"
else
    echo -e "${RED}✗ mcp-unified failed to start${NC}"
    echo "Check logs: sudo journalctl -u mcp-unified -n 50"
    exit 1
fi

# Optional: Start health monitor
sudo systemctl start wsl-health-monitor 2>/dev/null || true

echo ""
echo -e "${BLUE}Step 4: Verifying health endpoint...${NC}"
sleep 3

for i in {1..5}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✓ MCP server is responding${NC}"
        curl -s http://localhost:8000/health | python3 -m json.tool 2>/dev/null || true
        break
    else
        echo "  Attempt $i/5..."
        sleep 2
    fi
done

echo ""
echo -e "${BLUE}========================================${NC}"
echo -e "${GREEN}Restart complete!${NC}"
echo ""
echo "Commands:"
echo "  Check status:   ./wsl-status.sh"
echo "  View logs:      sudo journalctl -u mcp-unified -f"
echo "  Health check:   curl http://localhost:8000/health"
