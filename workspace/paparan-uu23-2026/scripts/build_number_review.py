#!/usr/bin/env python3
"""Bangun antrean review angka kartu L3.

Menulis storage/reports/review-angka-l3.md — satu baris per WARNING
`semantic_number`, lengkap dengan konteks kartu dan dugaan penyebab.
Tidak mengubah kartu; keputusan tetap di tangan peninjau.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import common
import semantic_lib

OUT = common.REPORT_DIR / "review-angka-l3.md"
MESSAGE_RE = re.compile(r"'([^']+)'")


def card_fields(card: dict) -> list[tuple[str, str]]:
    fields = [("judul", str(card.get("judul", ""))), ("inti", str(card.get("inti_pesan", "")))]
    fields += [("poin", str(item)) for item in card.get("poin") or []]
    for item in card.get("data") or []:
        if isinstance(item, dict):
            fields.append(("data.nilai", str(item.get("nilai", ""))))
            fields.append(("data.konteks", str(item.get("konteks", ""))))
    for item in card.get("anomali") or []:
        if isinstance(item, dict):
            fields.append(("anomali", str(item.get("deskripsi", ""))))
    fields += [("kutipan", str(item)) for item in card.get("kutipan") or []]
    fields += [("parafrase", str(item)) for item in card.get("parafrase") or []]
    return fields


def to_float(value: str) -> float | None:
    try:
        return float(str(value).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def has_fraction(value: str) -> bool:
    """Benar bila token punya bagian pecahan yang bukan nol (mis. 14,8 atau 0.379)."""
    return bool(re.search(r"[.,]\d*[1-9]", str(value)))


def describe(number: str, page_numbers: list[str]) -> tuple[str, str]:
    target = to_float(number)
    if target is None:
        return "perlu_review", ""
    for raw in page_numbers:
        value = to_float(raw)
        if not value:
            continue
        if not (has_fraction(raw) or has_fraction(number)):
            continue
        for factor in (10, 100, 1000):
            if abs(value * factor - target) < 1e-9:
                return "desimal_geser", f"{raw} × {factor}"
            if abs(value / factor - target) < 1e-9:
                return "desimal_geser", f"{raw} ÷ {factor}"
    if 1900 <= target <= 2099 and float(target).is_integer():
        return "tahun", ", ".join(raw for raw in page_numbers if raw.startswith(str(int(target))[:2]))[:60]
    related = [raw for raw in page_numbers if number in raw or raw in number]
    return "perlu_review", ", ".join(related[:5])


def main() -> int:
    rows: list[dict] = []
    for path in sorted((common.PROJECT / "storage" / "semantic").glob("*.json")):
        sidecar = common.read_json(path)
        slug = sidecar.get("slug") or path.stem
        normalized = common.NORMALIZED_DIR / f"{slug}.md"
        if not normalized.exists():
            continue
        _, body = common.strip_frontmatter(normalized.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        pages = common.page_segments(main_body)
        for key, entry in (sidecar.get("model_cards") or {}).items():
            card = entry.get("card") or {}
            if not isinstance(card, dict):
                continue
            page_text = pages.get(int(key), "")
            page_numbers = sorted(semantic_lib.extract_numbers(page_text))
            fields = card_fields(card)
            for finding in entry.get("findings") or []:
                if finding.get("gate") != "semantic_number":
                    continue
                match = MESSAGE_RE.search(finding.get("message", ""))
                if not match:
                    continue
                number = match.group(1)
                context = next((f"{name}: {text}" for name, text in fields if number in text), "")
                category, detail = describe(number, page_numbers)
                rows.append({
                    "slug": slug,
                    "page": int(key),
                    "number": number,
                    "category": category,
                    "detail": detail,
                    "context": context[:220],
                })

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["category"]] = counts.get(row["category"], 0) + 1

    lines = [
        "# Antrean Review Angka Kartu L3",
        "",
        f"Dibuat: {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        "",
        "Sumber: WARNING `semantic_number` pada kartu L3 (`storage/semantic/`).",
        "Antrean ini **tidak** mengubah kartu. Setiap baris harus diputuskan:",
        "koreksi angka, tandai turunan/hitungan, atau pindahkan ke `anomali`.",
        "",
        "## Ringkasan",
        "",
        f"- Temuan angka: **{len(rows)}**",
        f"- `desimal_geser`: **{counts.get('desimal_geser', 0)}** — dugaan koma desimal hilang/bergeser",
        f"- `tahun`: **{counts.get('tahun', 0)}** — angka tahun, bukan data",
        f"- `perlu_review`: **{counts.get('perlu_review', 0)}** — belum ada penjelasan otomatis",
        "",
        "## Baris Antrean",
        "",
        "| Dokumen | Hlm | Angka | Kategori | Petunjuk | Konteks kartu |",
        "| :--- | ---: | ---: | :--- | :--- | :--- |",
    ]
    order = {"desimal_geser": 0, "tahun": 1, "perlu_review": 2}
    for row in sorted(rows, key=lambda item: (order.get(item["category"], 9), item["slug"], item["page"])):
        context = row["context"].replace("|", "\\|")
        lines.append(
            f"| {row['slug']} | {row['page']} | {row['number']} | {row['category']} "
            f"| {row['detail']} | {context} |"
        )
    lines += ["", "## Catatan", "",
              "- `desimal_geser` sering berasal dari label grafik (mis. `14,8` vs `148`).",
              "- `tahun` biasanya lahir dari konteks naratif; pastikan tahun itu memang ada di halaman.",
              "- Setelah diputuskan, jalankan `run_semantic.py --merge-only` untuk menghitung ulang temuan.",
              ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"✅ antrean -> {OUT.relative_to(common.PROJECT)} ({len(rows)} baris)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
