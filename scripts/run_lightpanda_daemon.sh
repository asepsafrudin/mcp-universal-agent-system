#!/usr/bin/env bash
# scripts/run_lightpanda_daemon.sh — Manager untuk Lightpanda CDP Daemon (start | stop | status)
# Port: 9222 (localhost) | Protocol: CDP WebSocket

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_PATH="${REPO_ROOT}/bin/lightpanda"
LOG_DIR="${REPO_ROOT}/logs"
LOG_FILE="${LOG_DIR}/lightpanda_cdp.log"
PID_FILE="/tmp/lightpanda_cdp.pid"

ACTION="${1:-start}"

mkdir -p "${LOG_DIR}"

status() {
    if [[ -f "${PID_FILE}" ]]; then
        PID=$(cat "${PID_FILE}" 2>/dev/null || echo "")
        if [[ -n "${PID}" ]] && kill -0 "${PID}" 2>/dev/null; then
            echo "🟢 Lightpanda CDP Daemon RUNNING (PID: ${PID}) di port 9222."
            return 0
        fi
    fi
    # Cek via port 9222
    if ss -tuln | grep -q ":9222 "; then
        echo "🟢 Lightpanda CDP Daemon RUNNING di port 9222."
        return 0
    fi
    echo "🔴 Lightpanda CDP Daemon STOPPED."
    return 1
}

stop() {
    echo "🛑 Menghentikan Lightpanda CDP Daemon..."
    if [[ -f "${PID_FILE}" ]]; then
        PID=$(cat "${PID_FILE}" 2>/dev/null || echo "")
        if [[ -n "${PID}" ]] && kill -0 "${PID}" 2>/dev/null; then
            kill -15 "${PID}" 2>/dev/null || true
            sleep 1
            if kill -0 "${PID}" 2>/dev/null; then
                kill -9 "${PID}" 2>/dev/null || true
            fi
        fi
        rm -f "${PID_FILE}"
    fi
    # Pastikan tidak ada proses orphan
    pkill -f "lightpanda serve" 2>/dev/null || true
    echo "✅ Lightpanda CDP Daemon berhasil dihentikan."
}

start() {
    if status >/dev/null 2>&1; then
        echo "🟢 Lightpanda CDP Daemon sudah aktif."
        exit 0
    fi

    if [[ ! -x "${BIN_PATH}" ]]; then
        echo "❌ Binary Lightpanda tidak ditemukan di: ${BIN_PATH}" >&2
        exit 1
    fi

    echo "🚀 Menjalankan Lightpanda CDP Daemon di 127.0.0.1:9222..."
    nohup "${BIN_PATH}" serve \
        --host 127.0.0.1 \
        --port 9222 \
        --log-level warn \
        --log-format pretty \
        --remote-allow-origins "*" </dev/null >> "${LOG_FILE}" 2>&1 &

    DAEMON_PID=$!
    echo "${DAEMON_PID}" > "${PID_FILE}"

    sleep 1
    if kill -0 "${DAEMON_PID}" 2>/dev/null; then
        echo "✅ Lightpanda CDP Daemon BERHASIL berjalan (PID: ${DAEMON_PID})."
        echo "   Endpoint: ws://127.0.0.1:9222/"
        echo "   Log File: ${LOG_FILE}"
    else
        echo "❌ Gagal menjalankan Lightpanda daemon. Periksa log: ${LOG_FILE}" >&2
        rm -f "${PID_FILE}"
        exit 1
    fi
}

case "${ACTION}" in
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        stop
        sleep 1
        start
        ;;
    status)
        status
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status}"
        exit 1
        ;;
esac
