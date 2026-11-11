#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""uptime_check_uu23.py — cek /health kanal baca UU 23 (TASK-267).

Exit 0 bila sehat, 1 bila gagal. Alert opsional lewat `UU23_ALERT_CMD` atau
`--alert-cmd`; default hanya menulis ke stdout/journal. Tidak mengirim WhatsApp
tanpa penerima yang dikonfigurasi (D4/D5).

Contoh:
    python3 scripts/uptime_check_uu23.py
    python3 scripts/uptime_check_uu23.py --url http://127.0.0.1:8086/health
    UU23_ALERT_CMD="python3 /home/aseps/MCP/scripts/mcp_alert.py ..." \
        python3 scripts/uptime_check_uu23.py
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_URL = os.environ.get("UU23_HEALTH_URL", "http://127.0.0.1:8085/health")
DEFAULT_TIMEOUT = float(os.environ.get("UU23_HEALTH_TIMEOUT", "5"))


def check(url: str, timeout: float) -> tuple[bool, str]:
    req = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "uu23-uptime/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            body = resp.read(65536).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except Exception as exc:  # koneksi/timeout
        return False, f"{type(exc).__name__}: {exc}"

    if status != 200:
        return False, f"HTTP {status}"
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return False, "respons bukan JSON"
    if data.get("status") != "ok":
        return False, f"status={data.get('status')!r}"
    return True, "ok"


def send_alert(command: str, message: str, dry_run: bool) -> None:
    if not command:
        print(f"[alert] {message}")
        return
    if dry_run:
        print(f"[dry-run alert] {command}\n[dry-run alert] {message}")
        return
    try:
        subprocess.run(command, shell=True, check=False, timeout=30)
    except Exception as exc:
        print(f"[alert] gagal menjalankan perintah: {exc}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description="Cek uptime kanal baca UU 23")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument("--alert-cmd", default=os.environ.get("UU23_ALERT_CMD", ""))
    ap.add_argument("--dry-run", action="store_true", help="jangan jalankan alert")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    ok, detail = check(args.url, args.timeout)
    now = datetime.now().isoformat(timespec="seconds")
    if ok:
        if not args.quiet:
            print(f"OK   {now}  {args.url}  {detail}")
        return 0

    message = f"Kanal UU23 TIDAK SEHAT — {now} — {args.url} — {detail}"
    print(f"DOWN {now}  {args.url}  {detail}", file=sys.stderr)
    send_alert(args.alert_cmd, message, args.dry_run)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
