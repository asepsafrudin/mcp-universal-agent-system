#!/usr/bin/env python3
"""Handshake probe untuk server MCP Unified via stdio (Command Code CLI / IDE).

Menjalankan `scripts/run_mcp_unified_stdio.py`, lalu menguji urutan protokol MCP:
initialize -> notifications/initialized -> tools/list -> resources/list -> prompts/list.

Hanya memakai standard library. Exit code 0 bila initialize + tools/list sukses.

Override lokasi repo dengan env MCP_REPO (default /home/aseps/MCP).
"""
import json
import os
import subprocess
import sys
import threading
import time

REPO = os.environ.get("MCP_REPO", "/home/aseps/MCP")
PY = os.path.join(REPO, ".venv", "bin", "python")
RUNNER = os.path.join(REPO, "scripts", "run_mcp_unified_stdio.py")


def main() -> int:
    if not os.path.exists(PY) or not os.path.exists(RUNNER):
        print(f"FAIL: interpreter/runner tidak ditemukan ({PY} / {RUNNER})")
        return 2

    proc = subprocess.Popen(
        [PY, RUNNER],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        cwd=REPO, text=True, bufsize=1,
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

        for mid, method, key in ((3, "resources/list", "resources"), (4, "prompts/list", "prompts")):
            send({"jsonrpc": "2.0", "id": mid, "method": method, "params": {}})
            r = read_until(mid, 20)
            if r and "result" in r:
                print(f"{method:10}:", len(r["result"].get(key, [])), key)
            else:
                print(f"{method:10}: FAIL")
    finally:
        try:
            proc.terminate()
        except Exception:
            pass

    print("elapsed    : %.1fs" % (time.time() - t0))
    print("RESULT     :", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
