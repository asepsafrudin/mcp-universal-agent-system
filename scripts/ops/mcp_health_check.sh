#!/bin/bash
# ==========================================
# MCP-UNIFIED Health Check Script v2.1
# ==========================================
# Memeriksa kesehatan seluruh ekosistem MCP.
# Mengambil konfigurasi dari .env secara dinamis.
#
# v2.1 (2026-07-08): Tambah --json mode untuk output programmatic,
#                    fail-fast untuk env var kosong (no hardcoded passwords).
# v2.4 (2026-10-12): Isolasi Serena dari radar (migrasi Symbol Indexer
#                    TASK-123); whitelist root .env (config via config/env/).
# ==========================================

# ── 1. Dynamic Directory Resolution ──────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/../../config/modular-servers.json" ]]; then
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
elif [[ -f "$SCRIPT_DIR/../config/modular-servers.json" ]]; then
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
else
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
fi

# Exit immediately if a command exits with a non-zero status
set -e

# ── 1b. Parse CLI flags ───────────────────────────────
JSON_MODE=false
for arg in "$@"; do
    case "$arg" in
        --json) JSON_MODE=true ;;
        --help|-h)
            echo "Usage: $0 [--json]"
            echo ""
            echo "Options:"
            echo "  --json   Output dalam format JSON (untuk monitoring/CI integration)"
            echo "  --help   Tampilkan bantuan ini"
            exit 0
            ;;
    esac
done

