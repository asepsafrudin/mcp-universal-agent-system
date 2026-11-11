#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_hitl_ledger_bagian_i.py — ledger HITL 39 baris Bagian I.

Membuat `storage/attestations/task-256-bagian-i-hitl.jsonl` sesuai skema
`review/keputusan_manual.schema.json`. Status awal MENUNGGU; keputusan diisi
oleh reviewer lokal (tanpa syarat dua orang).

sha256_master memakai master aktif (storage/processed/...), sha256_sumber
memakai berkas bersih yang tercatat di manifests/dokumen_sumber.json.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
MAP = ROOT / "storage/reports/task-256-bagian-i-map.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
OUT = ROOT / "storage/attestations/task-256-bagian-i-hitl.jsonl"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ids = [x["id"] for x in json.loads(MAP.read_text(encoding="utf-8"))["hitl"]]
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    by_doc = {d["dokumen_sumber"]: d for d in json.loads(MANIFEST.read_text(encoding="utf-8"))["dokumen"]}
    mhash = sha256(MASTER)
    ts = datetime.now().isoformat(timespec="seconds")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows, missing = [], []
    for rid in ids:
        doc = master[rid].get("dokumen_sumber")
        entry = by_doc.get(doc)
        clean = PROJECT / entry["berkas_bersih"] if entry else None
        if not clean or not clean.exists():
            missing.append((rid, doc))
            continue
        rows.append({
            "id_usulan": rid,
            "keputusan": "BELUM_DIPUTUSKAN",
            "dasar": "Menunggu telaah HITL Bagian I (TASK-256); lokal, tanpa dua orang.",
            "verifikator": "owner",
            "validator": "owner",
            "ts": ts,
            "status": "MENUNGGU",
            "dokumen_sumber": doc,
            "sha256_master": mhash,
            "sha256_sumber": sha256(clean),
        })
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print("Ledger:", OUT, "| baris:", len(rows), "| dokumen hilang:", missing)
    print("sha256_master:", mhash)


if __name__ == "__main__":
    main()
