#!/usr/bin/env python3
"""L3 seed deterministik — bahan yang boleh dipakai model untuk kartu semantik.

Membaca: storage/reports/elements.json, storage/normalized/, storage/reports/numeric-gate.json
Menulis: storage/semantic/<slug>.json (pages[].seed) — TANPA memanggil model.
Halaman COVER/CLOSING/SECTION_DIVIDER/OUTLINE dilewati (tidak perlu analisis mahal).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import common
import semantic_lib

SKIP_ARCHETYPES = {"COVER", "CLOSING", "SECTION_DIVIDER", "OUTLINE"}


def title_hint(page_text: str) -> str:
    for line in page_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("# ").strip()[:100]
    for line in page_text.splitlines():
        stripped = line.strip()
        if len(stripped) >= 6 and not stripped.startswith("|") and not stripped.startswith("<!--"):
            return stripped[:100]
    return ""


def page_map(path: Path) -> dict[int, dict]:
    if not path.exists():
        return {}
    payload = common.read_json(path)
    return {page["page"]: page for page in payload.get("pages") or []
            if isinstance(page, dict) and isinstance(page.get("page"), int)}


def layout_title(geometry_page: dict, layout_page: dict) -> str:
    ids = set()
    for region in layout_page.get("regions") or []:
        if region.get("role") == "title":
            ids.update(region.get("block_ids") or [])
    parts = []
    for block in geometry_page.get("blocks") or []:
        if block.get("id") in ids and block.get("type") == "text":
            parts.extend(line.get("text", "") for line in block.get("lines") or [])
    return " ".join(parts).strip()[:160]


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun seed L3 per halaman")
    parser.add_argument("--only", default=None)
    parser.add_argument("--pages", default=None, help="Daftar halaman dipisah koma (opsional)")
    args = parser.parse_args()

    elements_path = common.REPORT_DIR / "elements.json"
    if not elements_path.exists():
        print("❌ elements.json belum ada; jalankan build_elements.py")
        return 1
    elements = {doc["slug"]: doc for doc in common.read_json(elements_path)["documents"]}

    gate_path = common.REPORT_DIR / "numeric-gate.json"
    gate = {}
    if gate_path.exists():
        for doc in common.read_json(gate_path)["documents"]:
            gate[doc["slug"]] = doc

    wanted_pages = {int(p) for p in args.pages.split(",")} if args.pages else None
    written = 0
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        if args.only and args.only.lower() not in slug:
            continue
        if slug not in elements:
            continue
        norm = common.context_path(slug)
        if not norm.exists():
            continue
        _, body = common.strip_frontmatter(norm.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        pages_text = common.page_segments(main_body)
        layout_pages = page_map(common.PROJECT / "storage" / "layout" / f"{slug}.json")
        geometry_pages = page_map(common.GEOMETRY_DIR / f"{slug}.json")

        pages = []
        for page in elements[slug]["pages"]:
            number = page["page"]
            if wanted_pages and number not in wanted_pages:
                continue
            layout_page = layout_pages.get(number) or {}
            if (page["archetype"] in SKIP_ARCHETYPES
                    or layout_page.get("archetype") in SKIP_ARCHETYPES):
                continue
            text = pages_text.get(number, "")
            refs = semantic_lib.extract_refs(text)
            pages.append(
                {
                    "page": number,
                    "archetype": page["archetype"],
                    "layout_archetype": layout_page.get("archetype") or "",
                    "layout_confidence": layout_page.get("confidence"),
                    "order_mode": layout_page.get("order_mode") or "",
                    "title_hint": layout_title(geometry_pages.get(number) or {}, layout_page)
                    or title_hint(text),
                    "text_chars": len(text.strip()),
                    "numbers": sorted(semantic_lib.allowed_numbers(text)),
                    "list_lengths": semantic_lib.list_lengths(text),
                    "refs": refs,
                    "images": [i for i in page["images"] if i["kind"] in ("embedded_scan", "figure")],
                    "pairs": page["pairs"],
                    "anomalies": [
                        f for f in (gate.get(slug, {}).get("findings", []) + gate.get(slug, {}).get("cross_page", []))
                        if f.get("page") == number
                    ],
                }
            )

        sidecar_path = common.PROJECT / "storage" / "semantic" / f"{slug}.json"
        existing = common.read_json(sidecar_path) if sidecar_path.exists() else {}
        common.write_json(
            sidecar_path,
            {
                "slug": slug,
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "model_cards": existing.get("model_cards", {}),
                "seeds": pages,
            },
        )
        written += 1
        print(f"{slug[:52]:52s} seed halaman={len(pages)}")

    print(f"\n✅ {written} dokumen -> storage/semantic/*.json (seeds)")
    return 0


if __name__ == "__main__":
    sys.exit(main())