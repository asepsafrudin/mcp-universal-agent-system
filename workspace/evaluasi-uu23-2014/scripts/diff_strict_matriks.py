#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diff_strict_matriks.py — diff baris-per-baris matriks strict vs matriks terbit.

Membandingkan penempatan setiap record (I/II/II-C/III -> I/II/K1–K4) dan memastikan
preview yang dihasilkan renderer identik dengan peta presentasi strict. Read-only
terhadap matriks terbit.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/diff_strict_matriks.py \
        --preview /tmp/matriks-strict/matriks-komparasi-perubahan-uu23-redline.md
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
PUBLISHED = BASE / "workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md"
STRICT_MAP = PROJECT / "storage/reports/strict-presentasi.jsonl"
OUT_JSON = PROJECT / "storage/reports/task-238-diff-strict.json"
OUT_MD = PROJECT / "storage/reports/task-238-diff-strict.md"

SECTIONS = ["I", "II", "K1", "K2", "K3", "K4"]
SECTION_KEY = {
    "I": "I_REDLINE_BATANG",
    "II": "II_REDLINE_LAMPIRAN",
    "K1": "K1_KAJIAN_EKSPLISIT",
    "K2": "K2_KAJIAN_PERMASALAHAN",
    "K3": "K3_HARMONISASI_KLARIFIKASI",
    "K4": "K4_STATUS_TINDAK_LANJUT",
}
KEY_SECTION = {v: k for k, v in SECTION_KEY.items()}
HEADING_RE = re.compile(r"^##\s")
BAGIAN_RE = re.compile(r"BAGIAN (K[1-4]|II-C|III|II|I)(?![A-Z-])")
ID_RE = re.compile(r"ID: (SARM-[A-Z0-9-]+)")


def heading_section(line):
    if not HEADING_RE.match(line):
        return None
    m = BAGIAN_RE.search(line)
    return m.group(1) if m else None


def parse_matrix(path):
    """Kembalikan {id_usulan: bagian} dari penanda `ID: SARM-...` per baris."""
    rows, section = {}, None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            sec = heading_section(line)
            if sec:
                section = sec
                continue
            m = ID_RE.search(line)
            if m and section:
                rid = m.group(1)
                if rid in rows:
                    raise ValueError(f"{path}: ID ganda {rid}")
                rows[rid] = section
    return rows


def load_map():
    result = {}
    with open(STRICT_MAP, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            result[row["id_usulan"]] = row
    return result


def main():
    ap = argparse.ArgumentParser(description="Diff matriks strict vs matriks terbit (TASK-238).")
    ap.add_argument("--preview", required=True, help="Markdown hasil dry-run renderer strict.")
    ap.add_argument("--published", default=str(PUBLISHED), help="Markdown matriks terbit.")
    ap.add_argument("--out-json", default=str(OUT_JSON))
    ap.add_argument("--out-md", default=str(OUT_MD))
    args = ap.parse_args()

    published = parse_matrix(args.published)
    preview = parse_matrix(args.preview)
    strict_map = load_map()

    missing = sorted(set(published) - set(preview))
    added = sorted(set(preview) - set(published))
    map_mismatch = sorted(rid for rid, row in strict_map.items()
                          if preview.get(rid) != KEY_SECTION[row["section"]])
    unknown = sorted(set(strict_map) - set(published))

    transitions = Counter()
    records = []
    for rid, row in sorted(strict_map.items()):
        target = KEY_SECTION[row["section"]]
        origin = published.get(rid, "HILANG")
        transitions[(origin, target)] += 1
        if origin != target:
            records.append({
                "id_usulan": rid,
                "asal": origin,
                "tujuan": target,
                "alasan": row.get("alasan"),
                "lokus": row.get("lokus"),
                "badge": row.get("badge"),
            })

    gate = {
        "published_778": len(published) == 778,
        "preview_778": len(preview) == 778,
        "peta_778": len(strict_map) == 778,
        "tanpa_hilang": not missing,
        "tanpa_baru": not added,
        "preview_sama_dengan_peta": not map_mismatch,
        "tanpa_record_asing": not unknown,
    }
    gate["lulus"] = all(gate.values())

    out = {
        "task": "TASK-238",
        "sumber": {"terbit": args.published, "preview": args.preview,
                   "peta": str(STRICT_MAP)},
        "ringkasan": {
            "n_terbit": len(published),
            "n_preview": len(preview),
            "n_peta": len(strict_map),
            "n_tetap": sum(n for (a, b), n in transitions.items() if a == b),
            "n_pindah": len(records),
            "n_hilang": len(missing),
            "n_baru": len(added),
            "n_peta_tidak_cocok": len(map_mismatch),
        },
        "matriks_perpindahan": {f"{a}->{b}": n for (a, b), n in sorted(transitions.items())},
        "gate": gate,
        "per_record": records,
    }
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# TASK-238 — Diff Matriks Strict vs Matriks Terbit",
        "",
        f"**Matriks terbit:** `{args.published}`  ",
        f"**Preview strict:** `{args.preview}`  ",
        f"**Peta presentasi:** `{STRICT_MAP}`",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Nilai |",
        "| :--- | ---: |",
        f"| Record terbaca (terbit) | {len(published)} |",
        f"| Record terbaca (preview) | {len(preview)} |",
        f"| Record di peta | {len(strict_map)} |",
        f"| Tetap di bagian yang sama | {out['ringkasan']['n_tetap']} |",
        f"| Pindah bagian | {len(records)} |",
        f"| Hilang | {len(missing)} |",
        f"| Baru | {len(added)} |",
        f"| Preview tidak cocok peta | {len(map_mismatch)} |",
        "",
        "## Matriks perpindahan",
        "",
        "| Asal | " + " | ".join(SECTIONS) + " | Total |",
        "| :--- | " + " | ".join("---:" for _ in SECTIONS) + " | ---: |",
    ]
    for origin in ("I", "II", "II-C", "III"):
        counts = [transitions.get((origin, s), 0) for s in SECTIONS]
        if sum(counts):
            lines.append(f"| {origin} | " + " | ".join(str(c) for c in counts)
                         + f" | {sum(counts)} |")
    totals = [sum(n for (a, b), n in transitions.items() if b == s) for s in SECTIONS]
    lines.append("| **Total** | " + " | ".join(str(c) for c in totals)
                 + f" | **{sum(totals)}** |")
    lines += ["", "## Gate", ""]
    for key, value in gate.items():
        lines.append(f"- `{key}`: **{value}**")
    lines += ["", "## Record berpindah", "",
              "| ID | Asal → Tujuan | Alasan | Lokus baru |",
              "| :--- | :---: | :--- | :--- |"]
    for row in records:
        lines.append(f"| `{row['id_usulan']}` | {row['asal']} → {row['tujuan']} | "
                     f"`{row['alasan']}` | {row['lokus']} |")
    lines.append("")
    Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(f"✅ {args.out_json}")
    print(f"✅ {args.out_md}")
    print(json.dumps(out["ringkasan"], ensure_ascii=False, indent=1))
    if not gate["lulus"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
