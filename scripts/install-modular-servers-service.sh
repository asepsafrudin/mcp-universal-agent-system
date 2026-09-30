#!/bin/bash
# =============================================================================
# Install the modular MCP servers as systemd units (run this YOURSELF).
#
# This script needs root to write into /etc/systemd/system, which is outside the
# repository. It is intentionally NOT run by the agent: workspace rules forbid
# sudo inside /home/aseps/MCP, and this is the one step that legitimately belongs
# to the human operator.
#
# The unit files themselves are generated into the repo (no root required):
#     python3 scripts/generate_systemd_units.py
#
# Usage:
#     bash scripts/install-modular-servers-service.sh            # install + enable
#     bash scripts/install-modular-servers-service.sh --dry-run  # show the plan
# =============================================================================
set -euo pipefail

ROOT="/home/aseps/MCP"
SRC="$ROOT/infrastructure/systemd"
DEST="/etc/systemd/system"
TARGET="mcp-modular.target"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1

SERVICES=(
  mcp-core-server.service
  mcp-memory-server.service
  mcp-knowledge-server.service
  mcp-skills-server.service
  mcp-document-server.service
  mcp-bridge-server.service
  mcp-decision-server.service
  mcp-orchestrator-server.service
)

echo -e "${BLUE}Installing modular MCP systemd units${NC}"

# --- 1. Preconditions -------------------------------------------------------
missing=0
for unit in "${SERVICES[@]}" "$TARGET"; do
  if [[ ! -f "$SRC/$unit" ]]; then
    echo -e "${RED}  ✗ missing $SRC/$unit${NC}"
    missing=1
  fi
done
if [[ $missing -eq 1 ]]; then
  echo -e "${YELLOW}  Generate them first: python3 scripts/generate_systemd_units.py${NC}"
  exit 1
fi

# The units hardcode User=aseps and paths under $ROOT; verify ownership so a
# root-owned workspace is caught here rather than as a service failure later.
owner="$(stat -c '%U:%G' "$ROOT" 2>/dev/null || echo 'unknown')"
if [[ "$owner" != "aseps:aseps" ]]; then
  echo -e "${YELLOW}  ! $ROOT is owned by $owner (expected aseps:aseps)${NC}"
  echo -e "${YELLOW}    fix with: sudo chown -R aseps:aseps $ROOT${NC}"
fi

if [[ $DRY_RUN -eq 1 ]]; then
  echo -e "${BLUE}Dry run — would execute:${NC}"
  for unit in "${SERVICES[@]}" "$TARGET"; do
    echo "  sudo cp $SRC/$unit $DEST/$unit"
  done
  echo "  sudo systemctl daemon-reload"
  echo "  sudo systemctl enable ${SERVICES[*]} $TARGET"
  exit 0
fi

# --- 2. Install -------------------------------------------------------------
echo -e "${BLUE}  copying units to $DEST${NC}"
for unit in "${SERVICES[@]}" "$TARGET"; do
  sudo cp "$SRC/$unit" "$DEST/$unit"
  echo "    ✓ $unit"
done

echo -e "${BLUE}  reloading systemd${NC}"
sudo systemctl daemon-reload

# --- 3. Enable (not start — use systemctl start or the CLI for that) --------
echo -e "${BLUE}  enabling units${NC}"
sudo systemctl enable "${SERVICES[@]}" "$TARGET" >/dev/null
echo "    ✓ enabled at boot"

cat <<EOF

${GREEN}Installed.${NC}

Start everything:      sudo systemctl start $TARGET
Check status:          systemctl status mcp-decision-server.service
Follow one log:        journalctl -u mcp-orchestrator-server.service -f
Stop everything:       sudo systemctl stop $TARGET

Alternative (no systemd, no root):  make start / make status / make stop
Note: the process manager and systemd both write to the same ports — use one or
the other, not both.
EOF
