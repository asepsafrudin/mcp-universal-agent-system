#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_fidelitas_sarm_07.py — patch bergerbang untuk SARM-DAERAH-07-001.

Memperbaiki cacat hasil audit TASK-236 (lihat audit_fidelitas_sarm_07.py):
  1. rujukan_pasal : "BAB II jo. BAB VI" (bukan seluruh rumusan masalah).
  2. usulan_norma_baru : None (sumber tidak punya rumusan norma terpisah).
  3. keterangan : pertahankan (default) atau pindahkan ke kolom_tambahan.

Mode default DRY-RUN. `--apply` menulis master JSON+JSONL dan batch asal setelah
backup ke storage/backups/. Guard anti-clobber memastikan nilai lama masih utuh.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/apply_fidelitas_sarm_07.py
    ... --keterangan pindah
    ... --apply
"""

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BATCH = JSON_DIR / "batch_daerah_squad5.jsonl"
SCHEMA = BASE / "config/schemas/sarmak_atomik.schema.json"
BACKUP_ROOT = BASE / "storage/backups"
OUT_DIFF = PROJECT / "storage/reports/task-236-diff-07.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_fidelitas_sarm_07 import (  # noqa: E402
    RECORD_ID,
    SOURCE,
    expected_short_reference,
    parse_source_row,
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dump_jsonl(path: Path, records):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
                    encoding="utf-8")


def build_patch(rec, src, keterangan_mode):
    expected_ref = expected_short_reference(src["substansi"])
    bunyi = (rec.get("bunyi_rekomendasi_saran") or "").strip()
    usulan = (rec.get("usulan_norma_baru") or "").strip()
    if usulan and bunyi != usulan:
        raise SystemExit("Guard: bunyi != usulan; record sudah berubah, audit ulang dulu.")
    if not (rec.get("rujukan_pasal") or "").startswith("**BAB II**"):
        raise SystemExit("Guard: rujukan_pasal bukan nilai tercemar yang diharapkan; audit ulang.")

    patch = {
        "rujukan_pasal": expected_ref,
        "usulan_norma_baru": None,
    }
    if keterangan_mode == "pindah":
        ket = (rec.get("keterangan") or "").strip()
        if ket:
            extra = (rec.get("kolom_tambahan") or "").strip()
            patch["keterangan"] = None
            patch["kolom_tambahan"] = (
                f"{extra}<br><br>Keterangan & Tujuan Kebijakan: {ket}".strip()
                if extra else ket
            )
    return patch


def validate_schema(rec):
    try:
        import jsonschema
    except ImportError:
        return "SKIP (jsonschema tidak tersedia)"
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(rec, schema)
    return "OK"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    ap.add_argument("--keterangan", choices=("pertahankan", "pindah"), default="pertahankan",
                    help="disposisi field keterangan (default: pertahankan sesuai kolom sumber)")
    args = ap.parse_args()

    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    rec = next((r for r in master if r.get("id_usulan") == RECORD_ID), None)
    if rec is None:
        raise SystemExit(f"{RECORD_ID} tidak ditemukan di master")
    src = parse_source_row(SOURCE)
    patch = build_patch(rec, src, args.keterangan)

    changes = []
    candidate = dict(rec)
    candidate.update(patch)
    for field, new in patch.items():
        old = rec.get(field)
        if old == new:
            continue
        changes.append({
            "id_usulan": RECORD_ID,
            "field": field,
            "sebelum": None if old is None else str(old)[:500],
            "sesudah": None if new is None else str(new)[:500],
        })
    schema_status = validate_schema(candidate)

    print(f"Mode            : {'APPLY' if args.apply else 'DRY-RUN'}")
    print(f"Record          : {RECORD_ID}")
    print(f"Keterangan mode : {args.keterangan}")
    print(f"Skema           : {schema_status}")
    print(f"Field berubah   : {len(changes)}")
    for c in changes:
        print(f"  [{c['field']}]")
        print(f"    - {str(c['sebelum'])[:120]}")
        print(f"    + {str(c['sesudah'])[:120]}")
    if schema_status.startswith("FAIL"):
        print("BATAL: kandidat record melanggar skema.")
        return 1
    if not args.apply:
        print("DRY-RUN selesai; tidak ada berkas ditulis.")
        return 0

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-236-fidelitas-{ts}"
    backup.mkdir(parents=True, exist_ok=True)
    for p in (MASTER_JSON, MASTER_JSONL, BATCH):
        shutil.copy2(p, backup / p.name)
    before = {p.name: sha256(p) for p in (MASTER_JSON, MASTER_JSONL, BATCH)}
    print("Backup:", backup)

    for r in master:
        if r.get("id_usulan") == RECORD_ID:
            r.update(patch)
    MASTER_JSON.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    dump_jsonl(MASTER_JSONL, master)

    batch = load_jsonl(BATCH)
    patched = 0
    for r in batch:
        if r.get("id_usulan") == RECORD_ID:
            r.update(patch)
            patched += 1
    dump_jsonl(BATCH, batch)
    print("Batch dipatch :", patched)

    payload = {
        "task": "TASK-236",
        "tanggal": ts,
        "record": RECORD_ID,
        "keterangan_mode": args.keterangan,
        "backup": str(backup),
        "sha256_sebelum": before,
        "sha256_sesudah": {p.name: sha256(p) for p in (MASTER_JSON, MASTER_JSONL, BATCH)},
        "changes": changes,
    }
    OUT_DIFF.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIFF.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Diff:", OUT_DIFF)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
