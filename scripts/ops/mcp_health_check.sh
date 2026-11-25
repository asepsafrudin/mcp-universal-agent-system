#!/bin/bash
# ==========================================
# MCP-UNIFIED Health Check Script v2.5
# ==========================================
# Memeriksa kesehatan seluruh ekosistem MCP.
# Mengambil konfigurasi dari .env secara dinamis.
#
# v2.1 (2026-07-08): Tambah --json mode untuk output programmatic,
#                    fail-fast untuk env var kosong (no hardcoded passwords).
# v2.4 (2026-10-12): Isolasi Serena dari radar (migrasi Symbol Indexer
#                    TASK-123); whitelist root .env (config via config/env/).
# v2.5 (2026-11-25): Fase 3 — konfigurasi dimuat via loader resmi
#                    (scripts/load_env.py, tanpa mencetak secret); kredensial
#                    DB yang tidak tersedia menjadi SKIP eksplisit, bukan
#                    menghentikan skrip; tambah probe /health/live dan
#                    /health/ready untuk semua server di manifest.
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
    echo "{\"project_root\": \"$PROJECT_ROOT\", \"version\": \"2.5\", \"mode\": \"json\"}"
else
    echo "=========================================="
    echo "🛡️  MCP-UNIFIED Health Check v2.5"
    echo "=========================================="
    echo "[*] Project Root: $PROJECT_ROOT"
    echo ""
fi

ERRORS=0
WARNINGS=0

# ── 2. Load Environment Variables ────────────────────────────────
# Sumber konfigurasi resmi: config/env/ melalui scripts/load_env.py (loader
# hierarkis yang juga dipakai server). Nilai kredensial dialirkan lewat pipe
# NUL-delimited lalu di-export; TIDAK dicetak ke log dan TIDAK ditulis ke
# berkas sementara.
PYTHON_BIN="${PYTHON_BIN:-python3}"
ENV_LOADER="$PROJECT_ROOT/scripts/load_env.py"
ENV_KEYS="SYS_DB_HOST SYS_DB_PORT SYS_DB_USER SYS_DB_PASS SYS_DB_NAME \
POSTGRES_HOST POSTGRES_SERVER POSTGRES_PORT POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB"

load_env() {
    if [ ! -f "$ENV_LOADER" ]; then
        echo "  ⚠️  Loader resmi tidak ditemukan ($ENV_LOADER); memakai environment proses apa adanya."
        return 0
    fi

    echo "[*] Memuat konfigurasi via loader resmi (config/env/ + root .env bila ada)..."

    local loaded=0
    while IFS= read -r -d '' kv; do
        export "$kv"
        loaded=$((loaded + 1))
    done < <("$PYTHON_BIN" - "$PROJECT_ROOT" "$ENV_KEYS" <<'PY'
import os
import sys

root, keys = sys.argv[1], sys.argv[2].split()
sys.path.insert(0, root)

try:
    from scripts.load_env import load_env as _load_env
except Exception as exc:  # noqa: BLE001
    print(f"[load_env] loader resmi gagal diimpor: {exc}", file=sys.stderr)
    raise SystemExit(0)

_load_env(load_root_dotenv=True)

# Hanya variabel yang dibutuhkan skrip ini yang dikeluarkan; nilai tidak
# pernah dicetak, hanya dialirkan ke pipe.
for key in keys:
    value = os.environ.get(key)
    if value:
        sys.stdout.write(f"{key}={value}\0")
PY
    )

    if [ "$loaded" -eq 0 ]; then
        echo "  ⚠️  Loader resmi tidak menghasilkan variabel yang dibutuhkan."
    else
        echo "  ✅ Konfigurasi dimuat dari loader resmi ($loaded variabel)."
    fi
}

load_env

