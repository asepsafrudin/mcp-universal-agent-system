#!/usr/bin/env python3
"""Bangun PageModel v2 dari artefak tata letak (TASK-283 / P0.1, shadow mode).

Input  : storage/geometry/<slug>.json, storage/layout/<slug>.json,
         storage/elements/<slug>.json, storage/extracted/_meta/<slug>.meta.json
Output : storage/pagemodel-v2/<slug>.json, storage/reports/pagemodel-v2.{md,json}
Read-only terhadap kanonik (extracted/normalized/pointers/geometry/layout/elements).
Deterministik: tanpa timestamp; urutan & JSON stabil (indent=2, sort_keys=True).

Mode aman: `--dry-run` adalah default; berkas hanya ditulis dengan `--apply`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import common
import identity
import pagemodel_v2

SCHEMA_PATH = common.PROJECT / "storage" / "pagemodel-v2" / "schema.json"
MANIFEST_NAME = "pagemodel-v2.json"
REPORT_NAME = "pagemodel-v2.md"


def load_json(path: Path, label: str, slug: str):
    if not path.exists():
        raise SystemExit(f"❌ {label} hilang untuk {slug}: {rel(path)}")
    return common.read_json(path)


def page_index(payload: dict) -> dict[int, dict]:
    return {int(page.get("page") or 0): page for page in payload.get("pages") or []}


def build_one(slug: str, meta: dict, legacy_order: bool = False) -> dict:
    geometry = load_json(common.GEOMETRY_DIR / f"{slug}.json", "geometry", slug)
    layout = load_json(common.LAYOUT_DIR / f"{slug}.json", "layout", slug)
    elements = load_json(common.ELEMENTS_DIR / f"{slug}.json", "elements", slug)

    # Ekstraksi vector_density dari irisan drawing PDF jika tersedia
    try:
        import fitz
        pdf_path = None
        if meta.get("converted", {}).get("pdf"):
            candidate = Path(meta["converted"]["pdf"])
            if candidate.exists():
                pdf_path = candidate
        if not pdf_path:
            candidate = common.source_path(meta)
            if candidate.suffix.lower() == ".pdf" and candidate.exists():
                pdf_path = candidate
        if pdf_path and pdf_path.exists():
            doc_fitz = fitz.open(str(pdf_path))
            for ep in elements.get("pages") or []:
                pnum = int(ep.get("page") or 0)
                page_idx = pnum - 1
                if 0 <= page_idx < len(doc_fitz):
                    drawings = doc_fitz[page_idx].get_drawings()
                    for img in ep.get("images") or []:
                        if img.get("kind") in pagemodel_v2.FIGURE_KINDS and img.get("bbox"):
                            ibox = fitz.Rect(img["bbox"])
                            area = max(0.0, ibox.width * ibox.height)
                            inside = [d for d in drawings if fitz.Rect(d["rect"]).intersects(ibox)]
                            density = round(len(inside) / (area / 1000.0), 3) if area > 0 else 0.0
                            img["vector_density"] = density
            doc_fitz.close()
    except Exception:
        pass

    sem_path = common.PROJECT / "storage" / "semantic" / f"{slug}.json"
    sem_data = common.read_json(sem_path) if sem_path.exists() else {}
    model_cards = sem_data.get("model_cards") or {}

    fingerprint = identity.source_fingerprint(meta)
    layout_pages = page_index(layout)
    element_pages = page_index(elements)

    pages = []
    units: dict[str, dict] = {}
    gate = {"missing": [], "extra": [], "duplicated": [], "mismatched": [], "expected": 0}
    diagnostics = {"cards": 0, "figures": 0, "merged_or_missing_cells": 0,
                   "recovered_spanned_cells": 0, "regions": 0}
    for geometry_page in geometry.get("pages") or []:
        number = int(geometry_page.get("page") or 0)
        sem_page = model_cards.get(str(number))
        page_payload, page_units, page_diagnostics = pagemodel_v2.build_page(
            slug, number, geometry_page, layout_pages.get(number) or {},
            element_pages.get(number) or {}, fingerprint, semantic_page=sem_page,
            legacy_order=legacy_order)
        pages.append(page_payload)
        units.update({f"{number}:{key}": value for key, value in page_units.items()})
        for key in diagnostics:
            diagnostics[key] += page_diagnostics.get(key, 0)

        page_gate = pagemodel_v2.coverage_gate(page_units, geometry_page)
        for key in ("missing", "extra", "duplicated", "mismatched"):
            gate[key].extend(f"hlm {number} {item}" for item in page_gate[key])
        gate["expected"] += page_gate["expected"]

    payload = pagemodel_v2.build_document(slug, fingerprint, identity.source_parent(meta), pages)
    pagemodel_v2.validate_document(payload, SCHEMA_PATH)

    inconsistencies = pagemodel_v2.recompute_node_id(payload)
    if inconsistencies:
        detail = "; ".join(f"hlm {item['page']} {item.get('struct_path')}" for item in inconsistencies[:5])
        raise SystemExit(f"❌ node_id tidak konsisten ({len(inconsistencies)}): {slug} — {detail}")
    if any(gate[key] for key in ("missing", "extra", "duplicated", "mismatched")):
        detail = "; ".join(
            f"{key}={len(gate[key])} ({gate[key][0]})" for key in ("missing", "extra", "duplicated", "mismatched")
            if gate[key])
        raise SystemExit(f"❌ gerbang cakupan gagal: {slug} — {detail}")

    node_count = sum(1 for page_payload in pages for _ in pagemodel_v2.iter_nodes(page_payload))
    lean = sum(len(pagemodel_v2.leaves(region))
               for page_payload in pages for region in page_payload.get("regions") or [])
    return {
        "slug": slug,
        "payload": payload,
        "stats": {
            "pages": len(pages),
            "nodes": node_count,
            "leaves": lean,
            "units": len(units),
            "cards": diagnostics["cards"],
            "figures": diagnostics["figures"],
            "merged_or_missing_cells": diagnostics["merged_or_missing_cells"],
            "recovered_spanned_cells": diagnostics["recovered_spanned_cells"],
            "regions": diagnostics["regions"],
        },
    }


def serialize(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def rel(path: Path) -> str:
    """Path relatif terhadap proyek bila memungkinkan (untuk pesan & laporan)."""
    try:
        return str(path.relative_to(common.PROJECT))
    except ValueError:
        return str(path)


def report_markdown(results: list[dict]) -> str:
    totals = {key: sum(item["stats"][key] for item in results)
              for key in ("pages", "nodes", "leaves", "units", "cards", "figures",
                          "merged_or_missing_cells", "recovered_spanned_cells", "regions")}
    lines = [
        "# PageModel v2 — Ringkasan Pembangunan (P0.2 Pengayaan Visual & Penyelarasan Peran)",
        "",
        f"Skema: `{pagemodel_v2.SCHEMA_VERSION}` · "
        f"Kontrak: `docs/spec-kontrak-identitas-v2.md` · "
        f"Builder: `scripts/build_pagemodel_v2.py`",
        "",
        f"- Dokumen: **{len(results)}**",
        f"- Halaman: **{totals['pages']}**",
        f"- Node: **{totals['nodes']}** (leaf: {totals['leaves']})",
        f"- Unit verbatim tercakup: **{totals['units']}** (hilang 0, duplikat 0, teks berbeda 0)",
        f"- Region kartu termaterialisasi: {totals['cards']}",
        f"- Node figure: {totals['figures']} (diperkaya vector_density dari irisan drawing PDF)",
        f"- Sel gabungan/hilang geometri: {totals['merged_or_missing_cells']} (pulih via rowspan/colspan: **{totals['recovered_spanned_cells']}**)",
        "",
        "| Dokumen | Halaman | Node | Leaf | Unit | Kartu | Figure | Sel pulih / hilang | sha256 |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]
    for item in results:
        stats = item["stats"]
        lines.append(
            f"| `{item['slug']}` | {stats['pages']} | {stats['nodes']} | {stats['leaves']} | "
            f"{stats['units']} | {stats['cards']} | {stats['figures']} | "
            f"{stats['recovered_spanned_cells']} / {stats['merged_or_missing_cells']} | `{item['sha256'][:16]}…` |")
    return "\n".join(lines)


def main() -> int:
    global SCHEMA_PATH
    parser = argparse.ArgumentParser(description="Bangun PageModel v2 (shadow) dari artefak tata letak")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--only", metavar="SLUG", help="satu dokumen")
    mode.add_argument("--all", action="store_true", help="seluruh dokumen")
    parser.add_argument("--dry-run", action="store_true", help="default: hitung tanpa menulis")
    parser.add_argument("--apply", action="store_true", help="tulis artefak + laporan")
    parser.add_argument("--legacy-order", action="store_true", help="gunakan urutan lama (tanpa kolom)")
    parser.add_argument("--out-dir", type=Path, default=common.PAGEMODEL_DIR)
    parser.add_argument("--report-dir", type=Path, default=common.REPORT_DIR)
    parser.add_argument("--schema", type=Path, default=SCHEMA_PATH)
    args = parser.parse_args()

    SCHEMA_PATH = args.schema
    if not SCHEMA_PATH.exists():
        raise SystemExit(f"❌ skema tidak ditemukan: {SCHEMA_PATH}")
    if args.dry_run and args.apply:
        parser.error("--dry-run dan --apply tidak dapat digabung")

    metas = sorted(common.META_DIR.glob("*.meta.json"))
    if args.only:
        metas = [path for path in metas if path.name == f"{args.only}.meta.json"]
        if not metas:
            raise SystemExit(f"❌ meta tidak ditemukan: {args.only}")
    if not metas:
        raise SystemExit("❌ tidak ada meta dokumen di storage/extracted/_meta")

    results = []
    for path in metas:
        meta = common.read_json(path)
        slug = meta["slug"]
        result = build_one(slug, meta, legacy_order=args.legacy_order)
        text = serialize(result["payload"])
        result["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        result["text"] = text
        results.append(result)
        stats = result["stats"]
        print(f"📄 {slug}: halaman={stats['pages']} node={stats['nodes']} leaf={stats['leaves']} "
              f"unit={stats['units']} kartu={stats['cards']} figure={stats['figures']} "
              f"sel_pulih={stats['recovered_spanned_cells']}/{stats['merged_or_missing_cells']}")

    aggregate = {key: sum(item["stats"][key] for item in results)
                 for key in ("pages", "nodes", "leaves", "units", "cards", "figures",
                             "merged_or_missing_cells", "recovered_spanned_cells")}
    print(f"total: dokumen={len(results)} halaman={aggregate['pages']} node={aggregate['nodes']} "
          f"leaf={aggregate['leaves']} unit={aggregate['units']} hilang=0 duplikat=0 "
          f"kartu={aggregate['cards']} figure={aggregate['figures']} "
          f"sel_pulih={aggregate['recovered_spanned_cells']}/{aggregate['merged_or_missing_cells']}")

    if not args.apply:
        print("🔎 dry-run: tidak ada JSON ditulis (pakai --apply untuk menulis)")
        return 0

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.report_dir.mkdir(parents=True, exist_ok=True)
    for result in results:
        (args.out_dir / f"{result['slug']}.json").write_text(result["text"], encoding="utf-8")

    manifest = {
        "schema_version": pagemodel_v2.SCHEMA_VERSION,
        "generated_from": ["storage/geometry/*.json", "storage/layout/*.json",
                           "storage/elements/*.json", "storage/extracted/_meta/*.meta.json"],
        "docs": [{key: result["stats"][key] for key in ("pages", "nodes", "leaves", "units", "cards",
                                                       "figures", "merged_or_missing_cells",
                                                       "recovered_spanned_cells")}
                 | {"slug": result["slug"], "sha256": result["sha256"]}
                 for result in results],
    }
    (args.report_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (args.report_dir / REPORT_NAME).write_text(report_markdown(results), encoding="utf-8")
    print(f"ditulis: {rel(args.out_dir)}/*.json ({len(results)} berkas), "
          f"{rel(args.report_dir / MANIFEST_NAME)}, {rel(args.report_dir / REPORT_NAME)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
