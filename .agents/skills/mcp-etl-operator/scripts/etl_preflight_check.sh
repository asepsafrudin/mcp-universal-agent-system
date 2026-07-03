#!/bin/bash
# ============================================
# ETL Preflight Check
# ============================================
# Memverifikasi semua prerequisites sebelum
# menjalankan pipeline ETL. Termasuk:
#   - Koneksi database PostgreSQL
#   - Ketersediaan Google API credentials
#   - Status terakhir sync run
#   - Virtual environment aktif
#
# Usage:
#   ./etl_preflight_check.sh
#
# Exit codes:
#   0 = semua OK, aman untuk menjalankan ETL
#   1 = ada masalah, JANGAN jalankan ETL
# ============================================

set -uo pipefail

# ── Konfigurasi ───────────────────────────────────────────────────
PG_HOST="${POSTGRES_SERVER:-localhost}"
PG_PORT="${POSTGRES_PORT:-5433}"
PG_DB="${POSTGRES_DB:-mcp_knowledge}"
PG_USER="${POSTGRES_USER:-mcp_user}"
PROJECT_ROOT="/home/aseps/MCP"
VENV_PATH="${PROJECT_ROOT}/.venv"

ERRORS=0
WARNINGS=0

echo "======================================"
echo "🔍 ETL Preflight Check"
echo "======================================"
echo "[*] Timestamp: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo ""

# ── 1. Cek Virtual Environment ───────────────────────────────────
echo "── 1. Python Virtual Environment ──"
if [ -d "$VENV_PATH" ]; then
    PYTHON_BIN="${VENV_PATH}/bin/python3"
    if [ -x "$PYTHON_BIN" ]; then
        PY_VERSION=$("$PYTHON_BIN" --version 2>&1)
        echo "   ✅ venv: $VENV_PATH ($PY_VERSION)"
    else
        echo "   ❌ venv ada tapi python3 tidak executable"
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "   ❌ Virtual environment tidak ditemukan: $VENV_PATH"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── 2. Cek konektivitas PostgreSQL ────────────────────────────────
echo "── 2. PostgreSQL Connectivity ──"
if psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -c "SELECT 1" &>/dev/null; then
    echo "   ✅ PostgreSQL: Connected ($PG_HOST:$PG_PORT/$PG_DB)"

    # Cek tabel-tabel ETL penting
    echo ""
    echo "   📊 Status Tabel ETL:"
    TABLES_QUERY="SELECT tablename, n_live_tup FROM pg_stat_user_tables WHERE tablename IN ('korespondensi_raw_pool', 'surat_masuk_puu_internal', 'korespondensi_sync_runs', 'surat_keluar_ula', 'arsip_puu') ORDER BY tablename;"
    TABLES_RESULT=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -t -A -F '|' -c "$TABLES_QUERY" 2>/dev/null)

    if [ -n "$TABLES_RESULT" ]; then
        printf "   %-35s %s\n" "TABEL" "ROWS"
        printf "   %-35s %s\n" "-----------------------------------" "--------"
        while IFS='|' read -r tbl rows; do
            printf "   %-35s %s\n" "$tbl" "$rows"
        done <<< "$TABLES_RESULT"
    else
        echo "   ⚠️  Tabel ETL belum tersedia (mungkin belum pernah dijalankan)"
        WARNINGS=$((WARNINGS + 1))
    fi
else
    echo "   ❌ PostgreSQL: TIDAK BISA TERHUBUNG ($PG_HOST:$PG_PORT)"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── 3. Cek Google API Credentials ────────────────────────────────
echo "── 3. Google API Credentials ──"

# Cek service account credentials
GOOGLE_CREDS="${GOOGLE_APPLICATION_CREDENTIALS:-}"
if [ -n "$GOOGLE_CREDS" ] && [ -f "$GOOGLE_CREDS" ]; then
    echo "   ✅ Service Account: $GOOGLE_CREDS"
