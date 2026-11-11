#!/usr/bin/env python3
"""Ekspor konteks RAG dari `storage/structured/` (read-only).

Keluaran:
- `storage/context/manifest.json` — provenance per dokumen + hash sumber,
- `storage/context/pages.jsonl` — satu baris per halaman (slug, page, arketipe, teks),
- `storage/reports/context-export.md` — ringkasan ekspor.

Tidak menyalin/mengubah `storage/extracted/`, `storage/structured/`, atau engine.
Halaman lampiran OCR/Vision tidak diekspor agar tidak menduplikasi konteks halaman.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter

import yaml

import common

BUILDER = {"name": "build_context_export", "version": 1}
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def page_records(slug: str, markdown: str, archetypes: dict[int, str]) -> list[dict]:
    _, body = common.strip_frontmatter(markdown)
    main, _, _ = common.split_appendices(body)
    records = []
    for page, text in sorted(common.page_segments(main).items()):
        cleaned = COMMENT_RE.sub(" ", text)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        if not cleaned:
            continue
        records.append({
            "slug": slug,
            "page": page,
            "archetype": archetypes.get(page, ""),
            "chars": len(cleaned),
            "sha256": hashlib.sha256(cleaned.encode("utf-8")).hexdigest(),
            "text": cleaned,
        })
    return records


def page_count(markdown: str) -> int:
    _, body = common.strip_frontmatter(markdown)
    main, _, _ = common.split_appendices(body)
    return len(common.page_segments(main))


def frontmatter_data(markdown: str) -> dict:
    frontmatter, _ = common.strip_frontmatter(markdown)
    try:
        data = yaml.safe_load(frontmatter) or {}
    except yaml.YAMLError:
        data = {}
    return data if isinstance(data, dict) else {}


def build(only: str | None = None) -> dict:
    entries = []
    records: list[dict] = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        if only and only.lower() not in slug.lower():
            continue
        structured_path = common.STRUCTURED_DIR / f"{slug}.md"
        if not structured_path.exists():
            print(f"⚠️  {slug}: structured belum ada, dilewati")
            continue
        markdown = structured_path.read_text(encoding="utf-8")
        frontmatter = frontmatter_data(markdown)
        layout_path = common.PROJECT / "storage" / "layout" / f"{slug}.json"
        archetypes: dict[int, str] = {}
        if layout_path.exists():
            layout = common.read_json(layout_path)
            archetypes = {page["page"]: page.get("archetype") or ""
                          for page in layout.get("pages") or []}
        document_records = page_records(slug, markdown, archetypes)
        records.extend(document_records)
        counts = Counter(record["archetype"] for record in document_records)
        total_pages = page_count(markdown)
        entries.append({
            "slug": slug,
            "file": meta["file"],
            "structured": str(structured_path.relative_to(common.PROJECT)),
            "sha256": common.sha256_file(structured_path),
            "provenance_extracted_sha256": frontmatter.get("sumber_ekstraksi_sha256"),
            "extracted_sha256": common.sha256_file(
                common.EXTRACT_DIR / f"{slug}.md"),
            "geometri_sha256": frontmatter.get("geometri_sha256"),
            "layout_sha256": frontmatter.get("layout_sha256"),
            "variant": frontmatter.get("varian"),
            "pages_total": total_pages,
            "pages": len(document_records),
            "pages_empty": total_pages - len(document_records),
            "chars": sum(record["chars"] for record in document_records),
            "archetypes": dict(sorted(counts.items())),
        })

    if not entries:
        return {"entries": [], "records": []}

    common.CONTEXT_DIR.mkdir(parents=True, exist_ok=True)
    with (common.CONTEXT_DIR / "pages.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "source": "storage/structured/*.md",
        "documents": entries,
        "totals": {
            "documents": len(entries),
            "pages_total": sum(entry["pages_total"] for entry in entries),
            "pages": sum(entry["pages"] for entry in entries),
            "pages_empty": sum(entry["pages_empty"] for entry in entries),
            "chars": sum(entry["chars"] for entry in entries),
        },
    }
    common.write_json(common.CONTEXT_DIR / "manifest.json", manifest)
    write_report(manifest)
    return {"entries": entries, "records": records, "manifest": manifest}


def write_report(manifest: dict) -> None:
    totals = manifest["totals"]
    lines = [
        "# Ekspor Konteks RAG (structured)",
        "",
        f"Dibuat: {manifest['generated_at']}",
        "",
        f"Total {totals['documents']} dokumen · {totals['pages']} halaman diekspor · "
        f"{totals['chars']:,} karakter · {totals['pages_empty']} halaman tanpa teks "
        "(hanya citra) tidak diekspor.",
        "",
        "| Dokumen | Halaman | Karakter | SHA256 |",
        "| :--- | ---: | ---: | :--- |",
    ]
    for entry in manifest["documents"]:
        lines.append(
            f"| {entry['slug']} | {entry['pages']} | {entry['chars']:,} "
            f"| `{entry['sha256'][:16]}` |"
        )
    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (common.REPORT_DIR / "context-export.md").write_text("\n".join(lines) + "\n",
                                                         encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ekspor konteks RAG dari structured")
    parser.add_argument("--only", default=None, help="Substring slug yang diproses")
    args = parser.parse_args()
    result = build(args.only)
    if not result["entries"]:
        print("⚠️  tidak ada dokumen structured yang diekspor")
        return 1
    totals = result["manifest"]["totals"]
    print(f"✅ {totals['documents']} dokumen · {totals['pages']} halaman -> {common.CONTEXT_DIR}")
    print("   pages.jsonl + manifest.json")
    print(f"   laporan: {common.REPORT_DIR / 'context-export.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
