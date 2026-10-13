#!/usr/bin/env bash
# smoke_test_clean_venv.sh — Smoke test instalasi bersih di venv sementara (TASK-173 / 173-C).
#
# Membuktikan dependensi yang tercatat di requirements dapat direproduksi di lingkungan
# baru, TANPA menyentuh .venv utama dan TANPA sudo. Venv sementara dibuat di TMPDIR
# dan selalu dibersihkan (trap EXIT).
#
# Usage:
#   bash scripts/smoke_test_clean_venv.sh [agentic|full]
#     agentic (default) : requirements-ci.txt + pin framework agentic (smolagents/langgraph/langchain)
#     full              : core/mcp-unified/requirements.txt (berat: torch/doctr; butuh waktu & jaringan)
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
PROFILE="${1:-agentic}"

VENV_DIR="$(mktemp -d "${TMPDIR:-/tmp}/mcp-smoke-venv.XXXXXX")"
PY="$VENV_DIR/bin/python"
cleanup() { rm -rf "$VENV_DIR"; }
trap cleanup EXIT

echo "[smoke] profil=$PROFILE venv=$VENV_DIR"
python3 -m venv "$VENV_DIR"
"$PY" -m pip install --quiet --upgrade pip

case "$PROFILE" in
  agentic)
    "$PY" -m pip install --quiet -r "$REPO_ROOT/requirements-ci.txt"
    "$PY" -m pip install --quiet \
      "smolagents==1.26.0" "langgraph==1.2.9" "langchain==1.3.11" \
      "langchain-core==1.5.2" "langchain-openai==1.3.4"
    ;;
  full)
    "$PY" -m pip install --quiet -r "$REPO_ROOT/core/mcp-unified/requirements.txt"
    ;;
  *)
    echo "[smoke] profil tidak dikenal: $PROFILE (agentic|full)" >&2
    exit 2
    ;;
esac

echo "[smoke] versi terpasang:"
"$PY" - <<'PY'
import importlib.metadata as m
for p in ("smolagents", "langgraph", "langchain", "langchain-core", "langchain-openai"):
    try:
        print(f"  {p}=={m.version(p)}")
    except Exception as e:  # noqa: BLE001
        print(f"  {p}: TIDAK terpasang ({e})")
PY

echo "[smoke] import check:"
"$PY" - <<'PY'
import smolagents  # noqa: F401
import langgraph  # noqa: F401
import langchain  # noqa: F401
import langchain_core  # noqa: F401
import langchain_openai  # noqa: F401
print("  imports OK")
PY

echo "[smoke] SELESAI — profil=$PROFILE bersih (venv sementara dibersihkan)."
