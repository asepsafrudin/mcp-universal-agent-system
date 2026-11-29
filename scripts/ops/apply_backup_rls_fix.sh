#!/usr/bin/env bash
# ==============================================================================
# scripts/ops/apply_backup_rls_fix.sh — Pulihkan backup `mcp_knowledge` pasca-RLS.
# ==============================================================================
# Masalah: sejak RLS di-*force* (TASK-334/336/337, 26 Nov 2026), `pg_dump` yang
# dijalankan sebagai `mcp_user` gagal:
#   ERROR: query would be affected by row-level security policy for table "member_profiles"
# sehingga backup harian target `knowledge` gagal sejak 27 Nov 2026
# (log: {"reason": "pg_dump_gagal"}).
#
# Perbaikan (least privilege):
#   - Buat role khusus `mcp_backup` dengan LOGIN + BYPASSRLS (BUKAN mcp_user,
#     agar RLS aplikasi tetap berlaku).
#   - Beri CONNECT + USAGE + SELECT (tabel & sequence) + default privileges.
#   - Simpan kredensialnya di config/env/.env.backup (600, milik aseps).
#   - Pasang drop-in systemd agar unit mcp-db-backup memuat env tersebut.
#
# Idempoten: role di-ALTER, password hanya dibuat sekali, drop-in ditulis ulang.
# WAJIB ROOT:  sudo bash scripts/ops/apply_backup_rls_fix.sh
# ==============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${REPO_ROOT}/config/env/.env.backup"
DROPIN_DIR="/etc/systemd/system/mcp-db-backup.service.d"
DROPIN="${DROPIN_DIR}/10-backup-role.conf"
ROLE="mcp_backup"
DB="mcp_knowledge"
PGPORT="5433"
OWNER_USER="aseps"

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: skrip ini butuh root. Jalankan: sudo bash ${BASH_SOURCE[0]}" >&2
  exit 1
fi

echo "[1/4] Menyiapkan kredensial role ${ROLE} (sekali saja)"
install -d -m 0755 "$(dirname "${ENV_FILE}")"
if [[ ! -f "${ENV_FILE}" ]]; then
  PW="$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c 32)"
  umask 077
  {
    echo "# Kredensial role backup khusus (BYPASSRLS). JANGAN di-commit."
    echo "BACKUP_PG_KNOWLEDGE_USER=${ROLE}"
    echo "BACKUP_PG_KNOWLEDGE_PASSWORD=${PW}"
  } > "${ENV_FILE}"
  chown "${OWNER_USER}:${OWNER_USER}" "${ENV_FILE}"
  chmod 600 "${ENV_FILE}"
  echo "      dibuat: ${ENV_FILE} (600)"
else
  echo "      sudah ada: ${ENV_FILE} (tidak ditimpa)"
fi

# shellcheck disable=SC1090
set -a; . "${ENV_FILE}"; set +a
PW="${BACKUP_PG_KNOWLEDGE_PASSWORD:?password backup tidak ditemukan}"

echo "[2/4] Membuat/memperbarui role ${ROLE} + grant baca di ${DB}"
runuser -u postgres -- psql -p "${PGPORT}" -d "${DB}" -v ON_ERROR_STOP=1 <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${ROLE}') THEN
    CREATE ROLE ${ROLE} LOGIN;
  END IF;
END
\$\$;
ALTER ROLE ${ROLE} LOGIN BYPASSRLS PASSWORD '${PW}';
GRANT CONNECT ON DATABASE ${DB} TO ${ROLE};
DO \$\$
DECLARE s text;
BEGIN
  FOR s IN
    SELECT nspname FROM pg_namespace
    WHERE nspname NOT LIKE 'pg\_%' AND nspname <> 'information_schema'
  LOOP
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO ${ROLE}', s);
    EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO ${ROLE}', s);
    EXECUTE format('GRANT SELECT ON ALL SEQUENCES IN SCHEMA %I TO ${ROLE}', s);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT ON TABLES TO ${ROLE}', s);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT ON SEQUENCES TO ${ROLE}', s);
  END LOOP;
END
\$\$;
SQL

echo "[3/4] Memasang drop-in systemd agar unit memuat .env.backup"
install -d -m 0755 "${DROPIN_DIR}"
cat > "${DROPIN}" <<EOF
[Service]
EnvironmentFile=-${ENV_FILE}
EOF
chmod 644 "${DROPIN}"
systemctl daemon-reload

echo "[4/4] Verifikasi pg_dump sebagai ${ROLE} (BYPASSRLS)"
VERIFY="/tmp/verify_backup_rls_$$.dump"
if PGPASSWORD="${PW}" pg_dump -h 127.0.0.1 -p "${PGPORT}" -U "${ROLE}" -d "${DB}" \
     -Fc --no-owner --no-acl -f "${VERIFY}" 2>/tmp/verify_backup_rls_err_$$.txt; then
  echo "      OK: dump berhasil ($(du -h "${VERIFY}" | cut -f1))"
  rm -f "${VERIFY}" /tmp/verify_backup_rls_err_$$.txt
else
  echo "      GAGAL: $(head -c 300 /tmp/verify_backup_rls_err_$$.txt)" >&2
  rm -f "${VERIFY}"
  exit 1
fi

echo "SELESAI. Backup otomatis 02:00 akan memakai role ${ROLE} lewat .env.backup."
echo "Uji manual: systemctl start mcp-db-backup && journalctl -u mcp-db-backup -n 20 --no-pager"
