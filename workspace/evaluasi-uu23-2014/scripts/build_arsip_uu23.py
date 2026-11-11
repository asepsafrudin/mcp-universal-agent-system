#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_arsip_uu23.py — bangun /arsip/ project-scoped dari whitelist.

Sumber: public/assets (registry global, tidak diubah).
Whitelist: workspace/evaluasi-uu23-2014/manifests/arsip_publik.json.
Keluaran: storage/reports/arsip_html_publik (disajikan /arsip/).

Langkah:
  1. backup direktori arsip lama;
  2. staging hanya berkas whitelist;
  3. hapus .html stale di arsip (kecuali index.html);
  4. redaksi PII + sidebar + index via scripts/redact_html_dir.py.
"""

import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PUBLIC = BASE / "public/assets"
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
WHITELIST = PROJECT / "manifests/arsip_publik.json"
STAGING = BASE / "storage/reports/arsip_html_publik_src"
DST = BASE / "storage/reports/arsip_html_publik"
BACKUP_ROOT = BASE / "storage/backups"
PY = BASE / ".venv/bin/python"
REDACT = BASE / "scripts/redact_html_dir.py"
SHARED = BASE / "scripts/netralisasi_tautan.py"

_spec = importlib.util.spec_from_file_location("netralisasi_tautan", SHARED)
NETRAL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(NETRAL)


def main():
    spec = json.loads(WHITELIST.read_text(encoding="utf-8"))
    files = [it["file"] for it in spec["items"]]
    missing = [f for f in files if not (PUBLIC / f).exists()]
    if missing:
        print("SUMBER HILANG:", missing, file=sys.stderr)
        return 1

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-236-arsip-{ts}"
    if DST.exists():
        shutil.copytree(DST, backup)
    else:
        backup.mkdir(parents=True, exist_ok=True)

    if STAGING.exists():
        shutil.rmtree(STAGING)
    STAGING.mkdir(parents=True)
    for name in files:
        shutil.copy2(PUBLIC / name, STAGING / name)

    removed = []
    DST.mkdir(parents=True, exist_ok=True)
    for p in sorted(DST.glob("*.html")):
        if p.name == "index.html" or p.name in files:
            continue
        p.unlink()
        removed.append(p.name)

    print(f"Backup : {backup}")
    print(f"Stage  : {len(files)} berkas -> {STAGING}")
    print(f"Hapus  : {removed or 'tidak ada'}")
    subprocess.run(
        [str(PY), str(REDACT), "--src", str(STAGING), "--dst", str(DST),
         "--section", "arsip", "--arsip-dir", str(STAGING),
         "--title", "Arsip UU 23 (teredaksi PII)"],
        check=True,
    )

    total = 0
    files_done = 0
    for p in sorted(DST.glob("*.html")):
        with open(p, encoding="utf-8", newline="") as fh:
            text = fh.read()
        new, counts = NETRAL.neutralize(text)
        files_done += 1
        if new != text:
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
            n = sum(counts.values())
            total += n
            print(f"Netralisasi: {p.name} -> {n} tautan")
    print(f"Netralisasi : {total} tautan pada {files_done} berkas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
