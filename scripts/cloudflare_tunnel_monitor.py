#!/usr/bin/env python3
"""
cloudflare_tunnel_monitor.py — Monitor & Diagnostic Tool for Cloudflare Tunnels

Memeriksa status konektivitas ekosistem Cloudflare Tunnel:
  1. puu.supd2.net (Korespondensi / PUU Vite Frontend -> localhost:3005)
  2. dashtu.supd2.id (DASHTU SUPD II -> localhost:3000)
  3. ollama.supd2.net (Remote Colab Ollama LLM / GPU)
  4. serena.supd2.net/sse (Remote Colab Serena MCP SSE)

Juga memeriksa status service systemd lokal (`puu-tunnel.service`) dan proses `cloudflared`.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

ENDPOINTS = [
    {
        "name": "PUU Korespondensi Web",
        "url": "https://puu.supd2.net/",
        "target_local": "http://localhost:3005",
        "tunnel_id": "3783f72c-6b4f-4e27-9da3-668696c028c2",
        "systemd_service": "puu-tunnel.service",
        "required": True,
    },
    {
        "name": "DASHTU SUPD II Web",
        "url": "https://dashtu.supd2.id/",
        "target_local": "http://localhost:3000",
        "tunnel_id": "c4eb27f1-5b5b-4a9e-8e35-e8187ff367a6",
        "systemd_service": "dashtu-tunnel.service",
        "required": False,
    },
    {
        "name": "Colab Ollama GPU",
        "url": "https://ollama.supd2.net/api/tags",
        "target_local": "Remote Colab GPU",
        "tunnel_id": "ca174a89-a80d-4e39-9aa9-2217712a3541",
        "systemd_service": None,
        "required": False,
    },
    {
        "name": "Colab Serena MCP SSE",
        "url": "https://serena.supd2.net/sse",
        "target_local": "Remote Colab Serena",
        "tunnel_id": "ca174a89-a80d-4e39-9aa9-2217712a3541",
        "systemd_service": None,
        "required": False,
    },
]


def check_url(url: str, timeout: int = 5) -> Dict[str, Any]:
    """Test URL and return latency, status code, and error details."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "MCP-Cloudflare-Monitor/1.0"},
    )
    start_time = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latency_ms = round((time.time() - start_time) * 1000, 2)
            return {
                "status": "ONLINE",
                "http_code": resp.status,
                "latency_ms": latency_ms,
                "error": None,
            }
    except urllib.error.HTTPError as e:
        latency_ms = round((time.time() - start_time) * 1000, 2)
        body = ""
        try:
            body = e.read().decode("utf-8", errors="ignore").strip()[:100]
        except Exception:
            pass
        
        status = "DEGRADED" if e.code < 500 else "ERROR"
        if e.code == 530 and "1033" in body:
            error_msg = "Cloudflare Error 1033 (Tunnel connector not connected / offline)"
        else:
            error_msg = f"HTTP {e.code} ({body or e.reason})"
            
        return {
            "status": status,
            "http_code": e.code,
            "latency_ms": latency_ms,
            "error": error_msg,
        }
    except Exception as e:
        latency_ms = round((time.time() - start_time) * 1000, 2)
        return {
            "status": "OFFLINE",
            "http_code": 0,
            "latency_ms": latency_ms,
            "error": str(e),
        }


def check_systemd_user_services() -> Dict[str, str]:
    """Check user systemd units for cloudflare tunnels."""
    services = {}
    try:
        res = subprocess.run(
            ["systemctl", "--user", "is-active", "puu-tunnel.service"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        services["puu-tunnel.service"] = res.stdout.strip()
    except Exception as e:
        services["puu-tunnel.service"] = f"unknown ({e})"
    return services


def check_running_processes() -> List[Dict[str, Any]]:
    """Check running cloudflared processes."""
    procs = []
    try:
        res = subprocess.run(
            ["ps", "-eo", "pid,user,args"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        for line in res.stdout.splitlines():
            if "cloudflared" in line and "grep" not in line and "monitor" not in line:
                parts = line.strip().split(maxsplit=2)
                if len(parts) >= 3:
                    procs.append({
                        "pid": parts[0],
                        "user": parts[1],
                        "cmd": parts[2][:120],
                    })
    except Exception:
        pass
    return procs


def main():
    parser = argparse.ArgumentParser(description="Cloudflare Tunnel Monitor")
    parser.add_argument("--json", action="store_true", help="Output in JSON format")
    parser.add_argument("--timeout", type=int, default=5, help="Request timeout in seconds")
    args = parser.parse_args()

    results = []
    for ep in ENDPOINTS:
        res = check_url(ep["url"], timeout=args.timeout)
        results.append({
            "name": ep["name"],
            "url": ep["url"],
            "target": ep["target_local"],
            "tunnel_id": ep["tunnel_id"],
            "systemd_service": ep["systemd_service"],
            "required": ep["required"],
            **res,
        })

    systemd_status = check_systemd_user_services()
    processes = check_running_processes()

    overall_ok = any(r["status"] == "ONLINE" for r in results if r["required"])

    data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "overall_status": "HEALTHY" if overall_ok else "DEGRADED",
        "endpoints": results,
        "systemd_user_services": systemd_status,
        "active_processes": processes,
    }

    if args.json:
        print(json.dumps(data, indent=2))
        return

    print("=" * 60)
    print("🌐 Cloudflare Tunnel Status & Health Monitor")
    print("=" * 60)
    print(f"Timestamp: {data['timestamp']}\n")

    for ep in results:
        status_icon = "✅" if ep["status"] == "ONLINE" else ("⚠️" if ep["status"] == "DEGRADED" else "❌")
        print(f"{status_icon} {ep['name']} ({ep['url']})")
        print(f"   • Status     : {ep['status']} (HTTP {ep['http_code']})")
        print(f"   • Latency    : {ep['latency_ms']} ms")
        print(f"   • Ingress    : {ep['target']}")
        print(f"   • Tunnel ID  : {ep['tunnel_id']}")
        if ep["error"]:
            print(f"   • Detail     : {ep['error']}")
        print("")

    print("🔧 Local Services & Daemon:")
    for s_name, s_stat in systemd_status.items():
        icon = "🟢" if s_stat == "active" else "⚪"
        print(f"   • Systemd [{s_name}]: {icon} {s_stat}")
    print(f"   • Running cloudflared processes: {len(processes)} active")
    for p in processes:
        print(f"     └─ PID {p['pid']} ({p['user']}): {p['cmd'][:80]}...")
    print("=" * 60)


if __name__ == "__main__":
    main()
