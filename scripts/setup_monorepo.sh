#!/usr/bin/env bash
# =============================================================================
# TASK-068: Cross-repo monorepo setup script
# Setup / verifikasi struktur Hub + Submodules MCP Unified
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

GREEN='\033[0;32m'; BLUE='\033[0;34m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${BLUE}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
err()   { echo -e "${RED}[ERROR]${NC} $*"; }

echo "=============================================="
echo " MCP Unified Monorepo Setup (TASK-068)"
echo " Root: $ROOT"
echo "=============================================="
echo

info "1. Cek hub repository..."
if [ -d "$ROOT/.git" ]; then
  BRANCH=$(git -C "$ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "?")
  REMOTE=$(git -C "$ROOT" remote get-url origin 2>/dev/null || echo "(no remote)")
  ok "Hub: branch=$BRANCH remote=$REMOTE"
else
  err "Bukan git repository: $ROOT"
  exit 1
fi

info "2. Cek submodules (.gitmodules)..."
if [ ! -f "$ROOT/.gitmodules" ]; then
  err ".gitmodules tidak ditemukan"
  exit 1
fi
cat "$ROOT/.gitmodules"
echo

info "3. git submodule update --init --recursive..."
git -C "$ROOT" submodule update --init --recursive
ok "Submodules di-init"

info "4. Verifikasi path fisik submodule & services..."
ALL_OK=1
for path in core deployments services/ai-orchestrator services/whatsapp-bot-ai apps/bot apps/scheduler scripts docs; do
  if [ -e "$ROOT/$path" ]; then
    ok "  $path"
  else
    warn "  MISSING: $path"
    ALL_OK=0
  fi
done

info "5. Cek symlink root..."
for link in mcp-unified shared; do
  if [ -L "$ROOT/$link" ]; then
    TARGET=$(readlink "$ROOT/$link")
    ok "  $link -> $TARGET"
  elif [ -d "$ROOT/$link" ]; then
    warn "  $link adalah directory (bukan symlink)"
  else
    warn "  $link tidak ada di root"
  fi
done

info "6. Cek Python venv terpusat..."
if [ -x "$ROOT/.venv/bin/python" ]; then
  PYVER=$("$ROOT/.venv/bin/python" --version 2>&1)
  ok "  .venv: $PYVER"
else
  warn "  .venv tidak ditemukan. Buat: python3 -m venv .venv"
fi

info "7. Cek env files..."
for envf in .env config/env/.env.ai; do
  if [ -f "$ROOT/$envf" ]; then
    ok "  $envf ada"
  else
    warn "  $envf tidak ada"
  fi
done

info "8. Cek service status (best-effort)..."
for svc in mcp-ai-orchestrator; do
  if systemctl is-active --quiet "$svc" 2>/dev/null; then
    ok "  $svc: active"
  else
    warn "  $svc: not active / not installed"
  fi
done

info "9. Cek PostgreSQL mcp_knowledge (port 5433)..."
if command -v psql >/dev/null 2>&1; then
  if PGPASSWORD=${PG_PASSWORD:-${POSTGRES_PASSWORD}} psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c "SELECT 1" >/dev/null 2>&1; then
    ok "  PostgreSQL mcp_knowledge: connected"
  else
    warn "  PostgreSQL mcp_knowledge: tidak bisa connect"
  fi
else
  warn "  psql tidak terinstall"
fi

info "10. Cek Ollama embedding..."
if curl -sf http://localhost:11434/api/tags >/dev/null 2>&1; then
  ok "  Ollama: running di :11434"
else
  warn "  Ollama: tidak merespons di :11434"
fi

echo
echo "=============================================="
if [ "$ALL_OK" -eq 1 ]; then
  ok "Setup monorepo SELESAI — struktur utama OK"
else
  warn "Setup monorepo SELESAI dengan peringatan"
fi
echo
echo "Perintah berguna:"
echo "  bash scripts/manage_repos.sh status"
echo "  bash scripts/manage_repos.sh pull"
echo "  bash scripts/ops/mcp_health_check.sh"
echo "  sudo systemctl restart mcp-ai-orchestrator"
echo "=============================================="