# ── 3. Database Check Configuration ─────────────────────────────
# DB 1: System DB (Default: port 5432, user aseps, db mcp)
# SECURITY: Hardcoded password defaults REMOVED 2026-07-08 (Cline Agent).
# Kredensial yang tidak tersedia TIDAK diisi nilai karangan dan TIDAK
# menggagalkan seluruh skrip: pemeriksaan yang tidak butuh kredensial
# (health/readiness) tetap berjalan, sedangkan pemeriksaan DB dilaporkan
# sebagai SKIP eksplisit + WARNING.
SYS_DB_HOST="${SYS_DB_HOST:-localhost}"
SYS_DB_PORT="${SYS_DB_PORT:-5432}"
SYS_DB_NAME="${SYS_DB_NAME:-mcp}"
SYS_DB_USER="${SYS_DB_USER:-}"
SYS_DB_PASS="${SYS_DB_PASS:-}"
SYS_DB_CHECK="ok"
if [ -z "$SYS_DB_USER" ] || [ -z "$SYS_DB_PASS" ]; then
    SYS_DB_CHECK="skip"
    WARNINGS=$((WARNINGS + 1))
    echo "  ⚠️  SKIP kredensial System DB: SYS_DB_USER/SYS_DB_PASS tidak tersedia."
fi

# DB 2: Knowledge DB (Default: port 5433, user mcp_user, db mcp_knowledge)
# If POSTGRES_PORT is set in env, use it as primary RAG database config
RAG_DB_HOST="${POSTGRES_HOST:-${POSTGRES_SERVER:-localhost}}"
RAG_DB_PORT="${POSTGRES_PORT:-5433}"
RAG_DB_USER="${POSTGRES_USER:-}"
RAG_DB_PASS="${POSTGRES_PASSWORD:-}"
RAG_DB_NAME="${POSTGRES_DB:-mcp_knowledge}"
RAG_DB_CHECK="ok"
if [ -z "$RAG_DB_USER" ] || [ -z "$RAG_DB_PASS" ]; then
    RAG_DB_CHECK="skip"
    WARNINGS=$((WARNINGS + 1))
    echo "  ⚠️  SKIP kredensial RAG DB: POSTGRES_USER/POSTGRES_PASSWORD tidak tersedia."
fi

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
echo "[3/12] Memeriksa MCP Server SSE (:8000)..."
# Port :8000 hanya diperiksa bila TIDAK ditandai deprecated pada registry.
# Setelah TASK-314, monolit core/mcp-unified dihapus sehingga statusnya retired.
SSE_RETIRED=$("$PYTHON_BIN" - "$PROJECT_ROOT/config/port-registry.json" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        registry = json.load(handle)
except Exception:  # noqa: BLE001
    print("false")
else:
    retired = any(
        item.get("port") == 8000 and item.get("deprecated")
        for item in registry.get("allocations", [])
    )
    print("true" if retired else "false")
PY
)
HEALTH=""

if [ "$SSE_RETIRED" = "true" ]; then
    echo "  ℹ️  MCP Server SSE (:8000) - RETIRED (deprecated di config/port-registry.json)"
else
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
        echo "  💡 Periksa unit legacy mcp-unified.service atau tandai deprecated di registry"
        ERRORS=$((ERRORS + 1))
    fi
fi

