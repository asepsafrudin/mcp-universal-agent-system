#!/usr/bin/env bash
# =============================================================================
# restart_orchestrator_nosudo.sh
# Restart `mcp-ai-orchestrator` TANPA sudo.
#
# Dasar: unit berjalan sebagai User=aseps dan Restart=always. Mengirim SIGTERM
# ke MainPID (milik aseps) membuat systemd menyalakan ulang proses dengan kode
# dan EnvironmentFile terbaru. Skrip menolak berjalan bila prasyarat berubah
# (mis. unit bukan User=aseps atau Restart bukan always) agar tidak mematikan
# layanan tanpa jaminan hidup kembali.
#
# Pemakaian:
#   bash scripts/ops/restart_orchestrator_nosudo.sh [--timeout DETIK]
# =============================================================================

set -euo pipefail

SERVICE="mcp-ai-orchestrator"
HEALTH_URL="http://127.0.0.1:8001/health"
TIMEOUT_SEC=30

while [ $# -gt 0 ]; do
  case "$1" in
    --timeout)
      TIMEOUT_SEC="${2:?--timeout butuh nilai detik}"
      shift 2
      ;;
    -h|--help)
      sed -n '2,16p' "$0"
      exit 0
      ;;
    *)
      echo "Argumen tidak dikenal: $1" >&2
      exit 2
      ;;
  esac
done

CURRENT_USER="$(id -un)"
UNIT_USER="$(systemctl show -p User --value "$SERVICE" 2>/dev/null || true)"
UNIT_RESTART="$(systemctl show -p Restart --value "$SERVICE" 2>/dev/null || true)"
MAIN_PID="$(systemctl show -p MainPID --value "$SERVICE" 2>/dev/null || true)"
UNIT_STATE="$(systemctl show -p ActiveState --value "$SERVICE" 2>/dev/null || true)"

if [ "$UNIT_USER" != "$CURRENT_USER" ]; then
  echo "BATAL: unit $SERVICE berjalan sebagai '${UNIT_USER:-?}', bukan '$CURRENT_USER'." >&2
  echo "       Restart tanpa sudo hanya aman bila pemilik proses sama dengan unit." >&2
  exit 2
fi

if [ "$UNIT_RESTART" != "always" ]; then
  echo "BATAL: Restart=$UNIT_RESTART (harus 'always') agar systemd menyalakan ulang otomatis." >&2
  exit 2
fi

if [ "$UNIT_STATE" != "active" ] || [ -z "$MAIN_PID" ] || [ "$MAIN_PID" = "0" ]; then
  echo "BATAL: $SERVICE tidak aktif (state=$UNIT_STATE, MainPID=$MAIN_PID)." >&2
  echo "       Nyalakan lewat jalur resmi (sudo systemctl start) bila memang mati." >&2
  exit 2
fi

PID_USER="$(ps -o user= -p "$MAIN_PID" 2>/dev/null | tr -d ' ' || true)"
if [ "$PID_USER" != "$CURRENT_USER" ]; then
  echo "BATAL: proses PID $MAIN_PID dimiliki '${PID_USER:-?}', bukan '$CURRENT_USER'." >&2
  exit 2
fi

echo "Restart $SERVICE tanpa sudo: PID $MAIN_PID -> SIGTERM (tunggu maks ${TIMEOUT_SEC}s)"
kill -TERM "$MAIN_PID"

for _ in $(seq 1 "$TIMEOUT_SEC"); do
  sleep 1
  NEW_PID="$(systemctl show -p MainPID --value "$SERVICE" 2>/dev/null || true)"
  NEW_STATE="$(systemctl show -p ActiveState --value "$SERVICE" 2>/dev/null || true)"
  if [ "$NEW_PID" != "0" ] && [ "$NEW_PID" != "$MAIN_PID" ] && [ "$NEW_STATE" = "active" ]; then
    if curl -fsS --max-time 2 "$HEALTH_URL" >/dev/null 2>&1; then
      echo "OK: $SERVICE aktif kembali (PID $MAIN_PID -> $NEW_PID), health 200."
      exit 0
    fi
  fi
done

echo "GAGAL: $SERVICE tidak sehat dalam ${TIMEOUT_SEC}s setelah SIGTERM." >&2
echo "       Periksa: systemctl status $SERVICE; journalctl -u $SERVICE -n 50" >&2
exit 1
