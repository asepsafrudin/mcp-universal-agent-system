#!/usr/bin/env python3
"""Stop hook — quality gate akhir turn.

Menolak menyelesaikan turn bila masih ada marker larangan rilis (lihat MARKER_WORDS).
Wajib memeriksa `stop_hook_active` untuk mencegah loop (retry dibatasi 3 oleh engine).
"""
import json
import os
import subprocess
import sys

# Marker dibangun dari potongan agar berkas ini TIDAK cocok dengan pencariannya sendiri.
MARKER_WORDS = ["DO", "NOT", "SHIP"]
MARKER_PHRASE = " ".join(MARKER_WORDS)
MARKER_HYPHEN = "-".join(MARKER_WORDS)


def main() -> int:
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return 0
    proj = os.environ.get("COMMANDCODE_PROJECT_DIR") or "."
    hits = ""
    try:
        grep_args = ["git", "grep", "-n", "-I"]
        for marker in (MARKER_PHRASE, MARKER_HYPHEN):
            grep_args += ["-e", marker]
        # Jangan pindai control plane sendiri (.commandcode/) — hook & allow-list
        # sah menyebut marker dan tidak untuk dikirim.
        grep_args += ["--", ":!.commandcode/*"]
        r = subprocess.run(
            grep_args,
            cwd=proj, capture_output=True, text=True, timeout=20,
        )
        hits = r.stdout.strip()
    except Exception:
        hits = ""
    if hits:
        body = "\n".join(hits.splitlines()[:20])
        sys.stderr.write(
            f"Hapus marker '{MARKER_PHRASE}' sebelum menyelesaikan:\n" + body + "\n"
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
