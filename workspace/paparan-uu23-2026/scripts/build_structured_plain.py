#!/usr/bin/env python3
"""Tampilan teks polos `structured` untuk L3 (tanpa pipa tabel/markdown).

`storage/structured/` tetap sumber kanonik; berkas hasil di
`storage/structured-plain/` hanya view untuk prompt L3, dengan penanda halaman
yang sama agar `page_segments` tetap bekerja.

Aturan transformasi per baris:
- baris tabel `| a | b |` → setiap sel menjadi baris teks sendiri,
- baris pemisah tabel dibuang,
- penanda heading/list (`#`, `*`, `1.`) dibuang,
- komentar HTML dan lampiran OCR/Vision tidak ikut (lampiran disalin apa adanya
  di akhir dokumen).
"""

from __future__ import annotations

import argparse
import re
import sys
import time

import yaml

import common

BUILDER = {"name": "build_structured_plain", "version": 1}
SEPARATOR_RE = re.compile(r"^\|[\s:|-]+\|$")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def split_cells(row: str) -> list[str]:
    cells, current, escaped = [], [], False
    for char in row.strip().strip("|"):
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            cells.append("".join(current))
            current = []
        else:
            current.append(char)
    cells.append("".join(current))
    return [cell.strip() for cell in cells if cell.strip()]


def plain_line(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    if stripped.startswith("|"):
        if SEPARATOR_RE.match(stripped):
            return ""
        return "\n".join(split_cells(stripped))
    stripped = re.sub(r"^#{1,6}\s+", "", stripped)
    stripped = re.sub(r"^\*\s+", "", stripped)
    stripped = re.sub(r"^\d+\.\s+", "", stripped)
    return stripped


def plain_text(text: str) -> str:
    lines = [plain_line(line) for line in text.splitlines()]
    cleaned = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def build_document(slug: str) -> tuple[str, int] | None:
    path = common.STRUCTURED_DIR / f"{slug}.md"
    if not path.exists():
        return None
    markdown = path.read_text(encoding="utf-8")
    frontmatter, body = common.strip_frontmatter(markdown)
    main, ocr_part, vision_part = common.split_appendices(body)
    try:
        data = yaml.safe_load(frontmatter) or {}
    except yaml.YAMLError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    pages = common.page_segments(main)
    parts = []
    for page, text in sorted(pages.items()):
        cleaned = plain_text(COMMENT_RE.sub(" ", text))
        if not cleaned:
            continue
        parts.append(f"<!-- halaman {page} -->\n\n{cleaned}")
    data.update({
        "varian": "terstruktur-plain-l3",
        "sumber_terstruktur_sha256": common.sha256_file(path),
    })
    prefix = f"---\n{yaml.dump(data, sort_keys=False, allow_unicode=True).strip()}\n---\n\n"
    document = [prefix + "\n\n".join(parts).strip()]
    if ocr_part.strip():
        document.append(ocr_part.strip())
    if vision_part.strip():
        document.append(vision_part.strip())
    target = common.STRUCTURED_PLAIN_DIR / f"{slug}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n\n".join(document) + "\n", encoding="utf-8")
    try:
        display_path = str(target.relative_to(common.PROJECT))
    except ValueError:
        display_path = str(target)
    return display_path, len(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="Buat view teks polos structured untuk L3")
    parser.add_argument("--only", default=None)
    args = parser.parse_args()

    entries = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"].lower():
            continue
        result = build_document(meta["slug"])
        if result is None:
            continue
        path, pages = result
        entries.append({"slug": meta["slug"], "path": path, "pages": pages})
        print(f"{meta['slug'][:52]:52s} halaman={pages}")

    if not entries:
        print("⚠️  tidak ada dokumen structured yang diproses")
        return 1

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "documents": entries,
        "totals": {"documents": len(entries), "pages": sum(e["pages"] for e in entries)},
    }
    common.write_json(common.REPORT_DIR / "structured-plain.json", payload)
    lines = [
        "# View Teks Polos Structured untuk L3",
        "",
        f"Dibuat: {payload['generated_at']}",
        "",
        f"Total {payload['totals']['documents']} dokumen · "
        f"{payload['totals']['pages']} halaman berteks.",
        "",
        "| Dokumen | Halaman | Berkas |",
        "| :--- | ---: | :--- |",
    ]
    for entry in entries:
        lines.append(f"| {entry['slug']} | {entry['pages']} | `{entry['path']}` |")
    (common.REPORT_DIR / "structured-plain.md").write_text("\n".join(lines) + "\n",
                                                           encoding="utf-8")
    print(f"\n✅ {len(entries)} dokumen -> {common.STRUCTURED_PLAIN_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
