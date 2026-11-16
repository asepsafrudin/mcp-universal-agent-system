#!/usr/bin/env python3
"""Audit: apakah `exclude` di skills.json benar-benar dihormati Antigravity?

Membandingkan daftar skill yang BENAR-BENAR disuntik ke sesi Antigravity terbaru
(terekstrak dari penyimpanan percakapan, format `- <nama> (<path>/SKILL.md)`)
dengan daftar `exclude` di:

    config/global/skills.json   (global  -> ~/.gemini/config/skills)
    .agents/skills.json         (proyek  -> .agents/skills)

Hanya skill dari root customization yang **diatur** `skills.json` yang dinilai
(proyek `.agents/skills/` + global `~/.gemini/config/skills/`); skill dari
`builtin/` dan `plugins/` dikecualikan (tidak diatur `skills.json`).

Exit 1 bila ada skill yang di-`exclude` tetapi tetap disuntik.

Pemakaian:
    python3 scripts/audit_antigravity_skills.py
    python3 scripts/audit_antigravity_skills.py --db /path/ke/conversation.db
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

BASE = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
HOME = Path.home()
CONV_DIR = HOME / ".gemini" / "antigravity-ide" / "conversations"

# "- nama (<path>/SKILL.md)" — `name` bisa dari frontmatter (mis. mengandung spasi/&).
ENTRY_RE = re.compile(rb"- ([^()\n]+?) \((/home/[^)]*SKILL\.md)\)")
# Hanya root customization yang diatur skills.json.
GOVERNED = ("/.agents/skills/", "/.gemini/config/skills/")


def _excludes() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for label, path in (
        ("global", BASE / "config" / "global" / "skills.json"),
        ("proyek", BASE / ".agents" / "skills.json"),
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        out[label] = {n.replace("_", "-") for n in data.get("exclude", [])}
    return out


def _newest_db() -> Path | None:
    dbs = sorted(CONV_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return dbs[0] if dbs else None


def _injected(db: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for m in ENTRY_RE.finditer(db.read_bytes()):
        name, path = m.group(1).decode(), m.group(2).decode()
        if any(g in path for g in GOVERNED):
            found.setdefault(name, path)
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=None, help="conversation DB (default: terbaru)")
    args = ap.parse_args()

    db = args.db or _newest_db()
    if not db or not db.is_file():
        print("Tidak ada conversation DB ditemukan.")
        return 2

    excludes = _excludes()
    injected = _injected(db)
    names = set(injected)

    print(f"DB dianalisis : {db}")
    print(f"Skill governable disuntik: {len(names)}\n")
    for n in sorted(names):
        print(f"  - {n}")

    print()
    for label, ex in excludes.items():
        print(f"exclude [{label}]: {len(ex)} entri")
    all_ex = set().union(*excludes.values()) if excludes else set()

    violations = sorted(names & all_ex)
    print()
    if violations:
        print("GAGAL — skill di-`exclude` tetapi tetap disuntik:")
        for v in violations:
            print(f"  - {v}")
        return 1
    print("OK — tidak ada pelanggaran: seluruh skill yang di-`exclude` tidak disuntik.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
