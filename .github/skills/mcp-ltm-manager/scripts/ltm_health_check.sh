#!/bin/bash
# ============================================
# LTM Health Check
# ============================================
# Memeriksa kesehatan sistem Long Term Memory:
#   - Konektivitas PostgreSQL
#   - Jumlah record per namespace
#   - Status sinkronisasi terakhir
#   - Ketersediaan Ollama embedding service
#
# Usage:
#   ./ltm_health_check.sh
#
# Exit codes:
#   0 = semua OK
#   1 = ada masalah
# ============================================

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"

# ── Muat kredensial resmi (tanpa hardcode secret) ─────────────────
# Skrip ini dipanggil dari scripts/ops/mcp_health_check.sh yang tidak selalu
# mengekspor POSTGRES_PASSWORD. Tanpa password, `psql` gagal autentikasi dan
# laporan menjadi false-negative ("TIDAK BISA TERHUBUNG" padahal server sehat).
ENV_LOADER="$REPO_ROOT/scripts/load_env.py"
if [ -f "$ENV_LOADER" ]; then
    ENV_PYTHON="$REPO_ROOT/.venv/bin/python"
    [ -x "$ENV_PYTHON" ] || ENV_PYTHON="python3"
    eval "$("$ENV_PYTHON" - "$REPO_ROOT" 2>/dev/null <<'PY'
import os
import shlex
import sys

root = sys.argv[1]
sys.path.insert(0, root)
try:
    from scripts.load_env import load_env

    load_env(verbose=False)
except Exception:
    pass

for key in (
    "POSTGRES_HOST",
    "POSTGRES_SERVER",
    "POSTGRES_PORT",
    "POSTGRES_DB",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "OLLAMA_URL",
):
    value = os.environ.get(key)
    if value:
        print(f"export {key}={shlex.quote(value)}")
PY
)"
fi

# ── Konfigurasi (dari environment atau default) ───────────────────
PG_HOST="${POSTGRES_HOST:-${POSTGRES_SERVER:-localhost}}"
PG_PORT="${POSTGRES_PORT:-5433}"
PG_DB="${POSTGRES_DB:-mcp_knowledge}"
PG_USER="${POSTGRES_USER:-mcp_user}"
OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"

# Psql non-interaktif: password berasal dari loader, beri timeout pendek.
export PGPASSWORD="${POSTGRES_PASSWORD:-${PGPASSWORD:-}}"
export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-5}"

ERRORS=0

echo "======================================"
echo "🧠 LTM Health Check"
echo "======================================"
echo "[*] Timestamp: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo ""

# ── 1. Cek konektivitas PostgreSQL ────────────────────────────────
echo "── 1. PostgreSQL Connectivity ──"
if psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -c "SELECT 1" &>/dev/null; then
    echo "   ✅ PostgreSQL: Connected ($PG_HOST:$PG_PORT/$PG_DB)"
else
    echo "   ❌ PostgreSQL: TIDAK BISA TERHUBUNG"
    echo "      Host: $PG_HOST:$PG_PORT"
    echo "      DB: $PG_DB"
    echo "      User: $PG_USER"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── 2. Cek jumlah record per namespace ────────────────────────────
echo "── 2. Memory Records per Namespace ──"
NAMESPACE_QUERY="SELECT namespace, COUNT(*) as total FROM memories GROUP BY namespace ORDER BY total DESC LIMIT 20;"
RESULT=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -t -A -F '|' -c "$NAMESPACE_QUERY" 2>/dev/null)

if [ -n "$RESULT" ]; then
    printf "   %-30s %s\n" "NAMESPACE" "RECORDS"
    printf "   %-30s %s\n" "------------------------------" "-------"
    while IFS='|' read -r ns count; do
        printf "   %-30s %s\n" "$ns" "$count"
    done <<< "$RESULT"
