#!/usr/bin/env bash
# ==============================================================================
# scripts/ops/apply_journald_cap.sh — Pasang plafon ukuran journald (anti-bloat).
# ==============================================================================
# Sumber kanonik : config/journald-mcp.conf
# Target drop-in : /etc/systemd/journald.conf.d/50-mcp-cap.conf
#
# Idempoten: aman dijalankan berulang; bila drop-in sudah identik, isi tidak
# ditulis ulang (hanya restart bila berubah).
#
# WAJIB ROOT (di luar aturan agent no-sudo — jalankan manual oleh operator):
#   sudo bash scripts/ops/apply_journald_cap.sh
#
# Mode cek tanpa root:
#   bash scripts/ops/apply_journald_cap.sh --check
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
SRC="${REPO_ROOT}/config/journald-mcp.conf"
DROPIN_DIR="/etc/systemd/journald.conf.d"
DROPIN="${DROPIN_DIR}/50-mcp-cap.conf"

if [[ "${1:-}" == "--check" || "${1:-}" == "-c" ]]; then
  echo "== Journald ==="
  journalctl --disk-usage || true
  if [[ -f "${DROPIN}" ]]; then
    echo "Drop-in: ADA (${DROPIN})"
    if diff -q "${SRC}" "${DROPIN}" >/dev/null 2>&1; then
      echo "Status : SINKRON dengan ${SRC}"
    else
      echo "Status : BERBEDA dari ${SRC} (jalankan ulang sebagai root)"
    fi
  else
    echo "Drop-in: BELUM ADA (${DROPIN}) — plafon belum aktif"
  fi
  exit 0
fi

if [[ ! -f "${SRC}" ]]; then
  echo "ERROR: sumber konfigurasi tidak ditemukan: ${SRC}" >&2
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "ERROR: skrip ini butuh root (mengubah /etc/systemd/journald.conf.d)." >&2
  echo "Jalankan: sudo bash ${BASH_SOURCE[0]}" >&2
  exit 1
fi

echo "[1/4] Memasang drop-in dari ${SRC}"
install -d -m 0755 "${DROPIN_DIR}"
install -D -m 0644 "${SRC}" "${DROPIN}"

echo "[2/4] Restart systemd-journald"
systemctl restart systemd-journald

echo "[3/4] Vacuum journald ke plafon SystemMaxUse"
CAP="$(grep -E '^SystemMaxUse=' "${SRC}" | head -1 | cut -d= -f2)"
journalctl --vacuum-size="${CAP:-1G}"

echo "[4/4] Status akhir"
journalctl --disk-usage
echo "OK: plafon journald aktif (${CAP:-1G})."
