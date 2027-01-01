#!/usr/bin/env python3
"""
MCP Unified Hybrid Health Monitor (Tier 1 Deterministic + Tier 2 MAF OpenRouter Triage)
- Memantau seluruh layanan infrastruktur kritis, `mcp-ai-orchestrator` (:8001 MAF),
  serta seluruh 11 server modular secara dinamis dari `config/modular-servers.json` (SSOT).
- Menghasilkan laporan siap tindak lanjut di `storage/reports/health_incident_latest.md`.
- Menjalankan triase AI Tier 2 via MAF OpenRouter hanya saat ada jejak error di log.
- Mengirim maksimal 1 Digest Konsolidasi per transisi siklus via `scripts/ops/mcp_alert.py`
  (patuh kebijakan anti-blokir Baileys K1-K7).
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    Path("/home/aseps/MCP"),
)
if str(MCP_ROOT) not in sys.path:
    sys.path.insert(0, str(MCP_ROOT))

CONFIG_DIR = MCP_ROOT / "config"
MODULAR_MANIFEST = CONFIG_DIR / "modular-servers.json"
LOG_DIR = MCP_ROOT / "logs"
REPORT_DIR = MCP_ROOT / "storage" / "reports"
HEALTH_LOG = LOG_DIR / "health_monitor.log"
ALERT_LOG = LOG_DIR / "health_alerts.log"
STATUS_FILE = LOG_DIR / "health_status.json"
INCIDENT_REPORT_FILE = REPORT_DIR / "health_incident_latest.md"

# Layanan infrastruktur & orkestrator kritis non-modular
BASE_CRITICAL_SERVICES: Dict[str, Dict[str, Any]] = {
    "mcp-ai-orchestrator": {
        "port": 8001,
        "type": "http",
        "health_path": "/health",
        "auto_restart": False,
    },
    "postgresql-main": {"port": 5432, "type": "tcp", "auto_restart": False},
    "postgresql-secondary": {"port": 5433, "type": "tcp", "auto_restart": False},
    "redis": {"port": 6379, "type": "tcp", "auto_restart": False},
    "ollama": {"port": 11434, "type": "tcp", "auto_restart": False},
    "whatsapp-bot-ai": {"port": 3001, "type": "http", "health_path": "/health", "auto_restart": False},
}

# Server modular yang dipromosikan ke tier CRITICAL
CRITICAL_MODULAR_SERVICES = {"mcp-core-server", "mcp-legal-server"}

# Layanan aplikasi pendukung non-modular
BASE_OPTIONAL_SERVICES: Dict[str, Dict[str, Any]] = {
    "korespondensi-server": {"port": 8082, "type": "http", "health_path": "/api/health"},
    "korespondensi-vite": {"port": 3005, "type": "http", "health_path": "/", "auto_restart": False},
    "ghs-keuangan-api": {
        "port": 8088,
        "type": "http",
        "health_path": "/health",
        "auto_restart": True,
    },
    "ghs-keuangan-frontend": {
        "port": 3008,
        "type": "http",
        "health_path": "/",
        "auto_restart": True,
    },
    "rust-crawler": {"port": 8110, "type": "http", "health_path": "/health"},
    "mcp-task-manager": {
        "port": 8112,
        "type": "http",
        "health_path": "/health",
        "auto_restart": True,
    },
    "satria-mcp": {"port": 8107, "type": "http", "health_path": "/health"},
    "librechat-web": {"port": 3080, "type": "http", "health_path": "/"},
    "satria-librechat-rag": {"port": 8109, "type": "http", "health_path": "/health"},
    "satria-librechat-pgvector": {"port": 5434, "type": "tcp"},
    "librechat-mongodb": {"port": 27017, "type": "tcp"},
}

BASE_USER_UNIT_TARGETS: Dict[str, Dict[str, Any]] = {
    "ghs-keuangan-tunnel": {
        "unit": "ghs-keuangan-tunnel.service",
        "auto_restart": True,
    }
}

SERVICE_REMEDIATION_HINTS: Dict[str, Dict[str, str]] = {
    "mcp-ai-orchestrator": {
        "ops_mode": "unit",
        "unit": "mcp-ai-orchestrator.service",
        "log": "logs/mcp-orchestrator-server.log",
        "action": "sudo systemctl restart mcp-ai-orchestrator.service",
    },
    "postgresql-main": {
        "ops_mode": "docker",
        "action": "docker ps -a --filter name=mcp-pg && docker start mcp-pg",
    },
    "postgresql-secondary": {
        "ops_mode": "unit",
        "unit": "postgresql.service",
        "action": "pg_lsclusters && sudo systemctl restart postgresql",
    },
    "redis": {
        "ops_mode": "docker",
        "action": "docker ps -a --filter name=mcp-redis && docker start mcp-redis",
    },
    "ollama": {
        "ops_mode": "unit",
        "unit": "ollama.service",
        "action": "sudo systemctl restart ollama",
    },
    "korespondensi-server": {
        "ops_mode": "unit",
        "unit": "korespondensi-server.service",
        "log": "workspace/korespondensi-server/server.log",
        "action": "sudo systemctl restart korespondensi-server.service",
    },
    "korespondensi-vite": {
        "ops_mode": "runner",
        "action": "cd workspace/korespondensi-server/frontend && nohup npm run dev > /tmp/korespondensi-vite.log 2>&1 &",
    },
    "ghs-keuangan-api": {
        "ops_mode": "user_unit",
        "unit": "ghs-keuangan-backend.service",
        "action": "systemctl --user restart ghs-keuangan-backend.service",
    },
    "ghs-keuangan-frontend": {
        "ops_mode": "user_unit",
        "unit": "ghs-keuangan-frontend.service",
        "action": "systemctl --user restart ghs-keuangan-frontend.service",
        "install_action": (
            "Pasang infrastructure/systemd/ghs-keuangan-frontend.service ke "
            "~/.config/systemd/user/, lalu jalankan systemctl --user daemon-reload "
            "dan systemctl --user enable --now ghs-keuangan-frontend.service."
        ),
    },
    "ghs-keuangan-tunnel": {
        "ops_mode": "user_unit",
        "unit": "ghs-keuangan-tunnel.service",
        "action": "systemctl --user restart ghs-keuangan-tunnel.service",
    },
    "whatsapp-bot-ai": {
        "ops_mode": "unit",
        "unit": "whatsapp-bot-ai.service",
        "action": "Periksa storage/state/wa_gateway_hold.json & curl -s http://127.0.0.1:3001/health (rujuk skill wa-gateway-operations)",
    },
    "rust-crawler": {
        "ops_mode": "user_unit",
        "unit": "rust-crawler.service",
        "action": "systemctl --user restart rust-crawler.service",
    },
    "mcp-task-manager": {
        "ops_mode": "user_unit",
        "unit": "mcp-task-manager.service",
        "log": "logs/task_manager.log",
        "action": "systemctl --user restart mcp-task-manager.service",
        "install_action": (
            "Pasang infrastructure/systemd/mcp-task-manager.service ke "
            "~/.config/systemd/user/, lalu jalankan systemctl --user daemon-reload "
            "dan systemctl --user enable --now mcp-task-manager.service."
        ),
    },
    "satria-mcp": {
        "ops_mode": "runner",
        "action": "ss -tulpn | grep 8107",
    },
    "librechat-web": {
        "ops_mode": "runner",
        "action": "ss -tulpn | grep 3080",
    },
    "satria-librechat-rag": {
        "ops_mode": "runner",
        "action": "ss -tulpn | grep 8109",
    },
    "satria-librechat-pgvector": {
        "ops_mode": "docker",
        "action": "ss -tulpn | grep 5434",
    },
    "librechat-mongodb": {
        "ops_mode": "docker",
        "action": "ss -tulpn | grep 27017",
    },
}


def log_message(message: str, level: str = "INFO") -> None:
    """Tulis baris log ke logs/health_monitor.log dan stdout."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] [{level}] {message}"
    print(log_entry)
    with open(HEALTH_LOG, "a", encoding="utf-8") as handle:
        handle.write(log_entry + "\n")


