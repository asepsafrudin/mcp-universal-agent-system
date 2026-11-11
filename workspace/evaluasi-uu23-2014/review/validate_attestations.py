#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_attestations.py — validasi berkas atestasi review terhadap skema & hash.

Read-only. Menolak atestasi yang:
  - tidak sesuai `review/atestasi.schema.json`,
  - hash-nya tidak lagi cocok dengan snapshot bahan (snapshot berubah setelah review),
  - menunjuk id_usulan/field yang tidak ada di dataset.

Pemakaian:
    .venv/bin/python review/validate_attestations.py storage/attestations/*.jsonl
    ... --min-rows 1   # gagal bila belum ada atestasi aktif (anti hijau hampa)
"""

import argparse
import hashlib
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
SCHEMA = PROJECT / "review/atestasi.schema.json"

FIELDS = {
    "pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "rujukan_pasal",
    "substansi_sumber", "kewenangan_pusat", "kewenangan_provinsi", "kewenangan_kab_kota",
    "keterangan",
}
VERDICTS = {"SETUJU", "KOREKSI", "KOSONGKAN", "FLAG"}
REQUIRED = ("id_usulan", "field", "verdict", "reviewer", "ts", "sha256_master", "sha256_sumber")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_schema(rec) -> list:
    """Validasi minimal yang setara schema (tanpa dependensi jsonschema)."""
    errs = []
    for k in REQUIRED:
        if k not in rec:
            errs.append(f"field wajib hilang: {k}")
    extra = set(rec) - set(REQUIRED) - {"nilai_koreksi", "catatan"}
    if extra:
        errs.append(f"field tak dikenal: {sorted(extra)}")
    if rec.get("verdict") not in VERDICTS:
        errs.append(f"verdict tak sah: {rec.get('verdict')!r}")
    if rec.get("verdict") == "KOREKSI" and len(str(rec.get("nilai_koreksi") or "").strip()) < 3:
        errs.append("KOREKSI wajib nilai_koreksi (>=3 char)")
    if len(str(rec.get("reviewer") or "").strip()) < 2:
        errs.append("reviewer wajib (>=2 char)")
    return errs


def main():
    ap = argparse.ArgumentParser(description="Validasi berkas atestasi review.")
    ap.add_argument("paths", nargs="+", help="Berkas .jsonl atestasi.")
    ap.add_argument("--min-rows", type=int, default=0,
                    help="Gagal bila jumlah baris atestasi kurang dari nilai ini (anti hijau hampa).")
    args = ap.parse_args()

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    print(f"Skema: {schema['$id']}")
    master_hash = sha256_file(MASTER)
    known = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}

    total = ok = 0
    problems = []
    for pat in args.paths:
        for p in sorted(Path().glob(pat)) if any(c in pat for c in "*?[") else [Path(pat)]:
            if not p.exists():
                problems.append(f"{p}: berkas tidak ditemukan")
                continue
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                line = line.strip()
                if not line:
                    continue
                total += 1
                try:
                    rec = json.loads(line)
                except Exception as e:
                    problems.append(f"{p.name}:{i}: JSON rusak ({e})")
                    continue
                errs = validate_schema(rec)
                if rec.get("sha256_master") != master_hash:
                    errs.append("sha256_master tidak cocok snapshot saat ini")
                if rec.get("id_usulan") not in known:
                    errs.append(f"id_usulan tak dikenal: {rec.get('id_usulan')}")
                elif rec.get("field") not in known.get(rec["id_usulan"], {}):
                    errs.append(f"field '{rec.get('field')}' tak ada di record")
                if errs:
                    problems.append(f"{p.name}:{i}: " + "; ".join(errs))
                else:
                    ok += 1

    if total < args.min_rows:
        problems.append(f"jumlah atestasi {total} < minimum {args.min_rows}")
    print("=" * 74)
    print(f"  • baris diperiksa : {total}")
    print(f"  • sah             : {ok}")
    print(f"  • bermasalah      : {len(problems)}")
    if total == 0 and args.min_rows == 0:
        print("      ! PERINGATAN: tidak ada atestasi aktif; gerbang hampa.")
    for pr in problems[:25]:
        print(f"      - {pr}")
    if len(problems) > 25:
        print(f"      ... dan {len(problems) - 25} lagi")
    print(f"  • GATE            : {'LULUS' if not problems else 'GAGAL'}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
