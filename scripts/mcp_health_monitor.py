#!/usr/bin/env python3
"""
MCP Unified Health Monitor - Tier 1: Automated Monitoring
Memeriksa kesehatan semua service MCP kritis setiap 5 menit.
Mengirim alert jika service down via Telegram/WhatsApp.

Author: Cline IDE Agent
Versi: 1.0
Terakhir Diperbarui: 2026-10-05
"""

import json
import sys
import socket
import subprocess
from datetime import datetime
from pathlib import Path

# Configuration
MCP_ROOT = Path("/home/aseps/MCP")
CONFIG_DIR = MCP_ROOT / "config"
LOG_DIR = MCP_ROOT / "logs"
HEALTH_LOG = LOG_DIR / "health_monitor.log"
ALERT_LOG = LOG_DIR / "health_alerts.log"
STATUS_FILE = LOG_DIR / "health_status.json"

# Critical services to monitor
CRITICAL_SERVICES = {
    "mcp-legal-server": {"port": 8019, "type": "http", "auto_restart": False},
    "postgresql-main": {"port": 5432, "type": "tcp", "auto_restart": True},
    "postgresql-secondary": {"port": 5433, "type": "tcp", "auto_restart": True},
    "redis": {"port": 6379, "type": "tcp", "auto_restart": True},
    "ollama": {"port": 11434, "type": "tcp", "auto_restart": False},
    "korespondensi-vite": {"port": 3005, "type": "http", "auto_restart": True},
    "whatsapp-bot-ai": {"port": 3001, "type": "tcp", "auto_restart": True},
}

# Optional services (alert only, no auto-restart)
OPTIONAL_SERVICES = {
    "korespondensi-server": {"port": 8082, "type": "http"},
    "dashtu-supd-ii-api": {"port": 8003, "type": "http"},
    "mcp-core-server": {"port": 8002, "type": "http"},
    "mcp-office-server": {"port": 8017, "type": "http"},
    "mcp-ula-server": {"port": 8018, "type": "http"},
}


def log_message(message, level="INFO"):
    """Write to health monitor log."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] [{level}] {message}"
    print(log_entry)
    
    with open(HEALTH_LOG, "a") as f:
        f.write(log_entry + "\n")


def check_port(host, port, timeout=3):
    """Check if a TCP port is listening."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False


def check_http(host, port, path="/health", timeout=5):
    """Check HTTP endpoint health."""
    try:
        import urllib.request
        url = f"http://{host}:{port}{path}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def check_mcp_unified_health():
    """Check MCP Unified SSE health via API."""
    try:
        import urllib.request
        url = "http://127.0.0.1:8000/health"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            return {
                "status": data.get("status", "unknown"),
                "tools_available": data.get("tools_available", 0),
                "ready": data.get("ready", False)
            }
    except Exception as e:
        return {"status": "error", "error": str(e)}