def check_port(host: str, port: int, timeout: float = 3.0) -> bool:
    """Periksa apakah port TCP listening."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            return sock.connect_ex((host, port)) == 0
    except Exception:
        return False


def check_http_json(
    host: str, port: int, path: str = "/health", timeout: float = 5.0
) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Periksa endpoint HTTP dan parse body JSON bila tersedia."""
    try:
        url = f"http://{host}:{port}{path}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False, None
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw)
                return True, parsed if isinstance(parsed, dict) else None
            except Exception:
                return True, None
    except Exception:
        return False, None


def check_systemd_service(service_name: str) -> bool:
    """Periksa apakah unit systemd berstatus active."""
    try:
        result = subprocess.run(
            ["systemctl", "is-active", service_name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip() == "active"
    except Exception:
        return False


def _user_systemd_environment() -> Dict[str, str]:
    """Siapkan bus systemd user untuk pemanggilan dari cron tanpa sesi login."""
    env = os.environ.copy()
    runtime_dir = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if Path(runtime_dir).is_dir():
        env["XDG_RUNTIME_DIR"] = runtime_dir
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime_dir}/bus")
    return env


def check_user_systemd_service(service_name: str) -> bool:
    """Periksa apakah unit systemd user sedang active."""
    try:
        result = subprocess.run(
            ["systemctl", "--user", "is-active", service_name],
            capture_output=True,
            text=True,
            timeout=5,
            env=_user_systemd_environment(),
        )
        return result.returncode == 0 and result.stdout.strip() == "active"
    except (OSError, subprocess.SubprocessError):
        return False


def check_user_systemd_unit_installed(service_name: str) -> Optional[bool]:
    """Bedakan unit hilang, terpasang, dan kegagalan membaca systemd user."""
    try:
        result = subprocess.run(
            [
                "systemctl",
                "--user",
                "show",
                service_name,
                "--property=LoadState",
                "--value",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            env=_user_systemd_environment(),
        )
        load_state = result.stdout.strip()
        if load_state == "not-found":
            return False
        if result.returncode == 0 and load_state == "loaded":
            return True
        return None
    except (OSError, subprocess.SubprocessError):
        return None


def check_antigravity_watchdog() -> Dict[str, Any]:
    """Jalankan Antigravity IDE & WSL Runtime Watchdog."""
    try:
        watchdog_script = MCP_ROOT / "scripts" / "ops" / "antigravity_watchdog.py"
        if not watchdog_script.is_file():
            return {"status": "healthy", "note": "watchdog script not found"}
        res = subprocess.run(
            [sys.executable, str(watchdog_script), "--json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0 and res.stdout.strip():
            return json.loads(res.stdout)
        return {"status": "warning", "error": res.stderr.strip()}
    except Exception as exc:
        return {"status": "warning", "error": str(exc)}


def load_previous_status() -> Dict[str, Any]:
    """Baca logs/health_status.json sebelumnya untuk deteksi transisi status."""
    if not STATUS_FILE.is_file():
        return {}
    try:
        data = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_modular_manifest(manifest_path: Path = MODULAR_MANIFEST) -> Dict[str, Dict[str, Any]]:
    """Muat seluruh server modular dari config/modular-servers.json (SSOT) keyed by service name."""
    if not manifest_path.is_file():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return {
            s["service"]: s
            for s in data.get("servers", [])
            if isinstance(s, dict) and s.get("service") and s.get("port")
        }
    except Exception:
        return {}


def build_service_targets(
    manifest_map: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Gabungkan target dasar dengan seluruh 11 server modular dari manifest SSOT."""
    critical = dict(BASE_CRITICAL_SERVICES)
    optional = dict(BASE_OPTIONAL_SERVICES)

    for svc_name, spec in manifest_map.items():
        probe_timeout = float(spec.get("health_probe_timeout_seconds", 8.0))
        cfg = {
            "port": int(spec["port"]),
            "type": "http",
            "health_path": "/health",
            "probe_timeout": probe_timeout,
            "auto_restart": spec.get("ops_mode") == "runner",
        }
        if svc_name in CRITICAL_MODULAR_SERVICES:
            critical[svc_name] = cfg
        else:
            optional[svc_name] = cfg

    return critical, optional


def _read_log_tail(rel_log_path: Optional[str], max_lines: int = 12) -> Tuple[List[str], List[str], bool]:
    """Baca ekor log untuk cuplikan laporan (12 baris) & konteks triase AI (60 baris)."""
    if not rel_log_path:
        return [], [], False
    log_path = MCP_ROOT / rel_log_path
    if not log_path.is_file():
        return [], [], False
    try:
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        context_tail = lines[-60:]
        short_tail = lines[-max_lines:]
        has_error = any(
            marker in line
            for line in lines[-40:]
            for marker in ("Traceback", "Error:", "Exception:", "FATAL", "CRITICAL", "ModuleNotFoundError")
        )
        return short_tail, context_tail, has_error
    except Exception:
        return [], [], False


def diagnose_service(
    service: str,
    port: int,
    port_ok: bool,
    http_ok: Optional[bool],
    health_data: Optional[Dict[str, Any]],
    manifest_map: Dict[str, Dict[str, Any]],
    enable_ai_triage: bool = True,
    force_ai_triage: bool = False,
    user_unit_installed: Optional[bool] = None,
) -> Dict[str, Any]:
    """Susun diagnosis deterministik + triase AI Tier 2 (on-demand) untuk service bermasalah."""
    spec = manifest_map.get(service)
    hint = SERVICE_REMEDIATION_HINTS.get(service, {})
    ops_mode = (spec.get("ops_mode") if spec else None) or hint.get("ops_mode", "unknown")
    rel_log = (spec.get("log") if spec else None) or hint.get("log")
    if ops_mode == "user_unit" and user_unit_installed is None:
        user_unit_installed = check_user_systemd_unit_installed(
            hint.get("unit") or f"{service}.service"
        )
    short_tail, context_tail, has_error = _read_log_tail(rel_log)

    if service == "mcp-ai-orchestrator" and port_ok and http_ok and isinstance(health_data, dict):
        issue = (
            f"Endpoint :8001 hidup namun runtime={health_data.get('runtime')} / "
            f"status={health_data.get('status')} tidak memenuhi kontrak MAF."
        )
    elif service in manifest_map and port_ok and http_ok and isinstance(health_data, dict):
        expected_tools = manifest_map[service].get("expected_tools")
        tools_avail = health_data.get("tools_available")
        issue = (
            f"Kontrak modular `{service}` tidak sesuai: status={health_data.get('status')}, "
            f"tools_available={tools_avail} (expected={expected_tools})."
        )
    elif ops_mode == "user_unit" and user_unit_installed is False:
        unit_name = hint.get("unit") or f"{service}.service"
        issue = f"Unit systemd user `{unit_name}` belum terpasang; port {port} tidak listening."
    elif ops_mode == "user_unit" and user_unit_installed is None:
        unit_name = hint.get("unit") or f"{service}.service"
        issue = f"Status unit systemd user `{unit_name}` tidak dapat diverifikasi."
    elif port_ok and http_ok is False:
        issue = f"Port {port} aktif, tetapi endpoint health gagal merespons HTTP 200."
    elif has_error:
        issue = "Proses mati dan ditemukan jejak error/traceback pada log terakhir."
    elif ops_mode == "user_unit":
        unit_name = hint.get("unit") or f"{service}.service"
        unit_active = check_user_systemd_service(unit_name)
        issue = (
            f"Port {port} tidak listening; unit systemd user `{unit_name}` "
            f"status={'active' if unit_active else 'inactive/failed'}."
        )
    elif ops_mode == "runner":
        issue = (
            "Proses runner tidak aktif (berhenti bersih / setelah restart sistem; "
            "tidak dikelola auto-start oleh systemd)."
        )
    elif ops_mode == "unit":
        unit_name = hint.get("unit") or f"{service}.service"
        unit_active = check_systemd_service(unit_name)
        issue = f"Unit systemd `{unit_name}` status={'active' if unit_active else 'inactive/failed'}."
    else:
        issue = f"Port {port} tidak listening."

    if spec and ops_mode == "runner":
        server_id = str(spec["id"])
        action = f"python3 scripts/ops/mcp_servers.py start {server_id}"
    elif spec and ops_mode == "unit":
        action = f"sudo systemctl restart {service}.service"
    elif ops_mode == "user_unit":
        if user_unit_installed is True:
            action = hint.get("action", f"systemctl --user restart {service}.service")
        elif user_unit_installed is False:
            action = hint.get(
                "install_action",
                f"Pasang unit systemd user `{hint.get('unit', service + '.service')}` terlebih dahulu.",
            )
        else:
            action = "Periksa koneksi ke systemd --user sebelum mencoba pemulihan."
    else:
        action = hint.get("action", f"ss -tulpn | grep {port}")

    diag: Dict[str, Any] = {
        "ops_mode": ops_mode,
        "server_id": spec["id"] if spec else None,
        "root_cause": issue,
        "log_path": rel_log,
        "log_tail": short_tail,
        "has_error_in_log": has_error,
        "recommended_action": action,
    }

    if enable_ai_triage and (has_error or force_ai_triage) and context_tail:
        try:
            from scripts.ops.health_triage_ai import triage_incident_with_openrouter

            ai_res = triage_incident_with_openrouter(
                service=service,
                port=port,
                root_cause=issue,
                log_lines=context_tail,
                force=force_ai_triage,
            )
            if ai_res:
                diag["ai_triage"] = ai_res
        except Exception:
            pass

    return diag


def _evaluate_target(
    service: str,
    config: Dict[str, Any],
    fail_status: str,
    manifest_map: Dict[str, Dict[str, Any]],
    enable_ai_triage: bool,
    force_ai_triage: bool,
) -> Dict[str, Any]:
    """Evaluasi kesehatan satu service target (TCP + HTTP JSON kontrak)."""
    port = int(config["port"])
    port_ok = check_port("127.0.0.1", port)
    health_path = config.get("health_path")
    is_http = config.get("type") == "http" and bool(health_path)
    http_ok: Optional[bool] = None
    health_payload: Optional[Dict[str, Any]] = None

    if is_http:
        if port_ok:
            probe_timeout = float(config.get("probe_timeout", 5.0))
            http_ok, health_payload = check_http_json(
                "127.0.0.1", port, path=str(health_path), timeout=probe_timeout
            )
        else:
            http_ok = False

    contract_ok = True
    if service == "mcp-ai-orchestrator" and http_ok and isinstance(health_payload, dict):
        contract_ok = (
            health_payload.get("status") == "ok" and health_payload.get("runtime") == "maf"
        )
    elif service in manifest_map and http_ok and isinstance(health_payload, dict):
        expected_tools = manifest_map[service].get("expected_tools")
        tools_avail = health_payload.get("tools_available")
        status_ok = health_payload.get("status") == "ok"
        tools_ok = (
            expected_tools is None
            or tools_avail is None
            or tools_avail == expected_tools
        )
        contract_ok = status_ok and tools_ok

    is_healthy = port_ok and (http_ok is not False) and contract_ok
    status = "healthy" if is_healthy else fail_status

    entry: Dict[str, Any] = {
        "port": port,
        "port_ok": port_ok,
        "http_ok": http_ok,
        "status": status,
    }
    if is_http:
        entry["health_path"] = str(health_path)
    if service == "mcp-ai-orchestrator" and isinstance(health_payload, dict):
        entry["health_data"] = {
            "runtime": health_payload.get("runtime"),
            "mcp_bridge_tools": (health_payload.get("checks") or {}).get("mcp_bridge_tools"),
        }
    elif service in manifest_map and isinstance(health_payload, dict):
        entry["health_data"] = {
            "tools_available": health_payload.get("tools_available"),
            "expected_tools": manifest_map[service].get("expected_tools"),
        }
    if "auto_restart" in config:
        entry["auto_restart"] = bool(config["auto_restart"])

    if not is_healthy:
        hint = SERVICE_REMEDIATION_HINTS.get(service, {})
        user_unit_installed = None
        if hint.get("ops_mode") == "user_unit":
            unit_name = hint.get("unit") or f"{service}.service"
            user_unit_installed = check_user_systemd_unit_installed(unit_name)
            entry["unit"] = unit_name
            entry["unit_installed"] = user_unit_installed
        entry["diagnosis"] = diagnose_service(
            service=service,
            port=port,
            port_ok=port_ok,
            http_ok=http_ok,
            health_data=health_payload,
            manifest_map=manifest_map,
            enable_ai_triage=enable_ai_triage,
            force_ai_triage=force_ai_triage,
            user_unit_installed=user_unit_installed,
        )
    return entry


def _evaluate_user_unit_target(service: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluasi status unit systemd user tanpa mengasumsikan port lokal."""
    unit = str(config["unit"])
    unit_installed = check_user_systemd_unit_installed(unit)
    unit_active = unit_installed is True and check_user_systemd_service(unit)
    entry: Dict[str, Any] = {
        "unit": unit,
        "unit_installed": unit_installed,
        "unit_active": unit_active,
        "status": "healthy" if unit_active else "warning",
        "auto_restart": bool(config.get("auto_restart", False)),
    }
    if not unit_active:
        if unit_installed is False:
            root_cause = f"Unit systemd user `{unit}` belum terpasang."
            action = f"Pasang unit systemd user `{unit}` terlebih dahulu."
        elif unit_installed is None:
            root_cause = f"Status unit systemd user `{unit}` tidak dapat diverifikasi."
            action = "Periksa koneksi ke systemd --user sebelum mencoba pemulihan."
        else:
            root_cause = f"Unit systemd user `{unit}` tidak berstatus active."
            action = f"systemctl --user restart {unit}"
        entry["diagnosis"] = {
            "ops_mode": "user_unit",
            "root_cause": root_cause,
            "recommended_action": action,
        }
    return entry


def run_health_check(
    enable_ai_triage: bool = True,
    force_ai_triage: bool = False,
) -> Dict[str, Any]:
    """Jalankan pemeriksaan menyeluruh (infrastruktur + :8001 MAF + 11 modular servers + watchdog)."""
    manifest_map = load_modular_manifest()
    crit_targets, opt_targets = build_service_targets(manifest_map)

    results: Dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "check_type": "tier1_hybrid_monitoring",
        "modular_fleet_total": len(manifest_map),
        "critical": {},
        "optional": {},
        "antigravity_runtime": {},
        "summary": {"healthy": 0, "warning": 0, "critical": 0},
    }

    for service, config in crit_targets.items():
        entry = _evaluate_target(
            service, config, "critical", manifest_map, enable_ai_triage, force_ai_triage
        )
        results["critical"][service] = entry
        if entry["status"] == "healthy":
            results["summary"]["healthy"] += 1
        else:
            results["summary"]["critical"] += 1

    for service, config in opt_targets.items():
        entry = _evaluate_target(
            service, config, "warning", manifest_map, enable_ai_triage, force_ai_triage
        )
        results["optional"][service] = entry
        if entry["status"] == "healthy":
            results["summary"]["healthy"] += 1
        else:
            results["summary"]["warning"] += 1

    for service, config in BASE_USER_UNIT_TARGETS.items():
        entry = _evaluate_user_unit_target(service, config)
        results["optional"][service] = entry
        if entry["status"] == "healthy":
            results["summary"]["healthy"] += 1
        else:
            results["summary"]["warning"] += 1

    ag_report = check_antigravity_watchdog()
    ag_status = ag_report.get("status", "healthy")
    normalized_ag_status = "healthy" if ag_status in ("healthy", "healed") else "warning"
    results["antigravity_runtime"] = ag_report
    results["optional"]["antigravity-runtime"] = {
        "port": (ag_report.get("processes", {}).get("active_hub_ports") or [None])[0],
        "port_ok": True,
        "status": normalized_ag_status,
        "active_hubs": ag_report.get("processes", {}).get("active_hub_count", 0),
        "reaped_orphans": ag_report.get("self_healing", {}).get("reaped_pids", []),
        "warnings": ag_report.get("warnings", []),
    }
    if normalized_ag_status == "healthy":
        results["summary"]["healthy"] += 1
    else:
        results["summary"]["warning"] += 1

    return results


def collect_findings(results: Dict[str, Any]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """Kumpulkan seluruh temuan non-healthy secara terurut (CRITICAL lebih dulu)."""
    findings: List[Tuple[str, str, Dict[str, Any]]] = []
    for level_key, level_label in (("critical", "CRITICAL"), ("optional", "WARNING")):
        for service, data in results.get(level_key, {}).items():
            if isinstance(data, dict) and data.get("status") != "healthy":
                findings.append((level_label, service, data))
    return findings


def write_incident_report(results: Dict[str, Any], report_file: Path = INCIDENT_REPORT_FILE) -> None:
    """Tulis laporan insiden & tindak lanjut Markdown ke storage/reports/health_incident_latest.md."""
    report_file.parent.mkdir(parents=True, exist_ok=True)
    findings = collect_findings(results)
    ts = results.get("timestamp", datetime.now().isoformat())
    summary = results.get("summary", {})

    lines = [
        "# Laporan Insiden & Tindak Lanjut Kesehatan MCP",
        "",
        f"- **Waktu Pemeriksaan:** `{ts}`",
        (
            f"- **Ringkasan:** `{summary.get('healthy', 0)}` healthy · "
            f"`{summary.get('warning', 0)}` warning · "
            f"`{summary.get('critical', 0)}` critical"
        ),
        f"- **Status:** {'✅ ALL HEALTHY' if not findings else '⚠️ ACTION REQUIRED'}",
        "",
        "## Status Aplikasi Web",
        "",
        "| Service | Status | Endpoint / Unit |",
        "| :--- | :--- | :--- |",
    ]

    web_service_names = (
        "korespondensi-server",
        "korespondensi-vite",
        "ghs-keuangan-api",
        "ghs-keuangan-frontend",
        "ghs-keuangan-tunnel",
    )
    for service in web_service_names:
        data = results.get("critical", {}).get(service) or results.get("optional", {}).get(service)
        if not isinstance(data, dict):
            continue
        endpoint = f":{data['port']}" if data.get("port") else data.get("unit", "-")
        lines.append(f"| `{service}` | `{data.get('status', 'unknown')}` | `{endpoint}` |")
    lines.append("")

    if not findings:
        lines.extend([
            "Semua layanan infrastruktur, aplikasi web, orkestrator MAF (`:8001`), dan fleet modular MCP terpantau sehat.",
            "",
        ])
        report_file.write_text("\n".join(lines), encoding="utf-8")
        return

    lines.extend([
        "## Ringkasan Temuan",
        "",
        "| Level | Service | Port | Mode | Diagnosis Singkat | Perintah Pemulihan |",
        "| :--- | :--- | :---: | :---: | :--- | :--- |",
    ])
    modular_runner_ids: List[str] = []
    for level_label, service, data in findings:
        diag = data.get("diagnosis", {})
        action = diag.get("recommended_action", "-")
        if diag.get("ops_mode") == "runner" and diag.get("server_id"):
            modular_runner_ids.append(str(diag["server_id"]))
        lines.append(
            f"| {level_label} | `{service}` | `{data.get('port', '-')}` | "
            f"`{diag.get('ops_mode', '-')}` | {diag.get('root_cause', '-')} | `{action}` |"
        )

    if len(modular_runner_ids) > 1:
        lines.extend([
            "",
            "## Pemulihan Cepat Massal (Modular Runner Non-Sudo)",
            "",
            "```bash",
            f"python3 scripts/ops/mcp_servers.py start {' '.join(modular_runner_ids)}",
            "```",
        ])

    lines.extend(["", "## Detail Temuan & Langkah Tindak Lanjut", ""])
    for idx, (level_label, service, data) in enumerate(findings, start=1):
        diag = data.get("diagnosis", {})
        lines.extend([
            f"### {idx}. `{service}` ({level_label} — Port `{data.get('port', '-')}`)",
            f"- **Mode Operasi:** `{diag.get('ops_mode', 'unknown')}`",
            f"- **Diagnosis Tier 1:** {diag.get('root_cause', '-')}",
            "- **Perintah Tindak Lanjut:**",
            "  ```bash",
            f"  {diag.get('recommended_action', '-')}",
            "  ```",
        ])
        ai_triage = diag.get("ai_triage")
        if isinstance(ai_triage, dict) and ai_triage.get("analysis"):
            cache_tag = " *(cached)*" if ai_triage.get("cached") else ""
            lines.extend([
                f"- **Analisis AI Tier 2 (MAF OpenRouter — `{ai_triage.get('model', '-')}`){cache_tag}:**",
                "",
                *[f"  > {ln}" for ln in str(ai_triage["analysis"]).splitlines()],
                "",
            ])
        if diag.get("log_path"):
            lines.append(f"- **Berkas Log:** `{diag['log_path']}`")
        if diag.get("log_tail"):
            lines.extend([
                "- **Cuplikan Log Terakhir:**",
                "  ```text",
                *[f"  {ln}" for ln in diag["log_tail"]],
                "  ```",
            ])
        lines.append("")

    report_file.write_text("\n".join(lines), encoding="utf-8")


def save_status(results: Dict[str, Any]) -> None:
    """Simpan status JSON terbaru ke logs/health_status.json."""
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        STATUS_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")
    except Exception as exc:
        log_message(f"Failed to save status: {exc}", "ERROR")


def extract_unhealthy_set(status_payload: Dict[str, Any]) -> Dict[str, str]:
    """Ekstrak peta {service: status} untuk semua service yang tidak sehat."""
    out: Dict[str, str] = {}
    if not isinstance(status_payload, dict):
        return out
    for section in ("critical", "optional"):
        sec_data = status_payload.get(section, {})
        if isinstance(sec_data, dict):
            for svc, info in sec_data.items():
                if isinstance(info, dict) and info.get("status") not in (None, "healthy"):
                    out[svc] = str(info["status"])
    return out


def send_consolidated_digest(
    prev_results: Dict[str, Any],
    curr_results: Dict[str, Any],
) -> bool:
    """
    Kirim MAKSIMAL 1 pesan Digest Konsolidasi per transisi siklus melalui `scripts/ops/mcp_alert.py`.
    Mencegah ledakan pesan per-service yang melanggar `perRecipientCap=2` Baileys K1-K7.
    """
    prev_bad = extract_unhealthy_set(prev_results)
    curr_bad = extract_unhealthy_set(curr_results)

    if prev_bad == curr_bad:
        return False

    alert_script = MCP_ROOT / "scripts" / "ops" / "mcp_alert.py"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary = curr_results.get("summary", {})

    if not curr_bad and prev_bad:
        recovered_list = ", ".join(sorted(prev_bad.keys()))
        overall_status = "recovered"
        headline = (
            f"Seluruh layanan kembali SEHAT ({summary.get('healthy', 0)}/0/0). "
            f"Pulih: {recovered_list}"
        )
        details: Dict[str, Any] = {
            "findings_key": f"recovered:{recovered_list}",
            "report_path": "storage/reports/health_incident_latest.md",
        }
    else:
        findings_list = collect_findings(curr_results)
        overall_status = "critical" if summary.get("critical", 0) > 0 else "warning"
        headline = (
            f"{summary.get('healthy', 0)} healthy, {summary.get('warning', 0)} warning, "
            f"{summary.get('critical', 0)} critical."
        )
        structured_findings = []
        ai_notes = []
        for lvl, svc, info in findings_list:
            diag = info.get("diagnosis", {})
            structured_findings.append({
                "level": lvl,
                "service": svc,
                "root_cause": diag.get("root_cause", "-"),
                "recommended_action": diag.get("recommended_action", "-"),
            })
            ai_t = diag.get("ai_triage")
            if isinstance(ai_t, dict) and ai_t.get("analysis"):
                ai_notes.append(f"[{svc}] {ai_t['analysis']}")
        findings_key = "|".join(f"{k}:{v}" for k, v in sorted(curr_bad.items()))
        details = {
            "findings_key": findings_key,
            "findings": structured_findings,
            "ai_triage_summary": "\n".join(ai_notes)[:600] if ai_notes else None,
            "report_path": "storage/reports/health_incident_latest.md",
        }

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(ALERT_LOG, "a", encoding="utf-8") as handle:
        handle.write(f"[{timestamp}] DIGEST ({overall_status.upper()}): {headline}\n")

    try:
        res = subprocess.run(
            [
                sys.executable,
                str(alert_script),
                "--service",
                "mcp-fleet-digest",
                "--status",
                overall_status,
                "--message",
                headline,
                "--details",
                json.dumps(details, ensure_ascii=False),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if res.returncode == 0:
            log_message(f"Consolidated digest processed ({overall_status.upper()})", "ALERT")
            return True
        log_message(f"Alert digest error: {res.stderr or res.stdout}", "ERROR")
    except Exception as exc:
        log_message(f"Failed to invoke mcp_alert.py: {exc}", "ERROR")
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="MCP Unified Hybrid Health Monitor")
    parser.add_argument("--no-alert", action="store_true", help="Lewati pengiriman digest alert WA/Telegram")
    parser.add_argument("--no-triage", action="store_true", help="Lewati triase AI Tier 2 OpenRouter")
    parser.add_argument("--force-triage", action="store_true", help="Paksa triase AI pada service tidak sehat yang punya log")
    parser.add_argument("--no-task-bridge", action="store_true", help="Lewati sinkronisasi ke Task Manager (:8112)")
    args = parser.parse_args()

    log_message("=" * 60)
    log_message("MCP Hybrid Health Monitor - Starting")
    log_message("=" * 60)

    prev_results = load_previous_status()
    results = run_health_check(
        enable_ai_triage=not args.no_triage,
        force_ai_triage=args.force_triage,
    )

    log_message(f"Health Check Summary: {results['summary']}")
    save_status(results)
    write_incident_report(results)

    if not args.no_task_bridge:
        try:
            from scripts.ops.health_task_bridge import sync_health_to_task_manager

            bridge_res = sync_health_to_task_manager(prev_results, results)
            if bridge_res.get("created_goals") or any(
                ev.get("ok") for ev in bridge_res.get("recovered_events") or []
            ):
                log_message(f"Task Manager bridge sync: {json.dumps(bridge_res)}", "INFO")
        except Exception as exc:
            log_message(f"Task Manager bridge failed safely: {exc}", "WARNING")

    for service, data in results["critical"].items():
        if data["status"] == "critical":
            log_message(f"CRITICAL: {service} is down!", "ERROR")
        else:
            log_message(f"OK: {service} is healthy", "INFO")

    for service, data in results["optional"].items():
        if data["status"] != "healthy":
            log_message(f"WARNING: {service} is not responding", "WARNING")
        else:
            log_message(f"OK: {service} is healthy", "INFO")

    if not args.no_alert:
        # Flush digest tertunda (bila ada dari malam hari) lalu proses transisi terbaru
        alert_script = MCP_ROOT / "scripts" / "ops" / "mcp_alert.py"
        if alert_script.is_file():
            subprocess.run(
                [sys.executable, str(alert_script), "--flush-pending"],
                capture_output=True,
                text=True,
                timeout=20,
            )
        send_consolidated_digest(prev_results, results)

    if results["summary"]["critical"] > 0:
        sys.exit(1)
    elif results["summary"]["warning"] > 0:
        sys.exit(2)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
