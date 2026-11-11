#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_hitl_pages.py — halaman review terarah untuk record HITL.

Membaca `strict-final-preview.json`, memilih record dengan alasan TELAAH/HITL/REKOMENDASI,
mengelompokkannya per dokumen, lalu membangun halaman review hanya untuk record tersebut
(sufiks `__hitl`). Setelah itu kanal review dipublikasikan ulang.
"""

import json
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
FINAL = PROJECT / "storage/reports/strict-final-preview.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
PY = ROOT / ".venv/bin/python"
BUILD = PROJECT / "review/build_review_page.py"
PUBLISH = PROJECT / "scripts/build_review_uu23.py"
REASONS = {"TELAAH", "HITL", "REKOMENDASI"}


def main():
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    slug_by_doc = {d["dokumen_sumber"]: Path(d["berkas_bersih"]).stem for d in manifest["dokumen"]}

    groups = defaultdict(list)
    for row in final["butir"]:
        if row["reason"] in REASONS:
            doc = (master.get(row["id_usulan"]) or {}).get("dokumen_sumber")
            slug = slug_by_doc.get(doc)
            if slug:
                groups[slug].append(row["id_usulan"])

    print(f"HITL: {sum(len(v) for v in groups.values())} record di {len(groups)} slug")
    for slug, ids in sorted(groups.items(), key=lambda x: -len(x[1])):
        print(f"  • {slug}: {len(ids)} record")
        subprocess.run([str(PY), str(BUILD), "--doc", slug,
                        "--ids", ",".join(sorted(ids)), "--suffix", "__hitl"], check=True)

    print("→ Publikasi kanal review…")
    subprocess.run([str(PY), str(PUBLISH)], check=True)


if __name__ == "__main__":
    main()