else
    # Bedakan tabel kosong (bukan kegagalan) dari tabel yang tidak ada.
    MEMORIES_EXISTS=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" \
        -t -A -c "SELECT to_regclass('public.memories') IS NOT NULL;" 2>/dev/null)
    if [ "$MEMORIES_EXISTS" = "t" ]; then
        echo "   ⚠️  Tabel 'memories' tersedia namun belum berisi memori (0 baris)"
    else
        echo "   ❌ Tabel 'memories' tidak ditemukan di $PG_DB"
        ERRORS=$((ERRORS + 1))
    fi
fi
echo ""

# ── 3. Cek tabel ltm_memory (sync status) ────────────────────────
echo "── 3. LTM Sync Status ──"
SYNC_QUERY="SELECT session_id, project, status, updated_at FROM ltm_memory ORDER BY updated_at DESC LIMIT 5;"
SYNC_RESULT=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -t -A -F '|' -c "$SYNC_QUERY" 2>/dev/null)

if [ -n "$SYNC_RESULT" ]; then
    printf "   %-35s %-20s %-10s %s\n" "SESSION" "PROJECT" "STATUS" "UPDATED"
    printf "   %-35s %-20s %-10s %s\n" "-----------------------------------" "--------------------" "----------" "-------------------"
    while IFS='|' read -r sid proj stat updated; do
        printf "   %-35s %-20s %-10s %s\n" "${sid:0:35}" "${proj:0:20}" "$stat" "${updated:0:19}"
    done <<< "$SYNC_RESULT"
else
    echo "   ⚠️  Tabel ltm_memory kosong atau belum ada"
fi
echo ""

# ── 4. Cek knowledge_documents (RAG) ─────────────────────────────
echo "── 4. Knowledge/RAG Documents ──"
KB_QUERY="SELECT namespace, COUNT(*) as total FROM knowledge_documents GROUP BY namespace ORDER BY total DESC LIMIT 10;"
KB_RESULT=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -t -A -F '|' -c "$KB_QUERY" 2>/dev/null)

if [ -n "$KB_RESULT" ]; then
    printf "   %-30s %s\n" "NAMESPACE" "DOCUMENTS"
    printf "   %-30s %s\n" "------------------------------" "---------"
    while IFS='|' read -r ns count; do
        printf "   %-30s %s\n" "$ns" "$count"
    done <<< "$KB_RESULT"
else
    echo "   ⚠️  Tabel knowledge_documents kosong atau belum ada"
fi
echo ""

# ── 5. Cek Ollama Embedding Service ──────────────────────────────
echo "── 5. Embedding Service (Ollama) ──"
if curl -s --max-time 5 "$OLLAMA_URL/api/tags" &>/dev/null; then
    MODELS=$(curl -s "$OLLAMA_URL/api/tags" | grep -o '"name":"[^"]*"' | sed 's/"name":"//;s/"//' | tr '\n' ', ' | sed 's/,$//')
    echo "   ✅ Ollama: Running ($OLLAMA_URL)"
    echo "   📦 Models: $MODELS"
else
    echo "   ❌ Ollama: TIDAK TERSEDIA ($OLLAMA_URL)"
    echo "      Jalankan: ollama serve"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── 6. Cek file LTM lokal ────────────────────────────────────────
echo "── 6. Local LTM File ──"
LTM_FILE="$REPO_ROOT/.ltm_memory.json"
if [ -f "$LTM_FILE" ]; then
    LTM_SIZE=$(stat --printf="%s" "$LTM_FILE" 2>/dev/null || echo "?")
    LTM_MODIFIED=$(stat --printf="%y" "$LTM_FILE" 2>/dev/null | cut -d'.' -f1 || echo "?")
    echo "   ✅ File: $LTM_FILE"
    echo "   📏 Size: ${LTM_SIZE} bytes"
    echo "   📅 Modified: $LTM_MODIFIED"
else
    echo "   ⚠️  File LTM lokal tidak ditemukan: $LTM_FILE"
fi
echo ""

# ── Summary ───────────────────────────────────────────────────────
echo "======================================"
if [ "$ERRORS" -eq 0 ]; then
    echo "✅ LTM Health Check: ALL OK"
else
    echo "⚠️  LTM Health Check: $ERRORS issue(s) ditemukan"
fi
echo "======================================"

exit "$ERRORS"
