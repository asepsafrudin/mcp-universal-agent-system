#!/usr/bin/env python3
"""Level A+ — model tampilan per halaman paparan (report-only).

Menulis `storage/layout/<slug>.json`: region judul/badan/kaki, arketipe tampilan,
mode urutan baca, band baris, edge konektor, tingkat keyakinan, dan alternatif.
Sumber koordinat tetap `common.spatial_source(meta)` (sha256 dicatat).

Tidak mengubah markdown, kartu L3, maupun indeks. Tujuannya menilai bentuk
tampilan (tabel, kartu relasi, hierarki, alur) sebelum penyusunan ulang teks.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter

import common
import layout_model
import spatial

BUILDER = {"name": "build_layout", "version": 1}
LAYOUT_DIR = common.PROJECT / "storage" / "layout"


def elements_archetypes(slug: str) -> dict[int, str]:
    path = common.PROJECT / "storage" / "elements" / f"{slug}.json"
    if not path.exists():
        return {}
    payload = common.read_json(path)
    return {
        page["page"]: page.get("archetype") or ""
        for page in payload.get("pages") or []
        if isinstance(page, dict) and isinstance(page.get("page"), int)
    }


def geometry_pages(slug: str) -> dict[int, dict]:
    path = common.GEOMETRY_DIR / f"{slug}.json"
    if not path.exists():
        return {}
    payload = common.read_json(path)
    return {
        page["page"]: page
        for page in payload.get("pages") or []
        if isinstance(page, dict) and isinstance(page.get("page"), int)
    }


def build_document(meta: dict) -> dict | None:
    source = common.spatial_source(meta)
    if source.suffix.lower() != ".pdf" or not source.exists():
        return None
    geometry = geometry_pages(meta["slug"])
    if not geometry:
        return None
    archetypes = elements_archetypes(meta["slug"])

    import fitz

    pages = []
    fitz.TOOLS.mupdf_display_errors(False)
    try:
        with fitz.open(str(source)) as doc:
            for index, page in enumerate(doc, start=1):
                page_geometry = geometry.get(index)
                if page_geometry is None:
                    continue
                table_bboxes = [tuple(block["bbox"]) for block in page_geometry.get("blocks") or []
                                if block["type"] == "table"]
                drawings = spatial.drawings_features(page, table_bboxes)
                text_blocks = [block for block in page_geometry.get("blocks") or []
                               if block["type"] == "text"]
                drawings["edges"] = spatial.attach_edges(drawings["segments"], text_blocks)
                result = layout_model.page_layout(
                    page_geometry, drawings, archetypes.get(index, ""))
                result["features"]["segments"] = drawings["segment_count"]
                result["features"]["rects"] = drawings["rect_count"]
                result["drawings"] = {
                    "segment_count": drawings["segment_count"],
                    "rect_count": drawings["rect_count"],
                    "card_groups": drawings["card_groups"],
                }
                pages.append(result)
    finally:
        fitz.TOOLS.mupdf_display_errors(True)

    payload = {
        "slug": meta["slug"],
        "file": meta["file"],
        "ext": meta["ext"],
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "source": {
            "path": str(source.relative_to(common.PROJECT))
            if source.is_relative_to(common.PROJECT) else str(source),
            "sha256": common.sha256_file(source),
            "pages": len(pages),
        },
        "pages": pages,
    }
    common.write_json(LAYOUT_DIR / f"{meta['slug']}.json", payload)
    return payload


def summarize(payload: dict) -> dict:
    pages = payload["pages"]
    archetypes = Counter(page["archetype"] for page in pages)
    low = [page["page"] for page in pages if page["confidence"] < 0.5]
    return {
        "slug": payload["slug"],
        "file": payload["file"],
        "pages": len(pages),
        "archetypes": dict(sorted(archetypes.items())),
        "order_modes": dict(sorted(Counter(page["order_mode"] for page in pages).items())),
        "edges": sum(page["features"]["edges"] for page in pages),
        "pages_with_edges": sum(1 for page in pages if page["features"]["edges"]),
        "cards": sum(1 for page in pages if page["features"]["cards"]),
        "tables": sum(page["features"]["tables"] for page in pages),
        "mean_confidence": round(
            sum(page["confidence"] for page in pages) / len(pages), 3) if pages else 0.0,
        "low_confidence_pages": low,
    }


def write_report(entries: list[dict]) -> dict:
    totals = Counter()
    for entry in entries:
        totals["pages"] += entry["pages"]
        totals["edges"] += entry["edges"]
        totals["pages_with_edges"] += entry["pages_with_edges"]
        totals["cards"] += entry["cards"]
        totals["tables"] += entry["tables"]
        totals["low_confidence"] += len(entry["low_confidence_pages"])
        for name, count in entry["archetypes"].items():
            totals[f"archetype:{name}"] += count
        for name, count in entry["order_modes"].items():
            totals[f"order:{name}"] += count
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "documents": entries,
        "totals": dict(totals),
    }
    common.write_json(common.REPORT_DIR / "layout.json", payload)

    archetype_rows = sorted(
        ((key.split(":", 1)[1], value) for key, value in totals.items()
         if key.startswith("archetype:")),
        key=lambda item: -item[1],
    )
    lines = [
        "# L1+ — Model Tampilan Halaman",
        "",
        f"Dibuat: {payload['generated_at']}",
        "",
        "Arketipe dan mode urutan adalah **laporan**. Teks tidak diubah oleh artefak ini.",
        "",
        "## Sebaran arketipe",
        "",
        "| Arketipe | Halaman |",
        "| :--- | ---: |",
    ]
    for name, count in archetype_rows:
        lines.append(f"| {name} | {count} |")
    lines.extend([
        "",
        f"Total {totals['pages']} halaman · {totals['pages_with_edges']} halaman ber-edge konektor "
        f"({totals['edges']} edge) · {totals['cards']} halaman ber-kartu · "
        f"{totals['tables']} blok tabel · {totals['low_confidence']} halaman confidence < 0,5.",
        "",
        "## Mode urutan",
        "",
        "| Mode | Halaman |",
        "| :--- | ---: |",
    ])
    for key, value in sorted(
            ((key.split(":", 1)[1], value) for key, value in totals.items()
             if key.startswith("order:")), key=lambda item: -item[1]):
        lines.append(f"| {key} | {value} |")
    lines.extend([
        "",
        "Keterbatasan v1: konektor hanya dibaca dari segmen garis. Panah/chevron berbentuk "
        "poligon belum dibaca arahnya, sehingga HIERARCHY, PROCESS_FLOW, dan CYCLE masih "
        "kurang terdeteksi. Halaman `MIXED`, `graph`, dan `ambiguous` menandai bentuk yang "
        "belum punya urutan tunggal dan perlu aturan tambahan.",
        "",
        "## Per dokumen",
        "",
        "| Dokumen | Halaman | Arketipe utama | Edge | Tabel | Keyakinan | Rendah |",
        "| :--- | ---: | :--- | ---: | ---: | ---: | ---: |",
    ])
    for entry in entries:
        top = ", ".join(f"{name} {count}" for name, count in
                        sorted(entry["archetypes"].items(), key=lambda item: -item[1])[:4])
        low = ", ".join(str(page) for page in entry["low_confidence_pages"][:12]) or "—"
        lines.append(
            f"| {entry['slug']} | {entry['pages']} | {top} | {entry['edges']} "
            f"| {entry['tables']} | {entry['mean_confidence']} | {low} |"
        )
    (common.REPORT_DIR / "layout.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Model tampilan per halaman paparan")
    parser.add_argument("--only", default=None, help="Substring slug yang diproses")
    args = parser.parse_args()

    entries: list[dict] = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"].lower():
            continue
        payload = build_document(meta)
        if payload is None:
            print(f"⚠️  {meta['slug']}: geometri/sumber belum siap, dilewati")
            continue
        entry = summarize(payload)
        entries.append(entry)
        top = ", ".join(f"{name}={count}" for name, count in
                        sorted(entry["archetypes"].items(), key=lambda item: -item[1])[:3])
        print(f"{entry['slug'][:46]:46s} hlm={entry['pages']:3d} "
              f"edge={entry['edges']:4d} keyakinan={entry['mean_confidence']:.2f} | {top}")

    if not entries:
        print("⚠️  tidak ada dokumen yang diproses")
        return 1

    payload = write_report(entries)
    totals = payload["totals"]
    print(f"\n✅ {len(entries)} dokumen -> {LAYOUT_DIR}")
    print(f"   {totals['pages']} halaman · {totals['edges']} edge konektor · "
          f"{totals['low_confidence']} halaman confidence < 0,5")
    print(f"   laporan: {common.REPORT_DIR / 'layout.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
