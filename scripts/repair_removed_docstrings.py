#!/usr/bin/env python3
"""
repair_removed_docstrings.py — TASK-104
========================================
Perbaikan massal korupsi ``***REMOVED***`` pada delimiter docstring/SQL string
(regresi dari scrub secret 2026-07-17).

Pola yang diperbaiki otomatis:
  A. ``***REMOVED***<teks>"""``      -> pembuka docstring + <teks>
  B. ``***REMOVED***`` + tail ``)``/``,`` -> penutup string SQL + tail
  C. standalone ``***REMOVED***``    -> heuristik docstring atau ``try:``
     (dipilih dari konteks baris berikutnya; selalu divalidasi compile())

Yang TIDAK disentuh (redaksi yang disengaja):
  REMOVED_SECRET, ***REMOVED_DB_URL***, ***REMOVED_TOKEN***

Pemakaian:
  python3 scripts/repair_removed_docstrings.py           # mode report (default)
  python3 scripts/repair_removed_docstrings.py --apply   # terapkan + validasi
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TOKEN = "***REMOVED***"
Q3 = chr(34) * 3  # triple double-quote, tanpa menulis literalnya di sini

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__",
             ".serena", ".pytest_cache", "brain"}
INTENTIONAL = ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")
TRY_HINT = re.compile(r"^\s*(except\b|finally\b)", re.M)


def iter_py_files(root: Path):
    for p in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def fix_lines(lines):
    """Kembalikan (new_lines, n_pattern_a, n_pattern_b, n_standalone, n_unknown)."""
    out, na, nb, ns, nu = [], 0, 0, 0, 0
    for i, line in enumerate(lines):
        if TOKEN not in line:
            out.append(line)
            continue
        if any(k in line for k in INTENTIONAL):
            out.append(line)
            continue
        indent = line[: len(line) - len(line.lstrip())]
        stripped = line.strip()
        after = stripped[len(TOKEN):].strip() if stripped.startswith(TOKEN) else None

        # Pola A: ***REMOVED***<teks>"""  ->  """<teks>"""
        if after and after.endswith(Q3) and after != Q3:
            out.append(f"{indent}{Q3}{after}")
            na += 1
            continue
        # Pola B: ***REMOVED***) / ***REMOVED***, ...  ->  """ + tail
        if after and after[0] in "),":
            out.append(f"{indent}{Q3}{after}")
            nb += 1
            continue
        # Pola C: standalone
        if stripped == TOKEN:
            lookahead = "\n".join(lines[i + 1: i + 8])
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            nxt_indent = len(nxt) - len(nxt.lstrip()) if nxt.strip() else 0
            if TRY_HINT.search(lookahead) and nxt_indent > len(indent):
                out.append(f"{indent}try:")
            else:
                out.append(f"{indent}{Q3}")
            ns += 1
            continue
        # Posisi tidak dikenal -> biarkan, tandai
        out.append(line)
        nu += 1
    return out, na, nb, ns, nu


def compiles(src: str) -> bool:
    try:
        compile(src, "<string>", "exec")
        return True
    except SyntaxError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true",
                    help="tulis perbaikan ke file (default: report saja)")
    args = ap.parse_args()

    impacted, fixed, manual = [], [], []
    for path in iter_py_files(REPO_ROOT):
        src = path.read_text(encoding="utf-8", errors="replace")
        if TOKEN not in src:
            continue
        impacted.append(path)
        new_lines, na, nb, ns, nu = fix_lines(src.splitlines())
        new_src = "\n".join(new_lines) + ("\n" if src.endswith("\n") else "")
        if new_src == src:
            if nu:
                manual.append((path, f"{nu} token di posisi tidak dikenal"))
            continue
        if compiles(new_src):
            fixed.append((path, na, nb, ns))
            if args.apply:
                path.write_text(new_src, encoding="utf-8")
        else:
            manual.append((path, "hasil auto-fix masih SyntaxError -> review manual"))

    mode = "APPLY" if args.apply else "REPORT"
    print(f"=== repair_removed_docstrings [{mode}] ===")
    print(f"File mengandung token : {len(impacted)}")
    print(f"Terperbaiki & valid   : {len(fixed)}")
    for p, na, nb, ns in fixed:
        print(f"  [OK] {p.relative_to(REPO_ROOT)} (A={na}, B={nb}, standalone={ns})")
    print(f"MANUAL_REVIEW         : {len(manual)}")
    for p, why in manual:
        print(f"  [!!] {p.relative_to(REPO_ROOT)} -- {why}")
    if not args.apply:
        print("\nKering (tidak menulis apa pun). Ulangi dengan --apply, lalu review 'git diff'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
