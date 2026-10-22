#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit artefak tata letak naskah pada dataset atomik SARM.

Mendeteksi baris yang terpotong bukan karena margin, yaitu *soft-wrap* hasil
ekstraksi PDF/DOCX yang membeku sebagai ``<br>``. Laporan ditulis ke
``storage/reports/audit_layout_naskah.md`` dan tidak mengubah data apa pun.

Pemakaian:
    /home/aseps/MCP/.venv/bin/python scripts/audit_naskah_layout.py
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

BASE = "/home/aseps/MCP"
ATOMIK_JSON = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
OUT_MD = f"{BASE}/storage/reports/audit_layout_naskah.md"

FIELDS = (
    "bunyi_rekomendasi_saran",
    "usulan_norma_baru",
    "pokok_masalah",
    "substansi_sumber",
    "keterangan",
)

STRUCT_RE = re.compile(
    r"""^(?:
        BAB\s+[IVXLCDM]+
      | Bagian\s+\S+
      | Paragraf\s+\d+
      | Pasal\s+\d+[A-Z]?
      | \(\d+\)
      | \d+[.)]
      | [a-z][.)]
      | [\u2022\-\u2013\u2014]
      | (?:Menimbang|Mengingat|Memutuskan|Menetapkan)\s*:
    )\s*""",
    re.X,
)
END_RE = re.compile(r"[.;:?!]\s*$")
LOWER_RE = re.compile(r"^[a-z]")
HYPHEN_RE = re.compile(r"[A-Za-z]-\s*$")
SLASH_RE = re.compile(r"/\s*$")


def plain(line: str) -> str:
    line = re.sub(r"<\s*br\s*/?\s*>", " ", line, flags=re.I)
    line = re.sub(r"<[^>]+>", "", line)
    return re.sub(r"\s+", " ", line).strip()


def classify_break(prev: str, nxt: str) -> str | None:
    if not prev or not nxt:
        return None
    if STRUCT_RE.match(nxt):
        return None
    if END_RE.search(prev):
        return None
    if HYPHEN_RE.search(prev):
        return "hyphen"
    if SLASH_RE.search(prev):
        return "slash"
    if LOWER_RE.match(nxt):
        return "lowercase"
    if prev.endswith((",", "(")):
        return "punctuation"
    if len(prev.split()) <= 6:
        return "short_line"
    return None


def main() -> int:
    with open(ATOMIK_JSON, encoding="utf-8") as f:
        records = json.load(f)

    hits = Counter()
    cats = Counter()
    per_record: dict[str, int] = defaultdict(int)
    samples: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    fields_with_br = Counter()

    for rec in records:
        rid = rec.get("id_usulan") or "?"
        for field in FIELDS:
            value = rec.get(field) or ""
            if "<br" not in value.lower():
                continue
            fields_with_br[field] += 1
            parts = re.split(r"<\s*br\s*/?\s*>", value, flags=re.I)
            for prev, nxt in zip(parts, parts[1:]):
                p, n = plain(prev), plain(nxt)
                kind = classify_break(p, n)
                if not kind:
                    continue
                hits[field] += 1
                cats[kind] += 1
                per_record[rid] += 1
                if len(samples[field]) < 5:
                    samples[field].append((rid, kind, p[-70:], n[:70]))

    total_breaks = sum(hits.values())
    lines = [
        "# Audit Tata Letak Naskah SARM",
        "",
        f"- Dataset: `{ATOMIK_JSON}`",
        f"- Record: **{len(records)}**",
        f"- Baris terindikasi *soft-wrap*: **{total_breaks}**",
        "",
        "## Sebaran per kolom",
        "",
        "| Kolom | Field dengan `<br>` | Baris artefak |",
        "| :--- | ---: | ---: |",
    ]
    for field in FIELDS:
        lines.append(f"| `{field}` | {fields_with_br.get(field, 0)} | {hits.get(field, 0)} |")
    lines += [
        "",
        "## Kategori pemicu",
        "",
        "| Kategori | Jumlah |",
        "| :--- | ---: |",
    ]
    for kind, count in cats.most_common():
        lines.append(f"| `{kind}` | {count} |")
    lines += [
        "",
        "## Record terpadat",
        "",
        "| ID | Baris artefak |",
        "| :--- | ---: |",
    ]
    for rid, count in sorted(per_record.items(), key=lambda x: -x[1])[:25]:
        lines.append(f"| `{rid}` | {count} |")
    lines += ["", "## Sampel", ""]
    for field, rows in samples.items():
        lines.append(f"### `{field}`")
        lines.append("")
        for rid, kind, prev, nxt in rows:
            lines.append(f"- `{rid}` · `{kind}` · …{prev} ‖ {nxt}…")
        lines.append("")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")

    print(
        f"OK audit: {len(records)} record | {total_breaks} baris artefak | "
        f"{len(per_record)} record terdampak -> {OUT_MD}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
