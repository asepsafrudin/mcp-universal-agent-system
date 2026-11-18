#!/usr/bin/env python3
"""
Antigravity IDE & WSL Runtime Watchdog
======================================
Memantau kesehatan runtime Antigravity IDE (Windows Host + WSL Remote Server + agy Hub):
1. Deteksi & terminasi otomatis (reap) proses orphan `agy --hub` (PPID=1) yang
   tertinggal saat jendela UI mengalami reload/unresponsive.
2. Pembersihan deskriptor `daemon/hub_*.json` dan `crashes/crash_*.log` (0-byte) yang usang.
3. Pemantauan penggunaan RAM `extensionHost` & `agy --hub` serta pemangkasan otomatis
   (auto-truncate) file log IDE/Git yang membengkak (>100 MB).
4. Inspeksi inkremental log Windows Host (`main.log`) untuk mendeteksi insiden
   `CodeWindow: detected unresponsive` atau `UnresponsiveSampleError` dan mengirim
   peringatan (alert) terdeduplikasi melalui `scripts/ops/mcp_alert.py`.

State & laporan disimpan di `storage/reports/antigravity_health.json` sesuai aturan
Storage Isolation ("Code is Code, Data is Storage").
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

MCP_ROOT = Path("/home/aseps/MCP")
STORAGE_REPORTS_DIR = MCP_ROOT / "storage" / "reports"
STATE_FILE = STORAGE_REPORTS_DIR / "antigravity_health.json"
LOG_FILE = MCP_ROOT / "logs" / "antigravity_watchdog.log"
ALERT_SCRIPT = MCP_ROOT / "scripts" / "ops" / "mcp_alert.py"

AGY_DIR = Path.home() / ".gemini" / "antigravity"
AGY_DAEMON_DIR = AGY_DIR / "daemon"
AGY_CRASHES_DIR = AGY_DIR / "crashes"
IDE_SERVER_DIR = Path.home() / ".antigravity-ide-server"
WIN_LOGS_ROOT = Path("/mnt/c/Users/aseps/AppData/Roaming/Antigravity IDE/logs")

# Ambang batas (Thresholds)
MAX_LOG_BYTES = 100 * 1024 * 1024        # 100 MB per file log IDE
WARN_EXTHOST_RSS_MB = 2048               # 2 GB RSS untuk extensionHost
WARN_AGY_HUB_RSS_MB = 1536               # 1.5 GB RSS untuk satu instance agy --hub
MIN_ORPHAN_AGE_SECONDS = 120             # Orphan PPID=1 minimal berusia 2 menit sebelum di-reap


def log_msg(message: str, level: str = "INFO") -> None:
    """Tulis log ke stdout dan file log."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{level}] {message}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def load_previous_state() -> Dict[str, Any]:
    """Muat state pemeriksaan sebelumnya untuk deduplikasi alert."""
    if not STATE_FILE.is_file():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: Dict[str, Any]) -> None:
    """Simpan laporan kesehatan ke storage/reports/antigravity_health.json."""
    STORAGE_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        log_msg(f"Gagal menyimpan state ke {STATE_FILE}: {exc}", "ERROR")


