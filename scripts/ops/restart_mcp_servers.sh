#!/bin/bash
# ==========================================
# restart_mcp_servers.sh — restart server modular sesuai pengelola sebenarnya
# ==========================================
# LATAR BELAKANG
# `python3 scripts/ops/mcp_servers.py restart <id>` HANYA bekerja untuk proses
# yang dijalankan oleh mcp_servers.py (ada pidfile di storage/run/<id>.pid).
# Bila core/office/ula/legal dijalankan systemd, tidak ada pidfile sehingga
# `restart` menolak ("port already in use") dan tidak me-restart apa pun.
#
# Skrip ini mendeteksi pengelola per server, lalu memakai jalur yang benar:
#   1. pidfile hidup        -> python3 scripts/ops/mcp_servers.py restart <id>
#   2. unit systemd --user  -> systemctl --user restart <service>
#   3. unit systemd system  -> DILAPORKAN sebagai langkah manual (butuh sudo;
#                              workspace ini melarang sudo dari agen)
#   4. port dipakai proses lain tanpa pengelola -> tidak dibunuh otomatis
#   5. tidak berjalan       -> di-start via mcp_servers.py (bila diminta eksplisit)
#
# Setelah restart, skrip memverifikasi /health/live dan /health/ready (Fase 3):
#   OK        : live 200 + ready 200
#   NOT-READY : live 200 + ready 503 (dependensi keras belum siap)
#   STALE     : live 404 (proses masih memuat kode pra-Fase-3)
#   DOWN      : tidak menjawab
#
# Usage:
#   bash scripts/ops/restart_mcp_servers.sh                # restart semua yang sedang hidup
#   bash scripts/ops/restart_mcp_servers.sh office ula legal
#   bash scripts/ops/restart_mcp_servers.sh --dry-run      # hanya tampilkan rencana
#   bash scripts/ops/restart_mcp_servers.sh --wait 45 core office
#
# Batasan: tidak memakai sudo, tidak membuka port baru, tidak mengubah berkas
# konfigurasi/rahasia, dan tidak menulis apa pun ke direktori source.
# ==========================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
MANIFEST="$PROJECT_ROOT/config/modular-servers.json"
PYTHON_BIN="${PYTHON_BIN:-$PROJECT_ROOT/.venv/bin/python}"
[ -x "$PYTHON_BIN" ] || PYTHON_BIN="python3"

# systemctl --user butuh runtime dir yang benar saat dipanggil dari non-login shell
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && [ -S "$XDG_RUNTIME_DIR/bus" ]; then
    export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
fi

DRY_RUN=false
WAIT_SECONDS=30
REQUESTED=()

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=true ;;
        --wait)
            shift
            WAIT_SECONDS="${1:-30}"
            ;;
        -h|--help) sed -n '2,40p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "Opsi tidak dikenal: $1" >&2; exit 2 ;;
        *) REQUESTED+=("$1") ;;
    esac
    shift
done

if [ ! -f "$MANIFEST" ]; then
    echo "❌ Manifest tidak ditemukan: $MANIFEST" >&2
    exit 2
fi

if [ "$DRY_RUN" = true ]; then
    echo "=== MODE DRY-RUN (tidak ada layanan yang diubah) ==="
fi

# ── Helper HTTP & pengelola proses ─────────────────────────────────────────
http_code() {  # http_code <port> <path>
    local code
    code=$(curl -s -o /dev/null -m 2 -w '%{http_code}' "http://127.0.0.1:$1$2" 2>/dev/null) || true
    echo "${code:-000}"
}

http_body() {  # http_body <port> <path>
    curl -s -m 2 "http://127.0.0.1:$1$2" 2>/dev/null || true
}

port_open() {  # port_open <port>
    timeout 2 bash -c ': > /dev/tcp/127.0.0.1/"$1"' _ "$1" 2>/dev/null
}

unit_exists_user() { systemctl --user cat "$1" > /dev/null 2>&1; }
unit_active_user() { systemctl --user is-active --quiet "$1"; }
unit_exists_system() { systemctl cat "$1" > /dev/null 2>&1; }
unit_active_system() { systemctl is-active --quiet "$1"; }

