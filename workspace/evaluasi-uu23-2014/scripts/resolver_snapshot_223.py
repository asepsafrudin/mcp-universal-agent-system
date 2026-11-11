#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rekam output resolver untuk record LAMPIRAN_URUSAN (TASK-223 Fase 2).

Pemakaian:
    .venv/bin/python resolver_snapshot_223.py --output storage/reports/task-223_resolver_baseline.json
"""

import argparse
import hashlib
import importlib.util
import json
import os

BASE = "/home/aseps/MCP"
MASTER = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
GENERATOR = f"{BASE}/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"


def load_resolver():
    spec = importlib.util.spec_from_file_location("gen_resolver", GENERATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--set", choices=("lampiran", "all"), default="lampiran")
    args = ap.parse_args()

    gen = load_resolver()
    records = gen.load_atomik()
    bidang_map, canon_norm, _ = gen.load_lampiran_baseline()
    baseline_pairs = {
        (kode, sub["norm"])
        for kode, info in bidang_map.items()
        if not info.get("is_new")
        for sub in info["subs"]
    }
    multi_fn = getattr(gen, "resolve_multi_sub", None)

    rows = []
    for rec in records:
        target = (rec.get("target_uu23") or "").upper()
        if args.set == "lampiran" and target != "LAMPIRAN_URUSAN":
            continue
        kode, metode = gen.resolve_bidang(rec, canon_norm, bidang_map) if target == "LAMPIRAN_URUSAN" else (None, None)
        sub = gen.lookup_sub(rec, kode, bidang_map) if kode else None
        sub_norm = sub["norm"] if sub else None
        multi = multi_fn(rec) if multi_fn else []
        rows.append({
            "id_usulan": rec.get("id_usulan"),
            "target_uu23": target,
            "bidang_record": rec.get("bidang_urusan"),
            "sub_record": rec.get("sub_bidang_urusan"),
            "naskah_asli_ref": rec.get("naskah_asli_ref"),
            "sub_urusan_baseline": rec.get("sub_urusan_baseline"),
            "resolver_kode": kode,
            "resolver_metode": metode,
            "sub_kode": kode,
            "sub_nama": sub["nama"] if sub else None,
            "sub_norm": sub_norm,
            "pair_valid": bool(kode and sub_norm and (kode, sub_norm) in baseline_pairs),
            "multi_sub": multi,
        })

    rows.sort(key=lambda r: r["id_usulan"])
    output = {
        "task": "TASK-223",
        "fase": "Fase 2",
        "generator": GENERATOR,
        "generator_sha256": sha256_file(GENERATOR),
        "master_sha256": sha256_file(MASTER),
        "set": args.set,
        "n_master": len(records),
        "n_rows": len(rows),
        "n_pair_valid": sum(1 for r in rows if r["pair_valid"]),
        "metode": {},
        "record": rows,
    }
    from collections import Counter
    output["metode"] = dict(Counter(r["resolver_metode"] for r in rows))

    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"✅ {args.output} | rows={len(rows)} | pair_valid={output['n_pair_valid']} | metode={output['metode']}")


if __name__ == "__main__":
    main()
