#!/usr/bin/env bash
# =============================================================================
# restart_mcp_unified.sh — restart MCP Unified Hub tanpa sudo.
#
# Kenapa skrip ini ada:
#   Kode MCP Unified berjalan di DUA tempat berbeda dan cara restart-nya tidak
#   sama:
#     1. Daemon SSE  → systemd unit `mcp-unified.service` (port 8000).
#        Bisa di-restart dari sini.
#     2. Server stdio → di-spawn oleh client IDE (Cline/Kimi/Command Code).
#        TIDAK bisa di-restart dari shell; harus dari UI client.
#   Tanpa restart, perubahan kode (mis. shell_tools.py) tidak akan dimuat.
#
# Pemakaian:
#   bash scripts/ops/restart_mcp_unified.sh                # restart daemon SSE
#   bash scripts/ops/restart_mcp_unified.sh --all          # + core-server, orchestrator, scheduler
#   bash scripts/ops/restart_mcp_unified.sh --stdio        # hanya cetak instruksi stdio
#   bash scripts/ops/restart_mcp_unified.sh --no-wait      # tidak menunggu /health
#
# Exit code: 0 sukses, 1 gagal (health check tidak lulus).
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/../../config/modular-servers.json" ]]; then
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
elif [[ -f "$SCRIPT_DIR/../config/modular-servers.json" ]]; then
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
else
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
fi

SSE_UNIT="${MCP_SSE_UNIT:-mcp-unified.service}"
SSE_PORT="${MCP_SSE_PORT:-8000}"
HEALTH_TIMEOUT="${MCP_HEALTH_TIMEOUT:-60}"
EXTRA_UNITS=(
    mcp-core-server.service
    mcp-ai-orchestrator.service
    mcp-scheduler.service
)

RESTART_ALL=false
STDIO_ONLY=false
WAIT_HEALTH=true

usage() {
    sed -n '3,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 0
}

for arg in "$@"; do
    case "$arg" in
        --all)     RESTART_ALL=true ;;
        --stdio)   STDIO_ONLY=true ;;
        --no-wait) WAIT_HEALTH=false ;;
        -h|--help) usage ;;
        *) echo "Argumen tidak dikenal: $arg" >&2; usage ;;
    esac
done

log()  { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
warn() { printf '[%s] PERINGATAN: %s\n' "$(date +%H:%M:%S)" "$*" >&2; }
fail() { printf '[%s] GAGAL: %s\n' "$(date +%H:%M:%S)" "$*" >&2; }

stdio_hint() {
    cat <<'EOF'

Server MCP *stdio* tidak bisa di-restart dari shell — prosesnya anak dari client.
Lakukan di IDE:
  - Command Code : jalankan ulang "Reload MCP Servers" / restart sesi
  - Cline        : MCP Servers → mcp-unified → Restart
Setelah itu panggil ulang tool `run_shell` untuk memuat shell_tools.py yang baru.
EOF
}

# ── Guard: workspace ini tidak boleh dijalankan sebagai root ─────────────────
if [ "$(id -u)" -eq 0 ]; then
    fail "jangan jalankan sebagai root; workspace dimiliki aseps:aseps"
    exit 1
fi

if [ "$STDIO_ONLY" = true ]; then
    stdio_hint
    exit 0
fi

command -v systemctl >/dev/null 2>&1 || { fail "systemctl tidak tersedia"; exit 1; }

# ── Restart daemon SSE ───────────────────────────────────────────────────────
# Jalur utama: systemctl restart. Bila ditolak polkit (unit milik root), pakai
# fallback tanpa sudo: SIGTERM ke MainPID. Aman hanya karena unit dijalankan
# sebagai user ini dan systemd memasang Restart=always sehingga proses
# langsung dihidupkan kembali.
restart_via_signal() {
    local main_pid owner policy new_pid
    main_pid="$(systemctl show "$SSE_UNIT" -p MainPID --value)"
    policy="$(systemctl show "$SSE_UNIT" -p Restart --value)"
    [ -n "$main_pid" ] && [ "$main_pid" != "0" ] || return 1
    [ "$policy" = "always" ] || return 1
    owner="$(ps -o user= -p "$main_pid" 2>/dev/null | tr -d ' ')"
    [ "$owner" = "$(id -un)" ] || return 1

    log "fallback: SIGTERM ke MainPID ${main_pid} (diharapkan di-restart systemd)"
    kill -TERM "$main_pid"
    for _ in $(seq 1 20); do
        new_pid="$(systemctl show "$SSE_UNIT" -p MainPID --value)"
        if [ -n "$new_pid" ] && [ "$new_pid" != "0" ] && [ "$new_pid" != "$main_pid" ]; then
            log "proses baru: MainPID ${new_pid}"
            return 0
        fi
        sleep 1
    done
    return 1
}

log "restart ${SSE_UNIT}"
if ! restart_err="$(systemctl restart "${SSE_UNIT}" 2>&1)"; then
    warn "systemctl restart ditolak: ${restart_err:-<tanpa pesan>}"
    if ! restart_via_signal; then
        if grep -qiE 'interactive authentication|access denied|polkit' <<<"${restart_err}"; then
            cat <<'EOF'
  Unit ini milik root sehingga butuh otorisasi polkit. Pilihan:
    - jalankan sekali di terminal interaktif: sudo systemctl restart mcp-unified.service
    - atau daftarkan rule polkit agar user aseps boleh restart unit ini tanpa sudo
  (Skrip ini sengaja tidak memanggil sudo sendiri — lihat AGENTS.md §7.)
EOF
        fi
        exit 1
    fi
fi

if [ "$RESTART_ALL" = true ]; then
    for unit in "${EXTRA_UNITS[@]}"; do
        if systemctl cat "$unit" >/dev/null 2>&1; then
            log "restart ${unit}"
            systemctl restart "$unit" || fail "restart ${unit} gagal (lanjut)"
        fi
    done
fi

# ── Verifikasi /health ───────────────────────────────────────────────────────
health_ok=false
if [ "$WAIT_HEALTH" = true ]; then
    log "menunggu /health ready di 127.0.0.1:${SSE_PORT} (maks ${HEALTH_TIMEOUT}s)"
    for _ in $(seq 1 "$HEALTH_TIMEOUT"); do
        if curl -fsS --max-time 2 "http://127.0.0.1:${SSE_PORT}/health" 2>/dev/null \
            | grep -q '"ready": *true'; then
            health_ok=true
            break
        fi
        sleep 1
    done
fi

echo
log "status unit:"
systemctl --no-pager --lines=0 status "$SSE_UNIT" \
    | sed -n '1,4p' \
    | sed 's/^/  /'

if [ "$WAIT_HEALTH" = true ] && [ "$health_ok" != true ]; then
    fail "endpoint /health tidak merespons dalam ${HEALTH_TIMEOUT}s"
    echo
    log "20 baris log terakhir:"
    journalctl -u "$SSE_UNIT" -n 20 --no-pager | sed 's/^/  /'
    exit 1
fi

if [ "$health_ok" = true ]; then
    log "health: OK — $(curl -fsS "http://127.0.0.1:${SSE_PORT}/health" | head -c 300)"
fi

stdio_hint
log "selesai"
