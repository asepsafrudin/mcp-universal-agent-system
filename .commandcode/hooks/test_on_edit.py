#!/usr/bin/env python3
"""PostToolUse (matcher: write|edit) — umpan balik cepat untuk berkas .py.

Menjalankan `ruff check` pada berkas yang baru ditulis, lalu `pytest` pada berkas uji
terdekat bila ada. Kegagalan → exit 2 (stderr diumpankan ke model sebagai umpan balik).
Dijaga cepat: hanya berkas tunggal + satu tes terdekat.
"""
import json
import os
import subprocess
import sys


def run(py: str, args: list, timeout: int):
    return subprocess.run(
        [py, *args], capture_output=True, text=True, timeout=timeout
    )


def main() -> int:
    payload = json.load(sys.stdin)
    path = (payload.get("tool_input") or {}).get("file_path", "") or ""
    if not path.endswith(".py") or not os.path.isfile(path):
        return 0

    proj = os.environ.get("COMMANDCODE_PROJECT_DIR") or os.getcwd()
    py = os.path.join(proj, ".venv", "bin", "python")
    if not os.path.isfile(py):
        py = "python3"

    try:
        r = run(py, ["-m", "ruff", "check", path], timeout=25)
    except Exception as exc:  # ruff tidak ada → jangan blokir
        sys.stderr.write(f"test_on_edit: ruff tidak dapat dijalankan: {exc}\n")
        return 0
    if r.returncode != 0:
        sys.stderr.write(f"ruff check gagal untuk {path}:\n{r.stdout}{r.stderr}\n")
        return 2

    d = os.path.dirname(path)
    name = os.path.basename(path)[:-3]
    candidates = [
        os.path.join(d, "tests", f"test_{name}.py"),
        os.path.join(proj, "tests", f"test_{name}.py"),
    ]
    candidates = [c for c in candidates if os.path.isfile(c)]
    if candidates:
        try:
            r = run(py, ["-m", "pytest", "-q", "-x", candidates[0]], timeout=25)
        except Exception:
            return 0
        if r.returncode != 0:
            tail = (r.stdout[-2000:] + r.stderr[-1000:]).strip()
            sys.stderr.write(f"pytest gagal untuk {candidates[0]}:\n{tail}\n")
            return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