elif [ -f "${PROJECT_ROOT}/credentials.json" ]; then
    echo "   ✅ Credentials file: ${PROJECT_ROOT}/credentials.json"
else
    echo "   ⚠️  GOOGLE_APPLICATION_CREDENTIALS tidak di-set atau file tidak ada"
    WARNINGS=$((WARNINGS + 1))
fi

# Cek OAuth tokens
if [ -n "${GOOGLE_REFRESH_TOKEN:-}" ]; then
    echo "   ✅ OAuth Refresh Token: tersedia"
else
    echo "   ⚠️  GOOGLE_REFRESH_TOKEN tidak di-set (diperlukan untuk beberapa pipeline)"
    WARNINGS=$((WARNINGS + 1))
fi
echo ""

# ── 4. Cek status sync terakhir ──────────────────────────────────
echo "── 4. Sync Run History ──"
SYNC_QUERY="SELECT started_at, ended_at, status, total_rows, new_rows, error_message FROM korespondensi_sync_runs ORDER BY started_at DESC LIMIT 3;"
SYNC_RESULT=$(psql -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -t -A -F '|' -c "$SYNC_QUERY" 2>/dev/null)

if [ -n "$SYNC_RESULT" ]; then
    echo "   3 sync runs terakhir:"
    while IFS='|' read -r started ended status total_rows new_rows err_msg; do
        STATUS_ICON="✅"
        if [ "$status" != "SUCCESS" ] && [ "$status" != "success" ]; then
            STATUS_ICON="❌"
        fi
        echo "   $STATUS_ICON $started | Rows: $total_rows (new: $new_rows) | $status"
        if [ -n "$err_msg" ] && [ "$err_msg" != "" ]; then
            echo "      Error: ${err_msg:0:80}"
        fi
    done <<< "$SYNC_RESULT"
else
    echo "   ⚠️  Tabel korespondensi_sync_runs tidak tersedia (belum pernah ETL)"
    WARNINGS=$((WARNINGS + 1))
fi
echo ""

# ── 5. Cek .env file ─────────────────────────────────────────────
echo "── 5. Environment File ──"
ENV_FILE="${PROJECT_ROOT}/.env"
if [ -f "$ENV_FILE" ]; then
    echo "   ✅ .env: $ENV_FILE"
    # Cek variabel kritis
    for VAR in POSTGRES_SERVER POSTGRES_PORT POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD; do
        if grep -q "^${VAR}=" "$ENV_FILE" 2>/dev/null; then
            echo "   ✅ $VAR: set"
        else
            echo "   ⚠️  $VAR: TIDAK DITEMUKAN di .env"
            WARNINGS=$((WARNINGS + 1))
        fi
    done
else
    echo "   ❌ .env file tidak ditemukan: $ENV_FILE"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── 6. Cek disk space ────────────────────────────────────────────
echo "── 6. Disk Space ──"
DISK_USAGE=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $5}' | sed 's/%//')
DISK_AVAIL=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $4}')
if [ "$DISK_USAGE" -lt 90 ]; then
    echo "   ✅ Disk usage: ${DISK_USAGE}% (tersedia: $DISK_AVAIL)"
else
    echo "   ❌ Disk usage KRITIS: ${DISK_USAGE}% (tersedia: $DISK_AVAIL)"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# ── Summary ───────────────────────────────────────────────────────
echo "======================================"
if [ "$ERRORS" -eq 0 ] && [ "$WARNINGS" -eq 0 ]; then
    echo "✅ Preflight Check: ALL CLEAR — Aman menjalankan ETL"
elif [ "$ERRORS" -eq 0 ]; then
    echo "⚠️  Preflight Check: $WARNINGS warning(s) — ETL dapat dijalankan dengan hati-hati"
else
    echo "❌ Preflight Check: $ERRORS error(s), $WARNINGS warning(s)"
    echo "   JANGAN jalankan ETL sampai error diperbaiki!"
fi
echo "======================================"

exit "$ERRORS"
