#!/usr/bin/env python3
"""PostToolUse (matcher: write|edit) — pemindai rahasia ringan.

Mendeteksi bentuk token yang lazim (Google API key, Gemini `AQ.…`, GitHub PAT,
format `bot_id:token`, private key PEM). Temuan → exit 2 dengan nilai di-mask; tidak
pernah mencetak nilai penuh. (Pemindaian penuh tetap ada di pre-commit `gitleaks`.)
"""
import json
import os
import re
import sys

PATTERN = re.compile(
    r"(AIza[0-9A-Za-z_\-]{20,}"
    r"|AQ\.[A-Za-z0-9_\-]{20,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|\b\d{6,}:[A-Za-z0-9_\-]{30,}\b"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)


def main() -> int:
    payload = json.load(sys.stdin)
    path = (payload.get("tool_input") or {}).get("file_path", "") or ""
    if not path or not os.path.isfile(path):
        return 0
    try:
        if os.path.getsize(path) > 1_000_000:
            return 0
        text = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return 0

    m = PATTERN.search(text)
    if m:
        masked = m.group(0)[:6] + "…(masked)"
        sys.stderr.write(
            f"Kemungkinan rahasia terdeteksi di {path}: {masked}\n"
            "Pindahkan ke config/env/ dan rotasi kredensialnya.\n"
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