# ── 6b. Cek Liveness & Readiness Server Modular ───────────────────
# Memakai endpoint resmi /health/live dan /health/ready Fase 3 pada port
# yang sudah terdaftar di manifest (koneksi loopback; tidak membuka port).
echo ""
echo "[3b/12] Memeriksa Liveness & Readiness server modular (loopback)..."
MODULAR_MANIFEST="$PROJECT_ROOT/config/modular-servers.json"
if [ -f "$MODULAR_MANIFEST" ]; then
    set +e
    PROBE_REPORT=$("$PYTHON_BIN" - "$MODULAR_MANIFEST" <<'PY'
import json
import sys
import urllib.error
import urllib.request


def probe(port, path):
    url = f"http://127.0.0.1:{port}{path}"
    try:
        with urllib.request.urlopen(url, timeout=2) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except Exception:  # noqa: BLE001
        return None, None


with open(sys.argv[1], encoding="utf-8") as handle:
    manifest = json.load(handle)

errors = 0
warnings = 0
for spec in manifest.get("servers", []):
    server_id, port = spec["id"], spec["port"]
    live_status, _ = probe(port, "/health/live")
    ready_status, ready_body = probe(port, "/health/ready")

    if live_status is None:
        marker, label = "WARN", "down"
        note = "tidak berjalan (boleh untuk profil on-demand)"
        warnings += 1
    elif live_status != 200:
        marker, label = "FAIL", "live-error"
        if live_status == 404:
            note = "/health/live belum ada; proses lama perlu restart layanan"
        else:
            note = f"status liveness HTTP {live_status}"
        errors += 1
    elif ready_status == 200:
        marker, label = "OK", "ready"
        note = "liveness & readiness OK"
    elif ready_status == 503:
        reason = (ready_body or {}).get("reason", "dependensi keras belum siap")
        marker, label = "FAIL", "not-ready"
        note = f"HTTP 503 ({reason})"
        errors += 1
    elif ready_status == 404:
        marker, label = "WARN", "stale-process"
        note = "endpoint /health/ready belum ada; perlu restart layanan"
        warnings += 1
    else:
        marker, label = "FAIL", "ready-error"
        note = f"status readiness HTTP {ready_status}"
        errors += 1

    print(f"PROBE\t{marker}\t{server_id}\t{port}\t{label}\t{note}")

print(f"TOTALS\t{errors}\t{warnings}")
PY
)
    PROBE_STATUS=$?
    set -e

    if [ $PROBE_STATUS -ne 0 ]; then
        echo "  ❌ Probe liveness/readiness gagal dijalankan"
        ERRORS=$((ERRORS + 1))
    else
        while IFS=$'\t' read -r kind field1 field2 field3 field4 field5; do
            if [ "$kind" = "PROBE" ]; then
                case "$field1" in
                    OK)   printf '  ✅ %s (:%s) - %s: %s\n' "$field2" "$field3" "$field4" "$field5" ;;
                    FAIL) printf '  ❌ %s (:%s) - %s: %s\n' "$field2" "$field3" "$field4" "$field5" ;;
                    *)    printf '  ⚠️  %s (:%s) - %s: %s\n' "$field2" "$field3" "$field4" "$field5" ;;
                esac
            elif [ "$kind" = "TOTALS" ]; then
                ERRORS=$((ERRORS + field1))
                WARNINGS=$((WARNINGS + field2))
            fi
        done <<< "$PROBE_REPORT"
    fi
else
    echo "  ⚠️  Manifest tidak ditemukan ($MODULAR_MANIFEST); probe dilewati"
    WARNINGS=$((WARNINGS + 1))
fi

# ── 7. Cek Database Connection ────────────────────────────────────
echo ""
echo "[4/12] Memeriksa Koneksi Database..."

# Connect System DB
if [ "$SYS_DB_CHECK" = "skip" ]; then
    echo "  ⚠️  SKIP koneksi System DB '$SYS_DB_NAME' - kredensial tidak tersedia"
elif ! command -v psql > /dev/null 2>&1; then
    echo "  ⚠️  SKIP koneksi System DB - psql tidak terpasang"
    WARNINGS=$((WARNINGS + 1))
else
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
fi

# Connect RAG DB
if [ "$RAG_DB_CHECK" = "skip" ]; then
    echo "  ⚠️  SKIP koneksi RAG DB '$RAG_DB_NAME' - kredensial tidak tersedia"
elif ! command -v psql > /dev/null 2>&1; then
    echo "  ⚠️  SKIP koneksi RAG DB - psql tidak terpasang"
    WARNINGS=$((WARNINGS + 1))
else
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
    if [ "$SSE_RETIRED" = "true" ]; then
        echo "  ℹ️  Tools legacy tidak diperiksa (SSE :8000 retired; gunakan probe modular [3b/12])"
    else
        echo "  ⚠️  MCP Server down, tidak bisa memverifikasi tools"
        WARNINGS=$((WARNINGS + 1))
    fi
fi

# ── 9. Cek Document Management System ──────────────────────────────
echo ""
echo "[6/12] Memeriksa Document Management System..."
DMS_INDEX="$PROJECT_ROOT/storage/databases/document_management/unified_index.db"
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
  "version": "2.5"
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
