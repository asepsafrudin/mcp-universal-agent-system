#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""take_down_uu23.py — take-down kanal publik UU 23 (TASK-266/270).

Menjalankan urutan take-down:
  1. hentikan + disable unit tunnel dan publik;
  2. set policy Cloudflare Access kembali ke deny-all;
  3. catat bukti (status unit, port 8086, status tunnel, respons hostname).

`--dry-run` hanya mengumpulkan bukti tanpa mengubah apa pun.

Dijalankan oleh `evaluasi-uu23-takedown.timer` pada batas waktu D5.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
ENV_FILE = ROOT / "config/env/.env.remote-access"
REPORT_DIR = ROOT / "storage/reports"
UNITS = (
    "evaluasi-uu23-tunnel.service",
    "evaluasi-uu23-public.service",
    "evaluasi-uu23-access.service",
)
TUNNEL_ID = "1dc11898-64e8-4cb4-94a8-3d5e480d543b"
APP_ID = "41609e5b-d390-4c3a-b987-781843bda217"
POLICY_ID = "78c33790-0c36-448e-b149-5749147e60da"
HOSTNAME = "https://uu23.supd2.net/"


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def run(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return (proc.stdout + proc.stderr).strip()
    except Exception as exc:
        return f"ERROR: {exc}"


def api(token: str, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        "https://api.cloudflare.com/client/v4" + path,
        data=data,
        method=method,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode())
        except Exception:
            return exc.code, {}


def unit_status() -> dict[str, str]:
    return {
        unit: run(["systemctl", "--user", "is-active", unit]).splitlines()[0]
        if run(["systemctl", "--user", "is-active", unit])
        else "unknown"
        for unit in UNITS
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Take-down kanal publik UU 23")
    ap.add_argument("--dry-run", action="store_true", help="kumpulkan bukti tanpa mengubah state")
    args = ap.parse_args()

    env = load_env()
    account, token = env.get("CF_ACCOUNT_ID", ""), env.get("CF_API_TOKEN", "")
    actions: list[str] = []

    if not args.dry_run:
        for unit in UNITS:
            actions.append(f"{unit}: {run(['systemctl', '--user', 'disable', '--now', unit]) or 'ok'}")
        if account and token:
            st, body = api(
                token,
                "PUT",
                f"/accounts/{account}/access/apps/{APP_ID}/policies/{POLICY_ID}",
                {
                    "name": "Blokir — take-down otomatis",
                    "decision": "deny",
                    "include": [{"everyone": {}}],
                },
            )
            actions.append(f"policy deny-all: HTTP {st} success={body.get('success')}")

        access_db = ROOT / "storage/admin_data/satria_access.db"
        if access_db.exists():
            conn = sqlite3.connect(access_db, timeout=10)
            try:
                now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
                revoked = conn.execute(
                    "UPDATE access_sessions SET revoked_at=? WHERE revoked_at IS NULL",
                    (now_iso,),
                ).rowcount
                otp = conn.execute("DELETE FROM otp_codes").rowcount
                conn.commit()
                actions.append(f"sessions revoked={revoked}; otp deleted={otp}")
            except Exception as exc:
                actions.append(f"session revoke error: {exc}")
            finally:
                conn.close()

    status = unit_status()
    ss_out = run(["ss", "-tuln"])
    port_8086 = [line for line in ss_out.splitlines() if ":8086" in line]
    port_8106 = [line for line in ss_out.splitlines() if ":8106" in line]
    host_code = run(["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "15", HOSTNAME])
    tunnel_status = "unknown"
    policy_decision = "unknown"
    if account and token:
        st, body = api(token, "GET", f"/accounts/{account}/cfd_tunnel/{TUNNEL_ID}")
        if body.get("success"):
            tunnel_status = body["result"].get("status", "unknown")
        st, body = api(token, "GET", f"/accounts/{account}/access/apps/{APP_ID}/policies/{POLICY_ID}")
        if body.get("success"):
            policy_decision = body["result"].get("decision", "unknown")

    stamp = datetime.now()
    report = {
        "waktu": stamp.isoformat(timespec="seconds"),
        "mode": "dry-run" if args.dry_run else "take-down",
        "hostname": HOSTNAME,
        "tunnel_id": TUNNEL_ID,
        "tunnel_status": tunnel_status,
        "unit_status": status,
        "port_8086": port_8086 or ["tertutup"],
        "port_8106": port_8106 or ["tertutup"],
        "hostname_http": host_code,
        "access_policy": policy_decision,
        "actions": actions,
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    name = f"takedown-uu23-{stamp:%Y%m%d_%H%M%S}"
    (REPORT_DIR / f"{name}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md = [
        f"# Take-down Kanal UU 23 — {report['waktu']}",
        "",
        f"- Mode: **{report['mode']}**",
        f"- Hostname: `{HOSTNAME}`",
        f"- Tunnel: `{TUNNEL_ID}` — status **{tunnel_status}**",
        f"- Access policy: **{policy_decision}**",
        f"- Hostname HTTP: `{host_code}`",
        f"- Port 8086: `{'; '.join(port_8086) if port_8086 else 'tertutup'}`",
        f"- Port 8106: `{'; '.join(port_8106) if port_8106 else 'tertutup'}`",
        "",
        "| Unit | Status |",
        "|---|---|",
    ]
    md += [f"| `{u}` | {s} |" for u, s in status.items()]
    if actions:
        md += ["", "## Aksi", ""] + [f"- {a}" for a in actions]
    (REPORT_DIR / f"{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