pidfile_alive() {  # pidfile_alive <id>
    local pidfile="$PROJECT_ROOT/storage/run/$1.pid"
    [ -f "$pidfile" ] || return 1
    local pid
    pid=$(cat "$pidfile" 2>/dev/null)
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

port_owner() {  # port_owner <port>
    ss -ltnp 2>/dev/null | awk -v p=":$1" '$4 ~ p {print $NF; exit}'
}

# ── Daftar server dari manifest ────────────────────────────────────────────
SERVERS_TSV=$("$PYTHON_BIN" - "$MANIFEST" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    manifest = json.load(handle)

for spec in manifest.get("servers", []):
    print(f"{spec['id']}\t{spec['port']}\t{spec['service']}")
PY
)

if [ -z "$SERVERS_TSV" ]; then
    echo "❌ Manifest tidak memuat server." >&2
    exit 2
fi

declare -a IDS=() PORTS=() SERVICES=()

while IFS=$'\t' read -r sid port service; do
    [ -n "$sid" ] || continue
    if [ ${#REQUESTED[@]} -gt 0 ]; then
        match=false
        for want in "${REQUESTED[@]}"; do
            [ "$want" = "$sid" ] && match=true
        done
        [ "$match" = true ] || continue
    else
        # default: hanya server yang saat ini menjawab di port-nya
        port_open "$port" || continue
    fi
    IDS+=("$sid")
    PORTS+=("$port")
    SERVICES+=("$service")
done <<< "$SERVERS_TSV"

if [ ${#IDS[@]} -eq 0 ]; then
    if [ ${#REQUESTED[@]} -gt 0 ]; then
        echo "❌ Tidak ada server yang cocok dengan permintaan: ${REQUESTED[*]}" >&2
        exit 2
    fi
    echo "ℹ️  Tidak ada server modular yang sedang mendengarkan port manifest."
    exit 0
fi

# ── Verifikasi pascarestart ────────────────────────────────────────────────
verify_server() {  # verify_server <id> <port>
    local sid="$1" port="$2"
    local deadline=$(( $(date +%s) + WAIT_SECONDS ))
    local live="000" ready="000"

    while [ "$(date +%s)" -lt "$deadline" ]; do
        live=$(http_code "$port" "/health/live")
        if [ "$live" = "200" ]; then
            ready=$(http_code "$port" "/health/ready")
            if [ "$ready" = "200" ] || [ "$ready" = "503" ]; then
                break
            fi
        elif [ "$live" = "404" ]; then
            break  # kode lama; tidak akan berubah tanpa restart
        fi
        sleep 1
    done

    if [ "$live" = "200" ] && [ "$ready" = "200" ]; then
        printf '  ✅ %-12s :%s — OK (live 200, ready 200)\n' "$sid" "$port"
        return 0
    fi
    if [ "$live" = "200" ] && [ "$ready" = "503" ]; then
        printf '  ⚠️  %-12s :%s — NOT-READY (live 200, ready 503) %s\n' \
            "$sid" "$port" "$(http_body "$port" "/health/ready")"
        return 1
    fi
    if [ "$live" = "404" ]; then
        printf '  ⚠️  %-12s :%s — STALE (live 404: proses masih memuat kode pra-Fase-3)\n' "$sid" "$port"
        return 1
    fi
    printf '  ❌ %-12s :%s — DOWN (live %s, ready %s)\n' "$sid" "$port" "$live" "$ready"
    return 1
}

# ── Eksekusi ───────────────────────────────────────────────────────────────
OK=0
FAILED=0
MANUAL=0

for i in "${!IDS[@]}"; do
    sid="${IDS[$i]}"
    port="${PORTS[$i]}"
    unit="${SERVICES[$i]}.service"

    echo ""
    echo "── $sid (:$port, unit $unit) ──"

    if pidfile_alive "$sid"; then
        if [ "$DRY_RUN" = true ]; then
            echo "  [dry-run] $PYTHON_BIN scripts/ops/mcp_servers.py restart $sid (pidfile)"
        else
            echo "  ▶ restart via pidfile (mcp_servers.py)"
            "$PYTHON_BIN" "$PROJECT_ROOT/scripts/ops/mcp_servers.py" restart "$sid"
        fi
    elif unit_exists_user "$unit" && unit_active_user "$unit"; then
        if [ "$DRY_RUN" = true ]; then
            echo "  [dry-run] systemctl --user restart $unit"
        else
            echo "  ▶ systemctl --user restart $unit"
            systemctl --user restart "$unit"
        fi
    elif unit_exists_system "$unit" && unit_active_system "$unit"; then
        echo "  ⚠️  Dikelola unit system (system.slice). Restart memerlukan sudo:"
        echo "        sudo systemctl restart $unit"
        echo "      Skrip ini tidak menjalankan sudo (aturan workspace)."
        MANUAL=$((MANUAL + 1))
        continue
    elif port_open "$port"; then
        echo "  ⚠️  Port $port dipakai proses tanpa pidfile/unit yang dikenal:"
        echo "        $(port_owner "$port")"
        echo "      Tidak dibunuh otomatis. Hentikan manual, lalu jalankan:"
        echo "        $PYTHON_BIN scripts/ops/mcp_servers.py start $sid"
        MANUAL=$((MANUAL + 1))
        continue
    else
        if [ "$DRY_RUN" = true ]; then
            echo "  [dry-run] $PYTHON_BIN scripts/ops/mcp_servers.py start $sid (tidak sedang berjalan)"
        else
            echo "  ▶ start (tidak sedang berjalan)"
            "$PYTHON_BIN" "$PROJECT_ROOT/scripts/ops/mcp_servers.py" start "$sid"
        fi
    fi

    if [ "$DRY_RUN" = true ]; then
        continue
    fi

    if verify_server "$sid" "$port"; then
        OK=$((OK + 1))
    else
        FAILED=$((FAILED + 1))
    fi
done

echo ""
echo "=========================================="
if [ "$DRY_RUN" = true ]; then
    echo "DRY-RUN selesai: ${#IDS[@]} server akan diproses."
    exit 0
fi

echo "Hasil: ${OK} siap, ${FAILED} gagal, ${MANUAL} perlu tindakan manual"
if [ "$MANUAL" -gt 0 ]; then
    echo "ℹ️  Untuk unit system, jalankan sendiri (butuh sudo): sudo systemctl restart <unit>"
fi
echo "Verifikasi lanjutan: bash scripts/ops/mcp_health_check.sh"
echo "=========================================="

if [ "$FAILED" -gt 0 ] || [ "$MANUAL" -gt 0 ]; then
    exit 1
fi
exit 0
