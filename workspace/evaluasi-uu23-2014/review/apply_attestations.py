#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_attestations.py — terapkan atestasi review ke dataset (dry-run default).

Kebijakan gerbang (lihat project.json / AGENTS.md):
  - DEFAULT = dry-run. Tidak menulis apa pun.
  - `--emit` menulis SALINAN terkoreksi ke `storage/derived/` (tidak menyentuh data kanonik).
  - `--apply --target <path>` menulis ke dataset target dengan backup `.bak` lebih dulu;
    hanya dipakai setelah persetujuan eksplisit pemilik.

Verdict `FLAG` TIDAK mengubah data dan tetap tercatat sebagai penghalang status "selesai".

Pemakaian:
    .venv/bin/python review/apply_attestations.py storage/attestations/*.jsonl
    .venv/bin/python review/apply_attestations.py storage/attestations/*.jsonl --emit
    .venv/bin/python review/apply_attestations.py ... --apply --target <path>
"""

import argparse
import json
import shutil
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
DERIVED = PROJECT / "storage/derived"


def load_lines(paths):
    recs = []
    for pat in paths:
        for p in sorted(Path().glob(pat)) if any(c in pat for c in "*?[") else [Path(pat)]:
            if p.exists():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        recs.append(json.loads(line))
    return recs


def main():
    ap = argparse.ArgumentParser(description="Terapkan atestasi review (default dry-run).")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--emit", action="store_true", help="Tulis salinan terkoreksi ke storage/derived/.")
    ap.add_argument("--apply", action="store_true", help="Tulis ke dataset target (butuh --target).")
    ap.add_argument("--target", help="Path dataset kanonik (mis. storage/processed/.../sarmak_master_atomik.json).")
    args = ap.parse_args()

    atts = load_lines(args.paths)
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    by_id = {r["id_usulan"]: r for r in master}

    plan, flags, unknown = defaultdict(dict), [], []
    per_verdict = Counter()
    for a in atts:
        per_verdict[a["verdict"]] += 1
        rec = by_id.get(a["id_usulan"])
        if rec is None:
            unknown.append(a["id_usulan"])
            continue
        if a["verdict"] == "FLAG":
            flags.append(f"{a['id_usulan']}/{a['field']}: {a.get('catatan') or '(tanpa catatan)'}")
            continue
        if a["verdict"] == "KOREKSI":
            plan[a["id_usulan"]][a["field"]] = a["nilai_koreksi"]
        elif a["verdict"] == "KOSONGKAN":
            plan[a["id_usulan"]][a["field"]] = ""

    print("=" * 74)
    print("APPLY ATESTASI" + (" — DRY RUN" if not args.apply else " — APPLY"))
    print("=" * 74)
    print(f"  • atestasi dibaca   : {len(atts)}  {dict(per_verdict)}")
    print(f"  • record terpengaruh: {len(plan)}")
    print(f"  • perubahan field   : {sum(len(v) for v in plan.values())}")
    print(f"  • penghalang (FLAG) : {len(flags)}")
    for f in flags[:10]:
        print(f"      ! {f}")
    if unknown:
        print(f"  • id tak dikenal    : {len(set(unknown))}")

    examples = 0
    for rid, changes in list(plan.items())[:5]:
        for field, new in changes.items():
            old = str(by_id[rid].get(field) or "")
            print(f"      ~ {rid} / {field}: {len(old)} -> {len(str(new))} char")
            examples += 1
    if len(plan) > 5:
        print(f"      ... ({len(plan) - 5} record lain)")

    if not args.apply:
        print("  • MODE              : dry-run — tidak ada berkas data yang ditulis")
        if args.emit:
            out = DERIVED / "sarmak_master_atomik.ateleted.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            for rid, changes in plan.items():
                by_id[rid].update(changes)
            out.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  • salinan terkoreksi: {out.relative_to(PROJECT)}")
        return 0

    if not args.target:
        print("  • GAGAL             : --apply wajib disertai --target")
        return 1
    target = Path(args.target)
    if not target.exists():
        print(f"  • GAGAL             : target tidak ada: {target}")
        return 1
    bak = target.with_suffix(target.suffix + f".bak.{datetime.now():%Y%m%d_%H%M%S}")
    shutil.copy2(target, bak)
    data = json.loads(target.read_text(encoding="utf-8"))
    idx = {r["id_usulan"]: r for r in data}
    touched = 0
    for rid, changes in plan.items():
        if rid in idx:
            idx[rid].update(changes)
            touched += 1
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  • backup            : {bak}")
    print(f"  • ditulis           : {target} ({touched} record)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
