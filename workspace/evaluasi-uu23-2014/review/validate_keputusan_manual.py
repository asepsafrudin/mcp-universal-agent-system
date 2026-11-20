#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_keputusan_manual.py — validasi ledger keputusan manual HITL.

Memeriksa skema, keberadaan ID, kecocokan hash master & berkas bersih, dan
kesesuaian nama verifikator/validator. `--require-two-person` menjadikan nama
verifikator dan validator wajib berbeda (dua orang).

Read-only. Keluaran: storage/reports/keputusan-manual-validasi.{json,md}
"""

import argparse
import glob
import hashlib
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parents[1]
MASTER_CANDIDATES = [
    PROJECT / "inputs/master/sarmak_master_atomik.json",
    ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json",
]
MASTER = next((p for p in MASTER_CANDIDATES if p.exists()), MASTER_CANDIDATES[0])
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
SCHEMA = PROJECT / "review/keputusan_manual.schema.json"
OUT_JSON = PROJECT / "storage/reports/keputusan-manual-validasi.json"
OUT_MD = PROJECT / "storage/reports/keputusan-manual-validasi.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", default=str(ROOT / "storage/attestations/keputusan-manual.jsonl"))
    ap.add_argument("--require-two-person", action="store_true",
                    help="Verifikator dan validator wajib nama berbeda.")
    args = ap.parse_args()

    import jsonschema

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    by_id = {r["id_usulan"]: r for r in master}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_doc = {d["dokumen_sumber"]: d for d in manifest["dokumen"]}
    master_hash = sha256(MASTER)

    files = sorted(glob.glob(args.path))
    rows, errors, warnings = [], [], []
    for path in files:
        for lineno, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            where = f"{Path(path).name}:{lineno}"
            try:
                row = json.loads(line)
            except Exception as exc:
                errors.append(f"{where}: JSON rusak ({exc})")
                continue
            rows.append(row)
            try:
                jsonschema.validate(row, schema)
            except Exception as exc:
                errors.append(f"{where}: skema: {exc.message}")
                continue

            rid = row["id_usulan"]
            rec = by_id.get(rid)
            if not rec:
                errors.append(f"{where}: id_usulan tidak ada di master: {rid}")
                continue
            if row["sha256_master"] != master_hash:
                errors.append(f"{where}: sha256_master basi")
            doc = rec.get("dokumen_sumber")
            entry = by_doc.get(doc)
            if not entry:
                errors.append(f"{where}: dokumen_sumber tidak ada di manifest: {doc}")
            else:
                clean = PROJECT / entry["berkas_bersih"]
                if clean.exists() and row["sha256_sumber"] != sha256(clean):
                    errors.append(f"{where}: sha256_sumber tidak cocok dengan berkas bersih")
            if row["validator"].strip().lower() == row["verifikator"].strip().lower():
                msg = f"{where}: verifikator dan validator sama ({row['validator']})"
                (errors if args.require_two_person else warnings).append(msg)

    payload = {
        "path": args.path,
        "file": len(files),
        "baris": len(rows),
        "require_two_person": args.require_two_person,
        "warnings": warnings,
        "errors": errors,
        "gate": "LULUS" if not errors else "GAGAL",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Validasi Ledger Keputusan Manual",
        "",
        f"> **Gate:** **{payload['gate']}** · {payload['file']} berkas · {payload['baris']} baris · "
        f"{len(errors)} error · {len(warnings)} peringatan",
        "",
    ]
    if errors:
        lines += ["## Error", ""] + [f"- {e}" for e in errors]
    if warnings:
        lines += ["", "## Peringatan", ""] + [f"- {w}" for w in warnings]
    if not errors and not warnings:
        lines += ["Tidak ada error/peringatan."]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Gate: {payload['gate']} | berkas {payload['file']} | baris {payload['baris']} | "
          f"error {len(errors)} | peringatan {len(warnings)}")
    for e in errors[:20]:
        print("  -", e)
    for w in warnings[:20]:
        print("  ⚠", w)
    print("Artefak:", OUT_JSON)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