def trigger_alert(service: str, status: str, message: str, details: Dict[str, Any]) -> None:
    """Kirim notifikasi melalui scripts/ops/mcp_alert.py."""
    if not ALERT_SCRIPT.is_file():
        log_msg(f"Alert script tidak ditemukan di {ALERT_SCRIPT}", "WARN")
        return
    try:
        subprocess.run(
            [
                sys.executable,
                str(ALERT_SCRIPT),
                "--service",
                service,
                "--status",
                status.lower(),
                "--message",
                message,
                "--details",
                json.dumps(details, ensure_ascii=False),
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
    except Exception as exc:
        log_msg(f"Gagal memanggil mcp_alert.py: {exc}", "WARN")


def scan_antigravity_processes() -> Dict[str, List[Dict[str, Any]]]:
    """Ambil daftar proses agy --hub, extensionHost, dan server-main beserta PPID, RSS, dan umur."""
    groups: Dict[str, List[Dict[str, Any]]] = {
        "agy_hub": [],
        "extension_host": [],
        "ide_server": [],
    }
    try:
        res = subprocess.run(
            ["ps", "-eo", "pid,ppid,etimes,rss,args", "--no-headers"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception as exc:
        log_msg(f"Gagal menjalankan ps: {exc}", "ERROR")
        return groups

    for raw in res.stdout.splitlines():
        parts = raw.strip().split(None, 4)
        if len(parts) < 5:
            continue
        try:
            pid = int(parts[0])
            ppid = int(parts[1])
            etimes = int(parts[2])
            rss_kb = int(parts[3])
        except ValueError:
            continue
        cmd = parts[4]
        rss_mb = round(rss_kb / 1024.0, 1)

        info = {
            "pid": pid,
            "ppid": ppid,
            "age_seconds": etimes,
            "rss_mb": rss_mb,
            "cmd": cmd,
        }

        if "agy --hub" in cmd and "/bin/agy" in cmd:
            m_port = re.search(r"--hub-port=(\d+)", cmd)
            info["hub_port"] = int(m_port.group(1)) if m_port else None
            groups["agy_hub"].append(info)
        elif "--type=extensionHost" in cmd and ".antigravity-ide-server" in cmd:
            groups["extension_host"].append(info)
        elif "out/server-main.js" in cmd and ".antigravity-ide-server" in cmd:
            groups["ide_server"].append(info)

    return groups


def reap_orphan_hubs(
    procs: Dict[str, List[Dict[str, Any]]], auto_heal: bool = True
) -> Dict[str, Any]:
    """
    Identifikasi dan hentikan proses `agy --hub` yang yatim (PPID=1) ketika
    induk `extensionHost`-nya sudah tidak ada.
    """
    exthost_pids = {p["pid"] for p in procs["extension_host"]}
    active_hubs: List[Dict[str, Any]] = []
    orphan_hubs: List[Dict[str, Any]] = []
    reaped_pids: List[int] = []

    for hub in procs["agy_hub"]:
        # Hub aktif selalu memiliki PPID dari extensionHost yang sedang berjalan
        if hub["ppid"] in exthost_pids or (hub["ppid"] != 1 and not exthost_pids):
            active_hubs.append(hub)
        elif hub["ppid"] == 1 and hub["age_seconds"] >= MIN_ORPHAN_AGE_SECONDS:
            orphan_hubs.append(hub)
        else:
            active_hubs.append(hub)

    if orphan_hubs and auto_heal:
        for orphan in orphan_hubs:
            pid = orphan["pid"]
            port = orphan.get("hub_port")
            log_msg(
                f"Menghentikan proses orphan agy --hub PID={pid} (port={port}, RSS={orphan['rss_mb']} MB, age={orphan['age_seconds']}s)",
                "WARN",
            )
            try:
                os.kill(pid, signal.SIGTERM)
                reaped_pids.append(pid)
            except ProcessLookupError:
                reaped_pids.append(pid)
            except PermissionError as exc:
                log_msg(f"Gagal menghentikan PID {pid}: {exc}", "ERROR")

    # Bersihkan file daemon/hub_<port>.json dan crashes/crash_<pid>_*.log milik proses yang sudah mati
    active_ports = {h.get("hub_port") for h in active_hubs if h.get("hub_port")}
    active_pids = {h["pid"] for h in active_hubs}
    cleaned_files: List[str] = []

    if auto_heal and AGY_DAEMON_DIR.is_dir():
        for hub_file in AGY_DAEMON_DIR.glob("hub_*.json"):
            m = re.match(r"hub_(\d+)\.json$", hub_file.name)
            if not m:
                continue
            port = int(m.group(1))
            if active_ports and port not in active_ports:
                try:
                    hub_file.unlink()
                    cleaned_files.append(hub_file.name)
                except OSError:
                    pass

    if auto_heal and AGY_CRASHES_DIR.is_dir():
        for crash_file in AGY_CRASHES_DIR.glob("crash_*.log"):
            m = re.match(r"crash_(\d+)_.*\.log$", crash_file.name)
            if not m:
                continue
            cpid = int(m.group(1))
            try:
                if cpid not in active_pids and crash_file.stat().st_size == 0:
                    crash_file.unlink()
                    cleaned_files.append(crash_file.name)
            except OSError:
                pass

    return {
        "active_count": len(active_hubs),
        "orphan_detected": len(orphan_hubs),
        "reaped_pids": reaped_pids,
        "cleaned_files": cleaned_files,
        "active_hubs": active_hubs,
    }


def check_and_prune_logs(auto_heal: bool = True) -> Dict[str, Any]:
    """Periksa ukuran log di ~/.antigravity-ide-server dan pangkas jika > MAX_LOG_BYTES."""
    oversized_logs: List[Dict[str, Any]] = []
    truncated_logs: List[str] = []

    if not IDE_SERVER_DIR.is_dir():
        return {"oversized_count": 0, "truncated_logs": []}

    candidates: List[Path] = list(IDE_SERVER_DIR.glob(".*.log"))
    logs_data_dir = IDE_SERVER_DIR / "data" / "logs"
    if logs_data_dir.is_dir():
        candidates.extend(logs_data_dir.rglob("*.log"))

    for log_path in candidates:
        try:
            size = log_path.stat().st_size
        except OSError:
            continue
        if size > MAX_LOG_BYTES:
            size_mb = round(size / (1024 * 1024), 1)
            oversized_logs.append({"path": str(log_path), "size_mb": size_mb})
            if auto_heal:
                try:
                    # Simpan 256 KB terakhir agar konteks terbaru tidak hilang, lalu pangkas sisanya
                    with open(log_path, "rb") as fh:
                        fh.seek(max(0, size - 262144))
                        tail_bytes = fh.read()
                    with open(log_path, "wb") as fh:
                        fh.write(b"[TRUNCATED BY ANTIGRAVITY WATCHDOG]\n" + tail_bytes)
                    truncated_logs.append(f"{log_path.name} ({size_mb} MB)")
                    log_msg(f"Memangkas log raksasa {log_path} ({size_mb} MB -> 256 KB)", "WARN")
                except OSError as exc:
                    log_msg(f"Gagal memangkas {log_path}: {exc}", "ERROR")

    return {
        "oversized_count": len(oversized_logs),
        "truncated_logs": truncated_logs,
        "oversized_details": oversized_logs,
    }


def inspect_windows_main_log(prev_state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Periksa main.log terbaru di Windows Host (/mnt/c/.../Antigravity IDE/logs/)
    untuk mendeteksi kejadian `CodeWindow: detected unresponsive` atau `UnresponsiveSampleError`.
    """
    result: Dict[str, Any] = {
        "accessible": False,
        "latest_session_dir": None,
        "unresponsive_events": [],
        "last_unresponsive_ts": None,
        "new_incident_detected": False,
    }
    if not WIN_LOGS_ROOT.is_dir():
        return result

    session_dirs = sorted(
        [d for d in WIN_LOGS_ROOT.iterdir() if d.is_dir()],
        key=lambda d: d.name,
        reverse=True,
    )
    if not session_dirs:
        return result

    latest_dir = session_dirs[0]
    main_log = latest_dir / "main.log"
    if not main_log.is_file():
        return result

    result["accessible"] = True
    result["latest_session_dir"] = latest_dir.name

    try:
        lines = main_log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return result

    events: List[str] = []
    for line in lines:
        if "CodeWindow: detected unresponsive" in line or "UnresponsiveSampleError" in line:
            events.append(line.strip())

    result["unresponsive_events"] = events[-10:]
    if events:
        # Ambil timestamp di awal baris: "2026-11-18 07:17:27.413 [error] ..."
        last_line = events[-1]
        m_ts = re.match(r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d+)", last_line)
        last_ts = m_ts.group(1) if m_ts else last_line[:23]
        result["last_unresponsive_ts"] = last_ts

        prev_last_ts = (
            prev_state.get("windows_host", {}).get("last_unresponsive_ts")
            if isinstance(prev_state, dict)
            else None
        )
        # Hanya tandai sebagai insiden baru jika prev_state sudah pernah merekam baseline
        if prev_last_ts and prev_last_ts != last_ts:
            result["new_incident_detected"] = True

    return result


def run_watchdog(auto_heal: bool = True) -> Dict[str, Any]:
    """Jalankan seluruh pemeriksaan Antigravity Watchdog dan kembalikan ringkasan JSON."""
    prev_state = load_previous_state()
    procs = scan_antigravity_processes()
    hub_report = reap_orphan_hubs(procs, auto_heal=auto_heal)
    log_report = check_and_prune_logs(auto_heal=auto_heal)
    win_report = inspect_windows_main_log(prev_state)

    # Evaluasi kesehatan memori
    warnings: List[str] = []
    for exthost in procs["extension_host"]:
        if exthost["rss_mb"] > WARN_EXTHOST_RSS_MB:
            warnings.append(
                f"extensionHost PID {exthost['pid']} menggunakan RAM tinggi ({exthost['rss_mb']} MB > {WARN_EXTHOST_RSS_MB} MB)"
            )

    for hub in hub_report["active_hubs"]:
        if hub["rss_mb"] > WARN_AGY_HUB_RSS_MB:
            warnings.append(
                f"agy --hub PID {hub['pid']} menggunakan RAM tinggi ({hub['rss_mb']} MB > {WARN_AGY_HUB_RSS_MB} MB)"
            )

    if hub_report["reaped_pids"]:
        warnings.append(
            f"Berhasil menghentikan {len(hub_report['reaped_pids'])} proses orphan agy --hub: {hub_report['reaped_pids']}"
        )

    if log_report["truncated_logs"]:
        warnings.append(
            f"Memangkas log raksasa: {', '.join(log_report['truncated_logs'])}"
        )

    if win_report["new_incident_detected"]:
        msg = (
            f"Terdeteksi UI freeze baru di Windows Host (CodeWindow unresponsive) "
            f"pada {win_report['last_unresponsive_ts']}"
        )
        warnings.append(msg)
        trigger_alert(
            service="antigravity-ide",
            status="warning",
            message=msg,
            details={
                "session_dir": win_report["latest_session_dir"],
                "last_unresponsive_ts": win_report["last_unresponsive_ts"],
                "reaped_orphan_pids": hub_report["reaped_pids"],
            },
        )

    # Tentukan status keseluruhan Antigravity
    # Catatan: Saat tidak ada sesi IDE yang sedang dibuka pengguna, active_count == 0 adalah normal (idle).
    status = "healthy"
    if warnings:
        status = "healed" if (hub_report["reaped_pids"] or log_report["truncated_logs"]) else "warning"

    report: Dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "status": status,
        "ide_active": len(procs["ide_server"]) > 0 or len(hub_report["active_hubs"]) > 0,
        "processes": {
            "ide_server_count": len(procs["ide_server"]),
            "extension_host_count": len(procs["extension_host"]),
            "extension_host_rss_mb": sum(p["rss_mb"] for p in procs["extension_host"]),
            "active_hub_count": hub_report["active_count"],
            "active_hub_ports": [h.get("hub_port") for h in hub_report["active_hubs"]],
            "active_hub_rss_mb": round(sum(h["rss_mb"] for h in hub_report["active_hubs"]), 1),
        },
        "self_healing": {
            "orphan_hubs_detected": hub_report["orphan_detected"],
            "reaped_pids": hub_report["reaped_pids"],
            "cleaned_daemon_files": hub_report["cleaned_files"],
            "truncated_logs": log_report["truncated_logs"],
        },
        "windows_host": win_report,
        "warnings": warnings,
    }

    save_state(report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Antigravity IDE & WSL Runtime Watchdog")
    parser.add_argument("--no-heal", action="store_true", help="Hanya periksa tanpa terminasi orphan/truncate log")
    parser.add_argument("--json", action="store_true", help="Cetak output dalam format JSON")
    args = parser.parse_args()

    report = run_watchdog(auto_heal=not args.no_heal)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        log_msg(
            f"Antigravity Watchdog selesai: status={report['status']}, "
            f"active_hubs={report['processes']['active_hub_count']}, "
            f"reaped_orphans={len(report['self_healing']['reaped_pids'])}, "
            f"cleaned_files={len(report['self_healing']['cleaned_daemon_files'])}"
        )
        for w in report["warnings"]:
            log_msg(f"WARNING: {w}", "WARN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
