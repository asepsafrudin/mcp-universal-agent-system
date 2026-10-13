#!/usr/bin/env python3
"""Handshake probe untuk server MCP Unified via SSE (daemon port 8000).

Alur: GET /sse -> baca event 'endpoint' + session_id -> POST /messages/?session_id=...
dengan JSON-RPC initialize -> baca balasan dari stream SSE. Lalu POST tools/list.

Hanya memakai standard library. Exit 0 bila initialize + tools/list sukses.
Override base URL dengan env MCP_SSE_URL (default http://127.0.0.1:8000).
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

BASE = os.environ.get("MCP_SSE_URL", "http://127.0.0.1:8000")


def main() -> int:
    # 1) buka stream SSE pakai curl (agar tetap streaming)
    sse = subprocess.Popen(["curl", "-sN", "--max-time", "30", f"{BASE}/sse"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    endpoint = None
    t0 = time.time()
    while time.time() - t0 < 8:
        line = sse.stdout.readline()
        if not line:
            break
        if line.startswith("data:"):
            endpoint = line.split("data:", 1)[1].strip()
            if "/messages" in endpoint:
                break
    if not endpoint:
        print("FAIL: tidak menerima event 'endpoint' dari /sse")
        sse.terminate()
        return 1
    session = endpoint.split("session_id=")[-1]
    print("session :", session)

    results = {}

    def post(obj):
        url = f"{BASE}{endpoint}"
        req = urllib.request.Request(url, data=json.dumps(obj).encode(),
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=10).status

    def read_reply(msg_id, timeout):
        box = {}

        def worker():
            while True:
                line = sse.stdout.readline()
                if not line:
                    break
                if line.startswith("data:"):
                    payload = line.split("data:", 1)[1].strip()
                    if f'"id":{msg_id}' in payload or f'"id": {msg_id}' in payload:
                        box["hit"] = payload
                        return

        t = threading.Thread(target=worker, daemon=True)
        t.start()
        t.join(timeout)
        return box.get("hit")

    ok = True
    try:
        status = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "sse-handshake-probe", "version": "1"}}})
        print("POST initialize ->", status)
        reply = read_reply(1, 10)
        if reply:
            d = json.loads(reply)
            print("initialize :", d["result"]["serverInfo"])
        else:
            print("initialize : TIMEOUT/FAIL"); ok = False

        post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        post({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        reply = read_reply(2, 30)
        if reply:
            print("tools/list :", len(json.loads(reply)["result"]["tools"]), "tools")
        else:
            print("tools/list : FAIL"); ok = False
    finally:
        sse.terminate()

    print("RESULT     :", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
