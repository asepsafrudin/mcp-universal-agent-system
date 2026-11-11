#!/usr/bin/env bash
# restart-orchestrator-access.sh — TASK-273 Fase 2
#
# Mengaktifkan hook onboarding web Satria di mcp-ai-orchestrator:
#   SATRIA_ACCESS_V2=1
#   SATRIA_ACCESS_URL=http://127.0.0.1:8106
#
# Jalankan (butuh sudo, di luar jam sibuk karena WhatsApp singkat terputus):
#   cd /home/aseps/MCP/workspace/evaluasi-uu23-2014
#   sudo bash deploy/restart-orchestrator-access.sh
#
# Rollback:
#   sudo bash deploy/restart-orchestrator-access.sh --rollback
#
# Script ini TIDAK mengubah Cloudflare, data, atau service akses 8106.

set -euo pipefail

SERVICE="mcp-ai-orchestrator.service"
DROPIN_DIR="/etc/systemd/system/${SERVICE}.d"
DROPIN="${DROPIN_DIR}/10-satria-access.conf"
ENV_FILE="/home/aseps/MCP/config/env/.env.core"
HEALTH_URL="http://127.0.0.1:8001/health"
ACCESS_HEALTH="http://127.0.0.1:8106/health"

ROLLBACK=0
if [[ "${1:-}" == "--rollback" ]]; then
  ROLLBACK=1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "Jalankan dengan sudo: sudo bash $0 ${1:-}"
  exit 1
fi

echo "== TASK-273: hook onboarding orchestrator =="
echo "Service : ${SERVICE}"
echo "Mode    : $([[ ${ROLLBACK} -eq 1 ]] && echo ROLLBACK || echo AKTIFKAN)"
echo

echo "[1/5] Cek prasyarat..."
for key in ACCESS_SHARED_SECRET SATRIA_ACCESS_URL; do
  if grep -q "^${key}=" "${ENV_FILE}"; then
    echo "  ok: ${key} ada di .env.core"
  else
    echo "  PERINGATAN: ${key} tidak ditemukan di ${ENV_FILE}" >&2
  fi
done
if curl -fsS --max-time 3 "${ACCESS_HEALTH}" >/dev/null; then
  echo "  ok: access service 8106 sehat"
else
  echo "  PERINGATAN: access service 8106 tidak sehat; hook akan fallback ke whitelist lokal" >&2
fi

if [[ ${ROLLBACK} -eq 1 ]]; then
  echo "[2/5] Hapus drop-in..."
  rm -f "${DROPIN}"
else
  echo "[2/5] Tulis drop-in..."
  install -d "${DROPIN_DIR}"
  if [[ -f "${DROPIN}" ]]; then
    cp -a "${DROPIN}" "${DROPIN}.bak.$(date +%Y%m%d_%H%M%S)"
  fi
  cat > "${DROPIN}" <<'EOF'
[Service]
Environment=SATRIA_ACCESS_V2=1
Environment=SATRIA_ACCESS_URL=http://127.0.0.1:8106
EOF
  echo "  ditulis: ${DROPIN}"
fi

echo "[3/5] daemon-reload & restart ${SERVICE}..."
systemctl daemon-reload
systemctl restart "${SERVICE}"

echo "[4/5] Tunggu ${HEALTH_URL} (startup bisa 30–60 detik)..."
ok=0
for _ in $(seq 1 90); do
  if curl -fsS --max-time 2 "${HEALTH_URL}" >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 1
done
if [[ ${ok} -ne 1 ]]; then
  echo "  GAGAL: orchestrator tidak sehat. Log terakhir:" >&2
  journalctl -u "${SERVICE}" -n 30 --no-pager >&2 || true
  exit 1
fi
echo "  ok: orchestrator sehat"

echo "[5/5] Status..."
systemctl --no-pager --full status "${SERVICE}" | head -12 || true
echo
if [[ ${ROLLBACK} -eq 1 ]]; then
  echo "Rollback selesai: SATRIA_ACCESS_V2 tidak lagi diset oleh drop-in."
else
  if systemctl show "${SERVICE}" -p Environment | grep -q 'SATRIA_ACCESS_V2=1'; then
    echo "Hook aktif: SATRIA_ACCESS_V2=1 terpasang pada service."
  else
    echo "PERINGATAN: SATRIA_ACCESS_V2=1 tidak terlihat di environment service." >&2
  fi
fi
echo
echo "Log terakhir:"
journalctl -u "${SERVICE}" -n 20 --no-pager | tail -20 || true
