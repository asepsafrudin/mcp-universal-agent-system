#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""inventory_gap_lampiran.py — inventaris read-only gap Lampiran UU 23/2014.

Menjawab dua pertanyaan:
  1. Sub-urusan baseline mana yang **tidak memiliki** record saran/masukan?
  2. Usulan mana yang **tidak ada di baseline** (sub-urusan baru / bidang baru)?

Pencocokan: normalisasi nama → exact, lalu kemiripan (`difflib`, rasio >= 0.75).
Kemiripan hanya untuk mengurangi false-negative; setiap kecocokan fuzzy dicatat
agar dapat diverifikasi manual.

Pemakaian:
    .venv/bin/python .../inventory_gap_lampiran.py
Output:
    storage/reports/gap_lampiran_uu23.json
    storage/reports/gap_lampiran_uu23.csv
"""

import csv
import difflib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
OUT_JSON = ROOT / "storage/reports/gap_lampiran_uu23.json"
OUT_CSV = ROOT / "storage/reports/gap_lampiran_uu23.csv"
FUZZY_MIN = 0.75


def clean(text):
    text = re.sub(r"<br\s*/?>", " ", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm(text):
    return re.sub(r"[^a-z0-9]", "", clean(text).lower())


def similarity(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def best_match(name_norm, candidates):
    """-> (kunci, skor, metode) untuk nama terhadap daftar kandidat ternormalisasi."""
    if name_norm in candidates:
        return name_norm, 1.0, "EXACT"
    scored = [(similarity(name_norm, c), c) for c in candidates]
    score, key = max(scored, default=(0.0, None))
    return key, round(score, 3), ("FUZZY" if score >= FUZZY_MIN else "TIDAK_COCOK")


def main():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    records = [r for r in json.loads(MASTER.read_text(encoding="utf-8"))
               if r.get("target_uu23") == "LAMPIRAN_URUSAN"]

    bidang_rows = []
    sub_index = {}          # norm(sub) -> (bidang, nama asli)
    for b in baseline["data_komparasi"]:
        for s in b.get("sub_urusan_list") or []:
            sub_index[norm(s.get("nama_sub_urusan"))] = (b.get("nama_bidang"), s.get("nama_sub_urusan"))

    # 1) setiap record dipetakan ke sub-urusan baseline terbaik
    record_map = []
    hit = defaultdict(list)
    for r in records:
        name = r.get("sub_bidang_urusan")
        key, score, method = best_match(norm(name), sub_index)
        entry = {
            "id_usulan": r.get("id_usulan"),
            "bidang_record": clean(r.get("bidang_urusan")),
            "sub_record": clean(name),
            "kelas_lampiran": r.get("kelas_lampiran"),
            "sub_baseline": sub_index[key][1] if key in sub_index else None,
            "bidang_baseline": sub_index[key][0] if key in sub_index else None,
            "skor": score,
            "metode": method,
        }
        record_map.append(entry)
        if method != "TIDAK_COCOK":
            hit[key].append(entry["id_usulan"])

    # 2) coverage per bidang/sub
    for b in baseline["data_komparasi"]:
        subs = []
        for s in b.get("sub_urusan_list") or []:
            key = norm(s.get("nama_sub_urusan"))
            subs.append({
                "nama_sub_urusan": s.get("nama_sub_urusan"),
                "n_record": len(hit.get(key, [])),
                "record": hit.get(key, [])[:5],
            })
        bidang_rows.append({
            "nama_bidang": b.get("nama_bidang"),
            "is_new_bidang": bool(b.get("is_new_bidang")),
            "n_sub_urusan": len(subs),
            "n_record_bidang": sum(x["n_record"] for x in subs),
            "n_sub_tanpa_record": sum(1 for x in subs if x["n_record"] == 0),
            "sub_urusan": subs,
        })

    # 3) usulan yang tidak terpetakan / bidang baru
    unmatched = [x for x in record_map if x["metode"] == "TIDAK_COCOK"]
    baseline_bidang = {norm(b.get("nama_bidang")) for b in baseline["data_komparasi"]}
    new_bidang = sorted({x["bidang_record"] for x in record_map
                         if x["bidang_record"] and norm(x["bidang_record"]) not in baseline_bidang})

    total_sub = sum(r["n_sub_urusan"] for r in bidang_rows)
    total_sub_kosong = sum(r["n_sub_tanpa_record"] for r in bidang_rows)
    payload = {
        "sumber_baseline": str(BASELINE),
        "sumber_master": str(MASTER),
        "fuzzy_min": FUZZY_MIN,
        "ringkasan": {
            "n_bidang_baseline": len(bidang_rows),
            "n_sub_urusan_baseline": total_sub,
            "n_record_lampiran": len(records),
            "n_record_terpetakan": len(records) - len(unmatched),
            "n_record_tidak_terpetakan": len(unmatched),
            "n_sub_tanpa_record": total_sub_kosong,
            "n_bidang_tanpa_record": sum(1 for r in bidang_rows if r["n_record_bidang"] == 0),
            "n_usulan_bidang_baru": len(new_bidang),
        },
        "bidang": bidang_rows,
        "record_tidak_terpetakan": unmatched,
        "usulan_bidang_baru": new_bidang,
    }

    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["bidang", "sub_urusan", "n_record", "status"])
        for r in bidang_rows:
            for s in r["sub_urusan"]:
                w.writerow([r["nama_bidang"], s["nama_sub_urusan"], s["n_record"],
                            "ADA_MASUKAN" if s["n_record"] else "TANPA_MASUKAN"])

    s = payload["ringkasan"]
    print(f"bidang baseline      : {s['n_bidang_baseline']}")
    print(f"sub-urusan baseline  : {s['n_sub_urusan_baseline']}")
    print(f"record lampiran      : {s['n_record_lampiran']}")
    print(f"  terpetakan         : {s['n_record_terpetakan']}")
    print(f"  tidak terpetakan   : {s['n_record_tidak_terpetakan']}")
    print(f"sub tanpa masukan    : {s['n_sub_tanpa_record']}")
    print(f"bidang tanpa record  : {s['n_bidang_tanpa_record']}")
    print(f"usulan bidang baru   : {s['n_usulan_bidang_baru']} {new_bidang}")
    print(f"\nartefak: {OUT_JSON} · {OUT_CSV}")


if __name__ == "__main__":
    main()
