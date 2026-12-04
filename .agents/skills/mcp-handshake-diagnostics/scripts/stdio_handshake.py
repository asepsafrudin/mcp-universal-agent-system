#!/usr/bin/env python3
"""Probe handshake stdio untuk satu domain MCP modular.

Menjalankan `servers.stdio_runner <domain>` dan menguji initialize/tools/list.

Hanya memakai standard library. Exit code 0 bila initialize + tools/list sukses.

Gunakan MCP_REPO untuk override lokasi repo; default /home/aseps/MCP.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO = os.environ.get("MCP_REPO", "/home/aseps/MCP")
PY = os.path.join(REPO, ".venv", "bin", "python")
DOMAINS = (
    "core", "memory", "knowledge", "skills", "document", "bridge",
    "decision", "orchestrator", "office", "ula", "legal",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", choices=DOMAINS)
    args = parser.parse_args()

    config_path = Path(REPO) / ".mcp.json"
    runner = Path(REPO) / "servers" / "stdio_runner.py"
    if not os.path.exists(PY) or not runner.is_file() or not config_path.is_file():
        print(f"FAIL: interpreter, runner, atau konfigurasi tidak ditemukan ({PY} / {runner} / {config_path})")
        return 2

    config = json.loads(config_path.read_text(encoding="utf-8"))
    server_id = f"mcp-{args.domain}-server"
    entry = config.get("mcpServers", {}).get(server_id)
    if not entry or entry.get("type") != "stdio":
        print(f"FAIL: server stdio '{server_id}' tidak terdaftar di {config_path}")
        return 2

    command = [entry["command"], *entry.get("args", [])]
    env = {**os.environ, **entry.get("env", {})}
    proc = subprocess.Popen(
        command,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        cwd=entry.get("cwd", REPO), text=True, bufsize=1, env=env,
    )

    def send(obj):
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def read_until(msg_id, timeout):
        box = {}

        def worker():
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except Exception:
                    continue
                if msg.get("id") == msg_id:
                    box["hit"] = msg
                    return

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        t.join(timeout)
        return box.get("hit")

    t0 = time.time()
    ok = True
    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "stdio-handshake-probe", "version": "1"}}})
        r = read_until(1, 30)
        if r and "result" in r:
            print("initialize :", r["result"]["serverInfo"], "| proto:", r["result"]["protocolVersion"])
            print("caps       :", list(r["result"]["capabilities"].keys()))
        else:
            print("initialize : TIMEOUT/FAIL"); ok = False

        send({"jsonrpc": "2.0", "method": "notifications/initialized"})

        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        r = read_until(2, 90)
        if r and "result" in r:
            print("tools/list :", len(r["result"]["tools"]), "tools")
        else:
            print("tools/list : FAIL"); ok = False

    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)

    print("elapsed    : %.1fs" % (time.time() - t0))
    print("RESULT     :", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
