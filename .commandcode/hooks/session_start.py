#!/usr/bin/env python3
"""SessionStart hook — suntik konteks awal sesi (branch, perubahan, tugas aktif, norma).

Non-blocking: apa pun yang terjadi, sesi tetap boleh dibuka.
"""
import json
import os
import subprocess
import sys


def run(args, cwd):
    try:
        return subprocess.run(
            args, cwd=cwd, capture_output=True, text=True, timeout=10
        ).stdout.strip()
    except Exception:
        return ""


def main() -> int:
    sys.stdin.read()  # konsumsi payload
    proj = os.environ.get("COMMANDCODE_PROJECT_DIR") or "."
    branch = run(["git", "branch", "--show-current"], proj) or "?"
    changes = run(["git", "status", "--porcelain"], proj)
    active = run(
        ["bash", "-lc", "ls tasks/01_active/*.md 2>/dev/null | xargs -n1 basename"],
        proj,
    )
    lines = [
        f"Branch: {branch}",
        f"Task aktif: {active or '(tidak ada)'}",
        "Norma: Bahasa Indonesia · tanpa sudo · storage isolation · namespace puu:* · "
        "jalankan `make gate` sebelum menyatakan selesai.",
    ]
    if changes:
        lines.append("Perubahan belum-commit:")
        lines.extend(changes.splitlines()[:15])
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n".join(lines),
        }
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
