#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-218 Fase 3 — patch rujukan_pasal pada record MAPPED_PASAL.

Mode default: DRY-RUN. Gunakan --apply untuk menulis.
Patch hanya menyentuh field `rujukan_pasal` pada 112 record yang disetujui
(disposisi MAPPED_PASAL). target_uu23 dan record lain tidak disentuh.

Sumber patch: workspace/evaluasi-uu23-2014/storage/reports/task-218-mapping.json
Target      : master JSON, master JSONL, dan batch JSONL sumber (agar tahan recompile)
Backup      : storage/backups/task-218-<timestamp>/
"""

import argparse
import csv
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BATCHES = [
    "batch_daerah_squad1.jsonl", "batch_daerah_squad5.jsonl", "batch_kl_squad2.jsonl",
    "batch_kl_squad3.jsonl", "batch_kl_squad4.jsonl", "batch_kl_infrastruktur_digital.jsonl",
    "batch_kl_pu_perumahan.jsonl", "batch_kl_pertahanan.jsonl", "pilot_sarmak_atomik.jsonl",
]
MAPPING = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-mapping.json"
INV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv"
OUT_DIFF = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-diff.json"
BACKUP_ROOT = BASE / "storage/backups"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dump_jsonl(path, records):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    patches = {r["id_usulan"]: r for r in mapping["records"] if r["disposisi"] == "MAPPED_PASAL"}
    inv = {r["id_usulan"]: r for r in csv.DictReader(INV.open(encoding="utf-8"))}
    assert len(patches) == 112, f"jumlah patch {len(patches)} != 112"

    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    master_by_id = {r["id_usulan"]: r for r in master}
    assert len(master_by_id) == len(master) == 802, "master tidak unik/802"

    # validasi prasyarat
    errors, changes = [], []
    for rid, p in patches.items():
        rec = master_by_id.get(rid)
        if not rec:
            errors.append((rid, "tidak ada di master")); continue
        expected = inv[rid]["rujukan_pasal"]
        if (rec.get("rujukan_pasal") or "") != (expected or ""):
            errors.append((rid, f"rujukan_pasal master berbeda: {rec.get('rujukan_pasal')!r} != {expected!r}"))
            continue
        if rec.get("target_uu23") != "BATANG_TUBUH":
            errors.append((rid, f"target_uu23 bukan BATANG_TUBUH: {rec.get('target_uu23')}"))
            continue
        changes.append((rid, rec.get("rujukan_pasal") or "", p["usulan_patch_rujukan_pasal"]))

    # cakupan batch
    batch_index = {}
    for b in BATCHES:
        path = JSON_DIR / b
        seen = {r["id_usulan"]: r for r in load_jsonl(path)}
        hits = [rid for rid in patches if rid in seen]
        batch_index[b] = hits

    covered = {rid for hits in batch_index.values() for rid in hits}
    missing_batch = sorted(set(patches) - covered)

    print(f"Mode: {'APPLY' if args.apply else 'DRY-RUN'}")
    print(f"Patch kandidat : {len(patches)}")
    print(f"Validasi error : {len(errors)}")
    for e in errors[:20]:
        print("  ✗", e)
    print(f"Batch coverage : {len(covered)}/{len(patches)}")
    for b, hits in batch_index.items():
        print(f"  {len(hits):3}  {b}")
    if missing_batch:
        print(f"  ⚠ tidak ditemukan di batch: {len(missing_batch)} -> {missing_batch[:10]}")
    print("Contoh perubahan:")
    for rid, old, new in changes[:8]:
        print(f"  {rid}: {old!r} -> {new!r}")

    if errors:
        print("BATAL: ada error validasi.")
        return 1

    if not args.apply:
        print("DRY-RUN selesai; tidak ada berkas ditulis.")
        return 0

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-218-{ts}"
    backup.mkdir(parents=True, exist_ok=True)
    for p in (MASTER_JSON, MASTER_JSONL, *[JSON_DIR / b for b in BATCHES]):
        shutil.copy2(p, backup / p.name)
    print(f"Backup: {backup}")

    # patch batch JSONL
    patched_batch = 0
    for b in BATCHES:
        path = JSON_DIR / b
        records = load_jsonl(path)
        touched = False
        for rec in records:
            p = patches.get(rec.get("id_usulan"))
            if p:
                rec["rujukan_pasal"] = p["usulan_patch_rujukan_pasal"]
                touched = True
                patched_batch += 1
        if touched:
            dump_jsonl(path, records)
    print(f"Batch dipatch: {patched_batch} record")

    # patch master json + jsonl
    for rec in master:
        p = patches.get(rec.get("id_usulan"))
        if p:
            rec["rujukan_pasal"] = p["usulan_patch_rujukan_pasal"]
    MASTER_JSON.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    dump_jsonl(MASTER_JSONL, master)
    print(f"Master dipatch: {len(patches)} record (json + jsonl)")

    diff = {
        "task": "TASK-218",
        "tanggal": ts,
        "mode": "apply",
        "jumlah_patch": len(patches),
        "backup": str(backup),
        "field": "rujukan_pasal",
        "changes": [{"id_usulan": rid, "sebelum": old, "sesudah": new}
                    for rid, old, new in changes],
        "batch": {b: len(h) for b, h in batch_index.items()},
        "tanpa_batch": missing_batch,
        "sha256_16": {p.name: sha(p) for p in (MASTER_JSON, MASTER_JSONL)},
    }
    OUT_DIFF.write_text(json.dumps(diff, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Diff: {OUT_DIFF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
