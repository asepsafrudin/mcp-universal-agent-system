#!/usr/bin/env bash
# =============================================================================
# TASK-333 — Operator script: penegakan RLS (:5433) & audit logging
# =============================================================================
# Dijalankan oleh MANUSIA (bukan agen). Membutuhkan sudo ke user `postgres`.
#
#   bash scripts/ops/enforce_rls_and_audit.sh --stage profiles   # FORCE member_profiles
#   bash scripts/ops/enforce_rls_and_audit.sh --stage memories   # FORCE public.memories
#   bash scripts/ops/enforce_rls_and_audit.sh --stage audit      # log_connections/statement
#   bash scripts/ops/enforce_rls_and_audit.sh --stage verify     # cek status & metrik
#   bash scripts/ops/enforce_rls_and_audit.sh --stage rollback-profiles
#   bash scripts/ops/enforce_rls_and_audit.sh --stage rollback-memories
# =============================================================================
set -euo pipefail

ROOT="/home/aseps/MCP"
ENV_CORE="$ROOT/config/env/.env.core"
ENV_SATRIA="$ROOT/config/env/.env.satria-mcp"
SQL_POLICY="$ROOT/config/sql/2026_11_26_rls_memories_profiles.sql"
BACKUP_DIR="$ROOT/storage/backups/rbac-ltm"
PORT="5433"
DB="mcp_knowledge"

STAGE=""
if [[ "${1:-}" == "--stage" ]]; then
  STAGE="${2:-}"
fi
if [[ -z "$STAGE" ]]; then
  echo "Penggunaan: $0 --stage {profiles|memories|audit|verify|rollback-profiles|rollback-memories}" >&2
  exit 2
fi

load_env() {
  set -a
  # shellcheck disable=SC1090
  source "$ENV_CORE"
  set +a
}

psql_super() {
  sudo -u postgres psql -p "$PORT" -d "$1" "${@:2}"
}

psql_super_file() {
  # Berkas dibaca oleh shell pemanggil (aseps), bukan oleh user postgres:
  # /home/aseps bermode 750 sehingga `psql -f` sebagai postgres akan "Permission denied".
  local db="$1" file="$2"
  sudo -u postgres psql -p "$PORT" -d "$db" -v ON_ERROR_STOP=1 < "$file"
}

backup_table() {
  local table="$1" out
  mkdir -p "$BACKUP_DIR"
  load_env
  out="$BACKUP_DIR/pre_force_${table}_$(date +%Y%m%dT%H%M%S).dump"
  PGPASSWORD="${POSTGRES_PASSWORD:-}" pg_dump -h 127.0.0.1 -p "$PORT" -U "${PG_USER:-mcp_user}" \
    -d "$DB" -t "public.$table" -Fc -f "$out"
  echo "[backup] $out"
}

verify_flags() {
  # Wajib schema-qualified: ada juga whatsapp_bot.memories (milik bot Node) yang
  # tidak tercakup policy public.* dan sengaja belum di-FORCE.
  psql_super "$DB" -c \
    "select n.nspname as schema, c.relname, c.relrowsecurity as rls,
            c.relforcerowsecurity as force
     from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where c.relname in ('memories','member_profiles')
     order by 1,2;"
  psql_super "$DB" -c \
    "select n.nspname as schema, c.relname
     from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where c.relname in ('memories','member_profiles')
       and n.nspname <> 'public' and not c.relrowsecurity;"
}

check_api() {
  # shellcheck disable=SC1090
  set -a; source "$ENV_SATRIA"; set +a
  local code
  code=$(curl -s -o /dev/null -m 8 -w '%{http_code}' \
    -H "Authorization: Bearer ${SATRIA_MCP_INSTANSI_TOKEN:-}" \
    -H "X-User-Email: asepsafrudin@gmail.com" \
    "http://127.0.0.1:8107/mcp/tools" || true)
  echo "[api] /mcp/tools dengan identitas owner -> HTTP $code (harap 200)"
}

audit_verify() {
  # Read-only, tanpa sudo: `aseps` ada di grup `adm` sehingga log 640 postgres:adm terbaca.
  load_env
  PGPASSWORD="${POSTGRES_PASSWORD:-}" psql -h 127.0.0.1 -p "$PORT" -U "${PG_USER:-mcp_user}" \
    -d postgres -c \
    "select name, setting from pg_settings
     where name in ('log_connections','log_disconnections','log_statement',
                    'logging_collector','log_destination') order by 1;"
  local logdir logfile
  logdir="${PG_LOG_DIR:-/var/log/postgresql}"
  logfile=$(ls -1t "$logdir"/*.log 2>/dev/null | head -1 || true)
  if [[ -n "$logfile" && -r "$logfile" ]]; then
    echo "[log] berkas: $logfile"
    echo "[log] koneksi terakhir:"
    grep -h 'connection authorized' "$logfile" | tail -3 || true
    echo "[log] DDL terakhir:"
    grep -h 'LOG:  statement:' "$logfile" | tail -3 || true
  else
    echo "[log] tidak terbaca: $logdir/*.log"
    echo "[log] jalankan sebagai Anda (grup adm) atau: sudo -u postgres tail -n 20 <berkas>"
  fi
}

case "$STAGE" in
  profiles)
    backup_table "member_profiles"
    psql_super_file "$DB" "$SQL_POLICY"
    psql_super "$DB" -c "ALTER TABLE public.member_profiles FORCE ROW LEVEL SECURITY;"
    verify_flags
    check_api
    echo "Rollback: ALTER TABLE public.member_profiles NO FORCE ROW LEVEL SECURITY;"
    ;;
  memories)
    backup_table "memories"
    psql_super "$DB" -c "ALTER TABLE public.memories FORCE ROW LEVEL SECURITY;"
    verify_flags
    "$ROOT/.venv/bin/python" "$ROOT/scripts/ops/rbac_ltm_metrics.py"
    check_api
    echo "Rollback: ALTER TABLE public.memories NO FORCE ROW LEVEL SECURITY;"
    ;;
  audit)
    psql_super postgres -v ON_ERROR_STOP=1 \
      -c "ALTER SYSTEM SET log_connections = 'on'" \
      -c "ALTER SYSTEM SET log_disconnections = 'on'" \
      -c "ALTER SYSTEM SET log_statement = 'ddl'" \
      -c "SELECT pg_reload_conf()"
    psql_super postgres -c \
      "select name, setting from pg_settings
       where name in ('log_connections','log_disconnections','log_statement') order by 1;"
    df -h /var/log/postgresql || true
    echo "Rollback: ALTER SYSTEM RESET log_connections; ... RESET log_disconnections; ... RESET log_statement; SELECT pg_reload_conf();"
    ;;
  verify)
    verify_flags
    "$ROOT/.venv/bin/python" "$ROOT/scripts/ops/rbac_ltm_metrics.py"
    check_api
    ;;
  audit-verify)
    audit_verify
    ;;
  rollback-profiles)
    psql_super "$DB" -c "ALTER TABLE public.member_profiles NO FORCE ROW LEVEL SECURITY;"
    verify_flags
    ;;
  rollback-memories)
    psql_super "$DB" -c "ALTER TABLE public.memories NO FORCE ROW LEVEL SECURITY;"
    verify_flags
    ;;
  *)
    echo "Stage tidak dikenal: $STAGE" >&2
    exit 2
    ;;
esac