def check_systemd_service(service_name):
    """Check if a systemd service is active."""
    try:
        result = subprocess.run(
            ["systemctl", "is-active", service_name],
            capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip() == "active"
    except Exception:
        return False


def check_docker_container(container_name):
    """Check if a Docker container is running."""
    try:
        result = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
            capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip() == "true"
    except Exception:
        return False


def check_antigravity_watchdog():
    """Run Antigravity IDE & WSL Runtime Watchdog (reaps orphan agy --hub & checks UI freezes)."""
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
    except Exception as e:
        return {"status": "warning", "error": str(e)}


def load_previous_status():
    """Load previous health_status.json for state-transition alert deduplication."""
    if not STATUS_FILE.is_file():
        return {}
    try:
        with open(STATUS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def run_health_check():
    """Run comprehensive health check."""
    results = {
        "timestamp": datetime.now().isoformat(),
        "check_type": "tier1_monitoring",
        "critical": {},
        "optional": {},
        "antigravity_runtime": {},
        "summary": {"healthy": 0, "warning": 0, "critical": 0}
    }
    
    # Check critical services
    for service, config in CRITICAL_SERVICES.items():
        port_ok = check_port("127.0.0.1", config["port"])
        http_ok = True
        health_data = None
        
        if config["type"] == "http" and port_ok:
            http_ok = check_http("127.0.0.1", config["port"])
        
        if service == "mcp-unified-sse" and port_ok:
            health_data = check_mcp_unified_health()
        
        status = "healthy" if (port_ok and http_ok) else "critical"
        
        results["critical"][service] = {
            "port": config["port"],
            "port_ok": port_ok,
            "http_ok": http_ok if config["type"] == "http" else None,
            "health_data": health_data,
            "status": status,
            "auto_restart": config.get("auto_restart", False)
        }
        
        if status == "healthy":
            results["summary"]["healthy"] += 1
        else:
            results["summary"]["critical"] += 1
    
    # Check optional services
    for service, config in OPTIONAL_SERVICES.items():
        port_ok = check_port("127.0.0.1", config["port"])
        status = "healthy" if port_ok else "warning"
        
        results["optional"][service] = {
            "port": config["port"],
            "port_ok": port_ok,
            "status": status
        }
        
        if status == "healthy":
            results["summary"]["healthy"] += 1
        else:
            results["summary"]["warning"] += 1

    # Check Antigravity IDE & WSL Runtime Watchdog (dynamic port & orphan reaper)
    ag_report = check_antigravity_watchdog()
    ag_status = ag_report.get("status", "healthy")
    # Map 'healed' to 'healthy' for summary counters so self-healed orphans don't trigger false alarm exit code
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


def save_status(results):
    """Save health status to file."""
    try:
        with open(STATUS_FILE, "w") as f:
            json.dump(results, f, indent=2)
    except Exception as e:
        log_message(f"Failed to save status: {e}", "ERROR")


def send_alert(service, status, details):
    """Send alert via scripts/ops/mcp_alert.py script (WhatsApp/Telegram)."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Log alert
    with open(ALERT_LOG, "a") as f:
        f.write(f"[{timestamp}] {service}: {status}\n")
    
    # Call alert script (canonical path: scripts/ops/mcp_alert.py)
    alert_script = MCP_ROOT / "scripts" / "ops" / "mcp_alert.py"
    if not alert_script.is_file():
        alert_script = MCP_ROOT / "scripts" / "mcp_alert.py"

    try:
        msg = f"Service {service} is {status.lower()}"
        details_str = json.dumps(details)
        
        result = subprocess.run([
            sys.executable, 
            str(alert_script),
            "--service", service,
            "--status", status.lower(),
            "--message", msg,
            "--details", details_str
        ], capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            log_message(f"Alert sent for {service}: {status}", "ALERT")
        else:
            log_message(f"Alert script error: {result.stderr}", "ERROR")
    except Exception as e:
        log_message(f"Failed to send alert: {e}", "ERROR")


def main():
    """Main monitoring loop."""
    log_message("=" * 60)
    log_message("MCP Health Monitor - Tier 1 Starting")
    log_message("=" * 60)
    
    prev_results = load_previous_status()
    prev_crit = prev_results.get("critical", {}) if isinstance(prev_results, dict) else {}
    prev_opt = prev_results.get("optional", {}) if isinstance(prev_results, dict) else {}

    results = run_health_check()
    
    # Log results
    log_message(f"Health Check: {results['summary']}")
    
    # Save status
    save_status(results)
    
    # Send alerts for critical services (with state-transition deduplication)
    for service, data in results["critical"].items():
        prev_status = prev_crit.get(service, {}).get("status", "healthy")
        if data["status"] == "critical":
            if prev_status != "critical":
                send_alert(service, "CRITICAL", data)
            log_message(f"CRITICAL: {service} is down!", "ERROR")
        else:
            if prev_status == "critical":
                send_alert(service, "RECOVERED", data)
            log_message(f"OK: {service} is healthy", "INFO")
    
    # Alert for warning services (state-transition deduplication to avoid 5-min spam)
    for service, data in results["optional"].items():
        prev_status = prev_opt.get(service, {}).get("status", "healthy")
        if data["status"] == "warning":
            if prev_status != "warning":
                send_alert(service, "WARNING", data)
            log_message(f"WARNING: {service} is not responding", "WARNING")
        else:
            log_message(f"OK: {service} is healthy", "INFO")
    
    # Return exit code based on health
    if results["summary"]["critical"] > 0:
        sys.exit(1)  # Critical failure
    elif results["summary"]["warning"] > 0:
        sys.exit(2)  # Warnings only
    else:
        sys.exit(0)  # All healthy


if __name__ == "__main__":
    main()