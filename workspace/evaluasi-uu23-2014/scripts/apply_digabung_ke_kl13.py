#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_digabung_ke_kl13.py — lengkapi `digabung_ke` pada dua record hasil penggabungan.

Skema `sarmak_atomik.schema.json` mewajibkan `digabung_ke` bila
`status_record = DIGABUNG`. Dua record hasil apply_gabung_kl_13_006_007.py
belum mengisinya:

  - SARM-KL-13-006 -> SARM-KL-13-005
  - SARM-KL-13-007 -> SARM-KL-13-009

Idempoten: record yang sudah terisi dengan nilai benar akan dilewati.
"""

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCHES = sorted(JSON_DIR.glob("batch_*.jsonl"))
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP = BASE / "storage/backups" / f"digabung-ke-kl13-{datetime.now():%Y%m%d_%H%M%S}"

PETA = {"SARM-KL-13-006": "SARM-KL-13-005", "SARM-KL-13-007": "SARM-KL-13-009"}


def patch_rows(rows):
    n = 0
    for r in rows:
        target = PETA.get(r.get("id_usulan"))
        if target and r.get("digabung_ke") != target:
            r["digabung_ke"] = target
            n += 1
    return n


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_rows(rows)
    if n:
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_rows(rows)
    if n:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    per = {r.get("id_usulan"): r.get("digabung_ke") for r in rows if r.get("id_usulan") in PETA}
    print("sebelum:", per)
    if all(per.get(k) == v for k, v in PETA.items()):
        print("SKIP: sudah lengkap.")
        return
    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in [MASTER_JSON, MASTER_JSONL, *BATCHES]:
        shutil.copy2(path, BACKUP / path.name)

    hasil = {"master_json": patch_master_json(MASTER_JSON), "master_jsonl": patch_jsonl(MASTER_JSONL)}
    for b in BATCHES:
        n = patch_jsonl(b)
        if n:
            hasil[b.name] = n
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    print("sesudah:", {r.get("id_usulan"): r.get("digabung_ke") for r in rows if r.get("id_usulan") in PETA})
    print("hasil:", hasil)
    print("Backup:", BACKUP)


if __name__ == "__main__":
    main()
