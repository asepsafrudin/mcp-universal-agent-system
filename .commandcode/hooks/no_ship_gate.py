#!/usr/bin/env python3
"""Stop hook — quality gate akhir turn.

Menolak menyelesaikan turn bila masih ada marker 'DO NOT SHIP'. Wajib memeriksa
`stop_hook_active` untuk mencegah loop (retry dibatasi 3 oleh engine).
"""
import json
import os
import subprocess
import sys


def main() -> int:
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return 0
    proj = os.environ.get("COMMANDCODE_PROJECT_DIR") or "."
    hits = ""
    try:
        r = subprocess.run(
            ["git", "grep", "-n", "-I", "-e", "DO NOT SHIP", "-e", "DO-NOT-SHIP"],
            cwd=proj, capture_output=True, text=True, timeout=20,
        )
        hits = r.stdout.strip()
    except Exception:
        hits = ""
    if hits:
        body = "\n".join(hits.splitlines()[:20])
        sys.stderr.write(
            "Hapus marker 'DO NOT SHIP' sebelum menyelesaikan:\n" + body + "\n"
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
