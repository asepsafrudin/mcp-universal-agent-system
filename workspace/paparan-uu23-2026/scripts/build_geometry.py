#!/usr/bin/env python3
"""Level A — artefak spasial kanonik per dokumen.

Menulis `storage/geometry/<slug>.json`: ukuran halaman, bbox blok dan baris,
kolom, urutan ekstraksi, usulan urutan spasial, serta flag `conflict` bila
urutan linear berselang-seling antar kolom. Artefak ini hanya bukti untuk
dibaca; tidak mengubah markdown maupun kartu L3.

Sumber koordinat = `common.spatial_source(meta)`, yaitu berkas yang sama dengan
sumber ekstraksi (sha256 dicatat di artefak).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import common
import spatial

BUILDER = {"name": "build_geometry", "version": 2}


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(common.PROJECT))
    except ValueError:
        return str(path)


def elements_pages(slug: str) -> dict[int, dict]:
    path = common.PROJECT / "storage" / "elements" / f"{slug}.json"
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

    import fitz

    elements = elements_pages(meta["slug"])
    pages: list[dict] = []
    fitz.TOOLS.mupdf_display_errors(False)
    try:
        with fitz.open(str(source)) as doc:
            for index, page in enumerate(doc, start=1):
                geometry = spatial.page_geometry(page, elements.get(index))
                geometry["page"] = index
                pages.append(geometry)
    finally:
        fitz.TOOLS.mupdf_display_errors(True)

    payload = {
        "slug": meta["slug"],
        "file": meta["file"],
        "ext": meta["ext"],
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "source": {
            "path": display_path(source),
            "sha256": common.sha256_file(source),
            "bytes": source.stat().st_size,
            "pages": len(pages),
            "role": "konversi-pptx" if (meta.get("converted") or {}).get("pdf") else "sumber-pdf",
        },
        "pages": pages,
    }
    common.write_json(common.GEOMETRY_DIR / f"{meta['slug']}.json", payload)
    return payload


def summary_entry(payload: dict) -> dict:
    pages = payload["pages"]
    with_columns = [page for page in pages if page["columns"]]
    conflicts = [page for page in pages if (page["conflict"] or {}).get("is_conflict")]
    tables = [block for page in pages for block in page["blocks"] if block["type"] == "table"]
    lines = [line for page in pages for block in page["blocks"] if block["type"] == "text"
             for line in block.get("lines") or []]
    sizes = sorted({line.get("size") for line in lines if line.get("size")})
    return {
        "slug": payload["slug"],
        "file": payload["file"],
        "source": payload["source"]["path"],
        "sha256": payload["source"]["sha256"],
        "pages": len(pages),
        "pages_with_columns": len(with_columns),
        "conflict_pages": [page["page"] for page in conflicts],
        "conflict_count": len(conflicts),
        "table_blocks": len(tables),
        "table_cells": sum(len(table.get("cells") or []) for table in tables),
        "bold_lines": sum(1 for line in lines if line.get("bold")),
        "red_lines": sum(1 for line in lines if line.get("red")),
        "size_min": sizes[0] if sizes else None,
        "size_max": sizes[-1] if sizes else None,
        "size_count": len(sizes),
    }


def write_report(entries: list[dict]) -> dict:
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "documents": entries,
        "totals": {
            "documents": len(entries),
            "pages": sum(entry["pages"] for entry in entries),
            "pages_with_columns": sum(entry["pages_with_columns"] for entry in entries),
            "conflict_pages": sum(entry["conflict_count"] for entry in entries),
            "table_blocks": sum(entry["table_blocks"] for entry in entries),
            "table_cells": sum(entry["table_cells"] for entry in entries),
            "bold_lines": sum(entry["bold_lines"] for entry in entries),
            "red_lines": sum(entry["red_lines"] for entry in entries),
        },
    }
    common.write_json(common.REPORT_DIR / "geometry.json", payload)

    lines = [
        "# L1 — Geometri Halaman, Tipografi & Urutan Baca",
        "",
        f"Dibuat: {payload['generated_at']}",
        "",
        "`conflict` berarti urutan blok pada markdown (urut `y0`) berselang-seling antar kolom. "
        "Tipografi dan bbox sel hanya bukti; markdown tidak diubah oleh artefak ini.",
        "",
        "| Dokumen | Halaman | Multi-kolom | Konflik urutan | Tabel (blok/sel) | Bold / merah | Ukuran (pt) | Sumber |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | :--- | :--- |",
    ]
    for entry in entries:
        pages = ", ".join(str(page) for page in entry["conflict_pages"]) or "—"
        sizes = ("—" if entry["size_min"] is None
                 else f"{entry['size_min']}–{entry['size_max']} ({entry['size_count']})")
        source = Path(entry["source"]).name
        lines.append(
            f"| {entry['slug']} | {entry['pages']} | {entry['pages_with_columns']} "
            f"| {entry['conflict_count']} ({pages}) "
            f"| {entry['table_blocks']} / {entry['table_cells']} "
            f"| {entry['bold_lines']} / {entry['red_lines']} | {sizes} | `{source}` |"
        )
    totals = payload["totals"]
    lines.extend([
        "",
        f"Total {totals['documents']} dokumen · {totals['pages']} halaman · "
        f"{totals['pages_with_columns']} halaman multi-kolom · "
        f"{totals['conflict_pages']} halaman berkonflik urutan · "
        f"{totals['table_blocks']} tabel ({totals['table_cells']} sel) · "
        f"{totals['bold_lines']} baris tebal · {totals['red_lines']} baris merah.",
    ])
    (common.REPORT_DIR / "geometry.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun artefak geometri spasial per halaman")
    parser.add_argument("--only", default=None, help="Substring slug yang diproses")
    args = parser.parse_args()

    entries: list[dict] = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"].lower():
            continue
        payload = build_document(meta)
        if payload is None:
            print(f"⚠️  {meta['slug']}: sumber bukan PDF, geometri dilewati")
            continue
        entry = summary_entry(payload)
        entries.append(entry)
        print(f"{entry['slug'][:50]:50s} hlm={entry['pages']:3d} "
              f"kolom={entry['pages_with_columns']:3d} konflik={entry['conflict_count']:3d} "
              f"tabel={entry['table_blocks']:3d}/{entry['table_cells']:4d}sel "
              f"tebal={entry['bold_lines']:3d} merah={entry['red_lines']:3d}")

    if not entries:
        print("⚠️  tidak ada dokumen yang diproses")
        return 1

    payload = write_report(entries)
    totals = payload["totals"]
    print(f"\n✅ {totals['documents']} dokumen -> {common.GEOMETRY_DIR}")
    print(f"   {totals['conflict_pages']} halaman berkonflik urutan dari "
          f"{totals['pages_with_columns']} halaman multi-kolom")
    print(f"   laporan: {common.REPORT_DIR / 'geometry.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