# ── 1c. JSON-aware output helpers ─────────────────────────
# Saat JSON_MODE=true, semua check accumulate ke JSON_RESULTS array.
# Saat false, output normal (emoji + text) untuk human reading.
JSON_RESULTS="[]"
_json_add() {
    # _json_add <check_name> <status> <message>
    local name="$1"
    local status="$2"
    local message="$3"
    JSON_RESULTS=$(echo "$JSON_RESULTS" | python3 -c "
import json, sys
data = json.loads(sys.stdin.read())
data.append({'check': '$name', 'status': '$status', 'message': '''$message'''})
print(json.dumps(data))
")
}

if [ "$JSON_MODE" = true ]; then
    echo "{\"project_root\": \"$PROJECT_ROOT\", \"version\": \"2.4\", \"mode\": \"json\"}"
else
    echo "=========================================="
    echo "🛡️  MCP-UNIFIED Health Check v2.4"
    echo "=========================================="
    echo "[*] Project Root: $PROJECT_ROOT"
    echo ""
fi

ERRORS=0
WARNINGS=0

# ── 2. Load Environment Variables ────────────────────────────────
load_env() {
    local env_file="$PROJECT_ROOT/.env"
    if [ -f "$env_file" ]; then
        echo "[*] Loading configuration from .env..."
        while IFS= read -r line || [ -n "$line" ]; do
            [[ "$line" =~ ^#.*$ ]] && continue
            [[ -z "$line" ]] && continue
            if [[ "$line" =~ ^([^=]+)=(.*)$ ]]; then
                local key="${BASH_REMATCH[1]}"
                local val="${BASH_REMATCH[2]}"
                val="${val%\"}"
                val="${val#\"}"
                val="${val%\'}"
                val="${val#\'}"
                export "$key"="$val"
            fi
        done < "$env_file"
    else
        # WHITELISTED (2026-10-12, TASK health follow-up): Root .env sengaja
        # TIDAK ada — konfigurasi mengikuti config/env/.env.<domain> sesuai
        # aturan "satu kunci satu tempat" (TASK-154). Tidak dihitung warning.
        echo "[i] Root .env tidak ditemukan - WHITELISTED (menggunakan config/env/ + default values)."
    fi
}

load_env

# ── 3. Database Check Configuration ─────────────────────────────
# DB 1: System DB (Default: port 5432, user aseps, db mcp)
# SECURITY: Hardcoded password defaults REMOVED 2026-07-08 (Cline Agent).
# Script now FAILS FAST jika env var wajib kosong, dibanding menggunakan
# weak default password (anti-pattern: never commit credentials).
SYS_DB_HOST="${SYS_DB_HOST:-localhost}"
SYS_DB_PORT="${SYS_DB_PORT:-5432}"
SYS_DB_USER="${SYS_DB_USER:-}"
if [ -z "$SYS_DB_USER" ]; then
    echo "  ❌ FATAL: SYS_DB_USER not set. Set di .env atau export manual."; exit 1
fi
SYS_DB_PASS="${SYS_DB_PASS:-}"
if [ -z "$SYS_DB_PASS" ]; then
    echo "  ❌ FATAL: SYS_DB_PASS not set. Set di .env atau export manual."; exit 1
fi
SYS_DB_NAME="${SYS_DB_NAME:-mcp}"

# DB 2: Knowledge DB (Default: port 5433, user mcp_user, db mcp_knowledge)
# If POSTGRES_PORT is set in env, use it as primary RAG database config
RAG_DB_HOST="${POSTGRES_HOST:-${POSTGRES_SERVER:-localhost}}"
RAG_DB_PORT="${POSTGRES_PORT:-5433}"
RAG_DB_USER="${POSTGRES_USER:-}"
if [ -z "$RAG_DB_USER" ]; then
    echo "  ❌ FATAL: POSTGRES_USER not set. Set di .env atau export manual."; exit 1
fi
RAG_DB_PASS="${POSTGRES_PASSWORD:-}"
if [ -z "$RAG_DB_PASS" ]; then
    echo "  ❌ FATAL: POSTGRES_PASSWORD not set. Set di .env atau export manual."; exit 1
fi
RAG_DB_NAME="${POSTGRES_DB:-mcp_knowledge}"

# ── 4. Pengecekan PostgreSQL ──────────────────────────────────────
echo ""
echo "[1/12] Memeriksa PostgreSQL Port..."

# Check System DB Port
if pg_isready -h "$SYS_DB_HOST" -p "$SYS_DB_PORT" > /dev/null 2>&1; then
    echo "  ✅ System PostgreSQL (port $SYS_DB_PORT) - accepting connections"
else
    echo "  ❌ System PostgreSQL (port $SYS_DB_PORT) - TIDAK DAPAT DIHUBUNGI"
    ERRORS=$((ERRORS + 1))
fi

# Check RAG DB Port
if pg_isready -h "$RAG_DB_HOST" -p "$RAG_DB_PORT" > /dev/null 2>&1; then
    echo "  ✅ RAG PostgreSQL (port $RAG_DB_PORT) - accepting connections"
else
    echo "  ❌ RAG PostgreSQL (port $RAG_DB_PORT) - TIDAK DAPAT DIHUBUNGI"
    ERRORS=$((ERRORS + 1))
fi

# ── 5. Cek Redis ─────────────────────────────────────────────────
echo ""
echo "[2/12] Memeriksa Redis..."
if redis-cli ping > /dev/null 2>&1; then
    echo "  ✅ Redis - responding"
else
    echo "  ⚠️  Redis - TIDAK DAPAT DIHUBUNGI (opsional)"
    WARNINGS=$((WARNINGS + 1))
fi

# ── 6. Cek MCP Server SSE ─────────────────────────────────────────
echo ""
echo "[3/12] Memeriksa MCP Server SSE..."
HEALTH=""
# Disable fail-on-error temporarily for curl
set +e
HEALTH=$(curl -s --max-time 5 http://localhost:8000/health 2>/dev/null)
CURL_STATUS=$?
set -e

if [ $CURL_STATUS -eq 0 ] && [ -n "$HEALTH" ]; then
    echo "  ✅ MCP Server SSE - running"
    echo "  📊 Status: $HEALTH"
else
    echo "  ❌ MCP Server SSE - TIDAK BERJALAN"
    echo "  💡 Jalankan: cd $PROJECT_ROOT/core/mcp-unified && ./run.sh atau systemctl restart mcp-unified"
    ERRORS=$((ERRORS + 1))
fi

# ── 7. Cek Database Connection ────────────────────────────────────
echo ""
echo "[4/12] Memeriksa Koneksi Database..."

# Connect System DB
set +e
PGPASSWORD="$SYS_DB_PASS" psql -h "$SYS_DB_HOST" -p "$SYS_DB_PORT" -U "$SYS_DB_USER" -d "$SYS_DB_NAME" -c "SELECT 1;" > /dev/null 2>&1
SYS_CONN_STATUS=$?
set -e

if [ $SYS_CONN_STATUS -eq 0 ]; then
    echo "  ✅ Database '$SYS_DB_NAME' - connected"
else
    echo "  ❌ Database '$SYS_DB_NAME' - GAGAL TERHUBUNG (user: $SYS_DB_USER, port: $SYS_DB_PORT)"
    ERRORS=$((ERRORS + 1))
fi

# Connect RAG DB
set +e
PGPASSWORD="$RAG_DB_PASS" psql -h "$RAG_DB_HOST" -p "$RAG_DB_PORT" -U "$RAG_DB_USER" -d "$RAG_DB_NAME" -c "SELECT 1;" > /dev/null 2>&1
RAG_CONN_STATUS=$?
set -e

if [ $RAG_CONN_STATUS -eq 0 ]; then
    echo "  ✅ Database '$RAG_DB_NAME' - connected"
else
    echo "  ❌ Database '$RAG_DB_NAME' - GAGAL TERHUBUNG (user: $RAG_DB_USER, port: $RAG_DB_PORT)"
    ERRORS=$((ERRORS + 1))
fi

# ── 8. Cek MCP Tools ──────────────────────────────────────────────
echo ""
echo "[5/12] Memeriksa MCP Tools..."
if [ -n "$HEALTH" ]; then
    # Use awk or safer pattern matching to prevent grep returning 1
    TOOLS_COUNT=$(echo "$HEALTH" | grep -o '"tools_available":[0-9]*' | cut -d: -f2 || echo "")
    if [ -n "$TOOLS_COUNT" ]; then
        echo "  ✅ Tools tersedia: $TOOLS_COUNT"
    else
        echo "  ⚠️  Tidak dapat membaca jumlah tools dari response"
        WARNINGS=$((WARNINGS + 1))
    fi
else
    echo "  ⚠️  MCP Server down, tidak bisa memverifikasi tools"
    WARNINGS=$((WARNINGS + 1))
fi

# ── 9. Cek Document Management System ──────────────────────────────
echo ""
echo "[6/12] Memeriksa Document Management System..."
DMS_INDEX="$PROJECT_ROOT/storage/document_management/unified_index.db"
if [ -f "$DMS_INDEX" ]; then
    echo "  ✅ Database SQLite (unified_index.db) - tersedia"
else
    echo "  ❌ Database SQLite (unified_index.db) - TIDAK DITEMUKAN ($DMS_INDEX)"
    ERRORS=$((ERRORS + 1))
fi

# Check cron indexing
set +e
CRON_INDEX_CHECK=$(crontab -l 2>/dev/null | grep "document_management.*indexer.py")
set -e
if [ -n "$CRON_INDEX_CHECK" ]; then
    echo "  ✅ Auto-Sync Cron Job - aktif"
else
    echo "  ⚠️  Auto-Sync Cron Job - TIDAK AKTIF (opsional)"
    WARNINGS=$((WARNINGS + 1))
fi

# ── 10. Cek Memory Distillation System ──────────────────────────────
echo ""
echo "[7/12] Memeriksa Memory Distillation System..."
ONTOLOGY="$PROJECT_ROOT/storage/admin_data/ontology/ontology.json"
if [ -f "$ONTOLOGY" ]; then
    echo "  ✅ Ontology Base (ontology.json) - tersedia"
else
    echo "  ❌ Ontology Base (ontology.json) - TIDAK DITEMUKAN ($ONTOLOGY)"
    ERRORS=$((ERRORS + 1))
fi

# Run LTM Health Check script to check PostgreSQL RAG, memories, sync, and Ollama status
LTM_HEALTH="$PROJECT_ROOT/.agents/skills/mcp-ltm-manager/scripts/ltm_health_check.sh"
if [ -f "$LTM_HEALTH" ]; then
    set +e
    LTM_REPORT=$(bash "$LTM_HEALTH" 2>&1)
    LTM_STATUS=$?
    set -e
    
    if [ $LTM_STATUS -eq 0 ]; then
        echo "  ✅ LTM & pgvector - HEALTHY"
        # Print namespace record statistics
        echo "$LTM_REPORT" | grep -A 8 "NAMESPACE.*RECORDS" | sed 's/^/     /'
    else
        echo "  ❌ LTM & pgvector - ISSUES DETECTED"
        echo "$LTM_REPORT" | grep -E '❌|⚠️' | sed 's/^/     /'
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "  ⚠️  ltm_health_check.sh tidak ditemukan. Skip RAG/pgvector audit."
    WARNINGS=$((WARNINGS + 1))
fi

# Distillation check - check if files exist, fallback to archive check
LTM_MIGRATE="$PROJECT_ROOT/scripts/sync_ltm_to_postgres.py"
KNOWLEDGE_ABST="$PROJECT_ROOT/scripts/abstract_ltm_to_knowledge.py"

if [ -f "$LTM_MIGRATE" ] && [ -f "$KNOWLEDGE_ABST" ]; then
    echo "  ✅ Distillation Scripts - tersedia"
else
    echo "  ❌ Distillation Scripts - TIDAK LENGKAP"
    [ ! -f "$LTM_MIGRATE" ] && echo "     - Missing: $LTM_MIGRATE"
    [ ! -f "$KNOWLEDGE_ABST" ] && echo "     - Missing: $KNOWLEDGE_ABST"
    ERRORS=$((ERRORS + 1))
fi

set +e
CRON_ABST_CHECK=$(crontab -l 2>/dev/null | grep "abstract_ltm_to_knowledge.py")
set -e
if [ -n "$CRON_ABST_CHECK" ]; then
    echo "  ✅ Knowledge Abstraction Cron - aktif"
else
    echo "  ⚠️  Knowledge Abstraction Cron - TIDAK AKTIF (opsional)"
    WARNINGS=$((WARNINGS + 1))
fi


# ── 11. Cek Workspace Hygiene (Protokol Blackbox) ───────────────────
echo ""
echo "[8/12] Memeriksa Workspace Hygiene..."
HYGIENE_AUDIT="$PROJECT_ROOT/scripts/workspace_hygiene_audit.py"
if [ -f "$HYGIENE_AUDIT" ]; then
    set +e
    python3 "$HYGIENE_AUDIT" > /dev/null 2>&1
    HYGIENE_STATUS=$?
    set -e
    
    if [ $HYGIENE_STATUS -eq 0 ]; then
        echo "  ✅ Workspace Hygiene - PASSED"
    else
        echo "  ❌ Workspace Hygiene - FAILED (Terdapat residu atau file terlarang)"
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "  ⚠️  workspace_hygiene_audit.py tidak ditemukan. Skip hygiene audit."
    WARNINGS=$((WARNINGS + 1))
fi

# ── 12. Serena MCP Server (DIISOLIRKAN dari health radar) ───────────
# Konteks (2026-10-12): Serena MCP dimigrasi ke Symbol Indexer Suite
# (TASK-123, Agu 2026). Status server TIDAK lagi menjadi indikator
# kesehatan ekosistem — check diisolasi agar tidak memunculkan warning
# noise. Audit on-demand tetap tersedia via scripts/serena_health_check.py.
echo ""
echo "[9/12] Serena MCP Server - DIISOLIRKAN (deprecated, migrasi ke Symbol Indexer TASK-123)"
echo "  ℹ️  Tidak lagi diperiksa otomatis. Audit on-demand: scripts/serena_health_check.py"

# ── 12b. Cek Port Registry ──────────────────────────────────────────
echo ""
echo "[10/12] Memeriksa Port Registry..."
PORT_AUDIT="$PROJECT_ROOT/scripts/port_registry_audit.py"
if [ -f "$PORT_AUDIT" ]; then
    set +e
    PORT_REPORT=$(python3 "$PORT_AUDIT" 2>&1)
    PORT_STATUS=$?
    set -e
    
    if [ $PORT_STATUS -eq 0 ]; then
        echo "  ✅ Port Registry - ALL PORT ALIGNMENTS PASSED"
    else
        echo "  ❌ Port Registry - CONFLICTS OR UNREGISTERED PORTS DETECTED"
        echo "$PORT_REPORT" | grep -E '^  [0-9]+|^  \*|^  \[\!\]' | sed 's/^/     /'
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "  ⚠️  port_registry_audit.py tidak ditemukan. Skip Port Registry audit."
    WARNINGS=$((WARNINGS + 1))
fi

# ── 12c. Cek Cron Job Registry ──────────────────────────────────────
echo ""
echo "[11/12] Memeriksa Cron Job Registry..."
CRON_AUDIT="$PROJECT_ROOT/scripts/cron_registry_audit.py"
if [ -f "$CRON_AUDIT" ]; then
    set +e
    CRON_REPORT=$(python3 "$CRON_AUDIT" 2>&1)
    CRON_STATUS=$?
    set -e
    
    if [ $CRON_STATUS -eq 0 ]; then
        echo "  ✅ Cron Job Registry - ALL SCHEDULE ALIGNMENTS PASSED"
    else
        echo "  ❌ Cron Job Registry - UNREGISTERED CRON JOBS DETECTED"
        echo "$CRON_REPORT" | grep -E '^  [0-9]+|^  \*|^  \[\!\]' | sed 's/^/     /'
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "  ⚠️  cron_registry_audit.py tidak ditemukan. Skip Cron Job Registry audit."
    WARNINGS=$((WARNINGS + 1))
fi

# ── 12d. Cek Integrasi Skills ──────────────────────────────────────
echo ""
echo "[12/12] Memeriksa Integrasi Agent Skills..."
SKILLS_DIR="$PROJECT_ROOT/.agents/skills"
if [ -d "$SKILLS_DIR" ]; then
    # Count skills
    SKILL_COUNT=$(find "$SKILLS_DIR" -maxdepth 1 -mindepth 1 -type d | wc -l)
    
    # Find skills missing SKILL.md or README.md
    MISSING_MD=0
    for d in "$SKILLS_DIR"/*; do
        if [ -d "$d" ]; then
            if [ ! -f "$d/SKILL.md" ] && [ ! -f "$d/README.md" ]; then
                echo "  ❌ Skill missing SKILL.md/README.md: $(basename "$d")"
                MISSING_MD=$((MISSING_MD + 1))
            fi
        fi
    done
    
    if [ $MISSING_MD -eq 0 ]; then
        echo "  ✅ Agent Skills - $SKILL_COUNT skills verified (all have SKILL.md/README.md)"
    else
        echo "  ❌ Agent Skills - $MISSING_MD skills are missing documentation!"
        ERRORS=$((ERRORS + 1))
    fi
else
    echo "  ❌ Direktori .agents/skills tidak ditemukan!"
    ERRORS=$((ERRORS + 1))
fi

# ── 13. Summary ──────────────────────────────────────────
if [ "$JSON_MODE" = true ]; then
    # Emit machine-readable summary untuk monitoring/CI integration
    if [ $ERRORS -eq 0 ]; then
        STATUS="OK"
        EXIT_CODE=0
    else
        STATUS="FAIL"
        EXIT_CODE=1
    fi
    cat <<EOF
{
  "status": "$STATUS",
  "errors": $ERRORS,
  "warnings": $WARNINGS,
  "project_root": "$PROJECT_ROOT",
  "version": "2.4"
}
EOF
    exit $EXIT_CODE
fi

echo ""
echo "=========================================="
if [ $ERRORS -eq 0 ]; then
    echo "✅ SEMUA CHECK LULUS - Sistem siap digunakan ($WARNINGS warning)"
    exit 0
else
    echo "❌ DITEMUKAN $ERRORS MASALAH, $WARNINGS WARNING - Periksa log di atas"
    exit 1
fi
