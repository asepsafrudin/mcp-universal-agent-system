#!/usr/bin/env python3
"""Level B1 — markdown terstruktur (derived) dari geometri + model layout.

Menyusun `storage/structured/<slug>.md` mengikuti bentuk halaman (tabel, kartu
relasi, sidebar, hierarki, alur, teks), tanpa mengubah `storage/extracted/`.

Gerbang per halaman:
- setiap unit teks/sel dari geometri muncul tepat satu kali,
- multiset token markdown == multiset token geometri,
- perbedaan urutan terhadap ekstraksi dicatat (bukan kegagalan).

Lampiran OCR/Vision disalin apa adanya dari hasil ekstraksi. Frontmatter asli
dipertahankan dan ditambah provenance hash serta varian.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections import Counter

import yaml

import common
import render_layout as render

STRUCTURED_DIR = common.PROJECT / "storage" / "structured"
BUILDER = {"name": "build_structured_md", "version": 1}
TOKEN_RE = re.compile(r"[0-9A-Za-z\u00c0-\u024f]+")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def tokenize(text: str) -> Counter:
    return Counter(token.lower() for token in TOKEN_RE.findall(COMMENT_RE.sub(" ", text or "")))


def md_cell(text: str) -> str:
    return " ".join((text or "").split()).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    columns = len(headers) or (len(rows[0]) if rows else 0)
    if columns == 0:
        return ""
    headers = list(headers) + [""] * (columns - len(headers))
    lines = [
        "| " + " | ".join(md_cell(header) for header in headers) + " |",
        "| " + " | ".join("---" for _ in range(columns)) + " |",
    ]
    for row in rows:
        cells = list(row) + [""] * (columns - len(row))
        lines.append("| " + " | ".join(md_cell(cell) for cell in cells) + " |")
    return "\n".join(lines)


class PageEmitter:
    def __init__(self) -> None:
        self.chunks: list[str] = []
        self.used: set[str] = set()
        self.order: list[str] = []

    def text(self, text: str) -> None:
        stripped = (text or "").strip()
        if stripped:
            self.chunks.append(stripped)

    def block(self, block: dict) -> None:
        if not block.get("text", "").strip():
            return
        self.text(block["text"])
        self.used.add(f"block:{block['id']}")
        self.order.append(f"block:{block['id']}")

    def list_item(self, block: dict, level: int = 0) -> None:
        if not block.get("text", "").strip():
            return
        self.chunks.append("  " * level + "* " + block["text"].strip())
        self.used.add(f"block:{block['id']}")
        self.order.append(f"block:{block['id']}")

    def table(self, markdown: str) -> None:
        if markdown:
            self.chunks.append(markdown)

    def markdown(self) -> str:
        return "\n\n".join(self.chunks)


def table_markdown(block: dict, emitter: PageEmitter) -> str:
    rows = int(block.get("rows") or 0)
    cols = int(block.get("cols") or 0)
    if rows == 0 or cols == 0:
        return ""
    grid = {(cell["row"], cell["col"]): cell for cell in block.get("cells") or []}
    for (row, col), cell in grid.items():
        if (cell.get("text") or "").strip():
            emitter.used.add(f"cell:{block['id']}:{row}:{col}")
    emitter.order.append(f"table:{block['id']}")
    header = [(grid.get((0, col)) or {}).get("text", "") for col in range(cols)]
    body = [[(grid.get((row, col)) or {}).get("text", "") for col in range(cols)]
            for row in range(1, rows)]
    return md_table(header, body)


def relation_table(headers: list[list[dict]], rows: list[list[list[dict]]],
                   emitter: PageEmitter) -> str:
    columns = len(headers) or (len(rows[0]) if rows else 0)
    if columns == 0:
        return ""
    header_texts = []
    for cell in headers:
        header_texts.append(" ".join(block["text"].strip() for block in cell))
        for block in cell:
            emitter.used.add(f"block:{block['id']}")
            emitter.order.append(f"block:{block['id']}")
    body = []
    for row in rows:
        row_texts = []
        for cell in row:
            row_texts.append(" ".join(block["text"].strip() for block in cell))
            for block in cell:
                emitter.used.add(f"block:{block['id']}")
                emitter.order.append(f"block:{block['id']}")
        body.append(row_texts)
    return md_table(header_texts, body)


def cards_table(cards: list[dict], columns: int, emitter: PageEmitter) -> str:
    if not cards:
        return ""
    columns = max(1, min(4, columns))
    rows: list[list[str]] = []
    row: list[str] = []
    for card in cards:
        row.append(" ".join(block["text"].strip() for block in card["blocks"]))
        for block in card["blocks"]:
            emitter.used.add(f"block:{block['id']}")
            emitter.order.append(f"block:{block['id']}")
        if len(row) == columns:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return md_table([""] * columns, rows)


def inversion_count(left: list[str], right: list[str]) -> int:
    rank = {key: index for index, key in enumerate(right)}
    inversions = 0
    for i in range(len(left)):
        for j in range(i + 1, len(left)):
            if rank.get(left[i], -1) > rank.get(left[j], -1):
                inversions += 1
    return inversions


def gate_report(markdown: str, geometry: dict, used: set[str]) -> dict:
    expected = render.expected_units(geometry)
    expected_tokens = tokenize(" ".join(unit["text"] for unit in expected.values()))
    actual_tokens = tokenize(COMMENT_RE.sub(" ", markdown))
    missing_units = sorted(set(expected) - used)
    extra_units = sorted(used - set(expected))
    missing_tokens = expected_tokens - actual_tokens
    extra_tokens = actual_tokens - expected_tokens
    return {
        "pass": not missing_units and not extra_units and actual_tokens == expected_tokens,
        "units_expected": len(expected),
        "units_used": len(used & set(expected)),
        "missing_units": missing_units[:10],
        "extra_units": extra_units[:10],
        "tokens_expected": sum(expected_tokens.values()),
        "tokens_actual": sum(actual_tokens.values()),
        "missing_tokens": missing_tokens.most_common(10),
        "extra_tokens": extra_tokens.most_common(10),
    }


def emit_linear_body(emitter: PageEmitter, blocks: list[dict], tables: list[dict]) -> None:
    """Emit blok dan tabel menurut posisi y sumber (tabel tidak selalu di akhir)."""
    items = []
    for block in blocks:
        items.append((block["bbox"][1], block["bbox"][0], 0, "block", block))
    for table in tables:
        items.append((table["bbox"][1], table["bbox"][0], 1, "table", table))
    items.sort(key=lambda item: (item[0], item[1], item[2]))
    for _y, _x, _order, kind, payload in items:
        if kind == "block":
            emitter.block(payload)
        else:
            emitter.table(table_markdown(payload, emitter))
def render_page(slug: str, page_number: int, layout: dict, geometry: dict,
                pagemodel_page: dict | None = None) -> tuple[str, dict]:
    table_blocks = [block for block in geometry.get("blocks") or [] if block["type"] == "table"]

    if pagemodel_page:
        text_bbox_map = {}
        for b in geometry.get("blocks", []):
            if b.get("type") == "text" and b.get("bbox"):
                text_bbox_map[tuple(round(v, 2) for v in b["bbox"])] = b

        table_bbox_map = {}
        for b in geometry.get("blocks", []):
            if b.get("type") == "table" and b.get("bbox"):
                table_bbox_map[tuple(round(v, 2) for v in b["bbox"])] = b

        emitter = PageEmitter()
        structure_parts = []
        for region in pagemodel_page.get("regions") or []:
            for child in region.get("children") or []:
                ntype = child.get("node_type")
                if ntype == "block":
                    b_bbox = tuple(round(v, 2) for v in child["bbox"])
                    g_block = text_bbox_map.get(b_bbox)
                    if not g_block:
                        continue
                    g_copy = dict(g_block)
                    g_copy["text"] = child.get("text", "")
                    lines = child.get("children") or []
                    is_list = any(l.get("node_type") == "list_item" for l in lines)
                    if is_list:
                        emitter.list_item(g_copy)
                    else:
                        emitter.block(g_copy)
                elif ntype == "region" and child.get("role") == "card":
                    card_children = child.get("children") or []
                    structure_parts.append(f"card[{len(card_children)}]")
                    for bchild in card_children:
                        if bchild.get("node_type") == "block":
                            b_bbox = tuple(round(v, 2) for v in bchild["bbox"])
                            g_block = text_bbox_map.get(b_bbox)
                            if not g_block:
                                continue
                            g_copy = dict(g_block)
                            g_copy["text"] = bchild.get("text", "")
                            lines = bchild.get("children") or []
                            is_list = any(l.get("node_type") == "list_item" for l in lines)
                            if is_list:
                                emitter.list_item(g_copy)
                            else:
                                emitter.block(g_copy)
                elif ntype == "table":
                    t_bbox = tuple(round(v, 2) for v in child["bbox"])
                    g_table = table_bbox_map.get(t_bbox)
                    if g_table:
                        emitter.table(table_markdown(g_table, emitter))
                        structure_parts.append("table")

        archetype = (layout.get("archetype") or "PAGEMODEL_V2")
        order_mode = "pagemodel-v2"
        structure = "; ".join(structure_parts) if structure_parts else "pagemodel-v2"
    else:
        context = render.build_context(slug, page_number, layout, geometry)
        archetype = context["archetype"]
        order_mode = context["order_mode"]
        emitter = PageEmitter()

        for block in context["title"]:
            emitter.block(block)

        structural_tables = True
        structure = ""
        if archetype == "RELATION_CARDS" and context["relation_rows"]:
            markdown = relation_table(context["relation_headers"], context["relation_rows"], emitter)
            emitter.table(markdown)
            for block in context["relation_leftover"]:
                emitter.block(block)
            structure = (f"relation_table {context['relation_cols']}x"
                         f"{len(context['relation_rows'])}")
        elif archetype in ("CARD_GRID", "MATRIX_2X2", "KPI_STAT") and context["cards"]:
            emitter.table(cards_table(context["cards"], context["card_cols"], emitter))
            for block in context["leftover"]:
                emitter.block(block)
            structure = f"cards {len(context['cards'])}"
        elif archetype == "SIDEBAR_LIST" and context["sidebar"]["left"]:
            for block in context["sidebar"]["left"]:
                emitter.block(block)
            for block in context["sidebar"]["right"]:
                emitter.list_item(block)
            structure = "sidebar"
        elif archetype == "HIERARCHY" and context["levels"]:
            for level_index, level in enumerate(context["levels"]):
                for block in level:
                    emitter.list_item(block, level_index)
            structure = f"hierarchy {len(context['levels'])} tingkat"
        elif archetype in ("PROCESS_FLOW", "CYCLE", "TIMELINE") and context["steps"]:
            for block in context["steps"]:
                emitter.list_item(block)
            structure = f"flow {len(context['steps'])} langkah"
        else:
            blocks = [block for band in context["levels"] for block in band]
            emit_linear_body(emitter, blocks, table_blocks)
            structural_tables = False
            structure = f"bands {len(context['levels'])}"

        if structural_tables:
            for table_block in table_blocks:
                emitter.table(table_markdown(table_block, emitter))
        if table_blocks:
            structure = f"{structure}; {len(table_blocks)} tabel" if structure else f"{len(table_blocks)} tabel"

        for block in context["footer"]:
            emitter.block(block)

    markdown = (
        f"<!-- halaman {page_number} -->\n"
        f"<!-- arketipe: {archetype}; urutan: {order_mode} -->\n\n"
        + emitter.markdown()
    )
    gate = gate_report(markdown, geometry, emitter.used)

    extraction_order = [f"block:{block['id']}" for block in sorted(
        (block for block in geometry.get("blocks") or [] if block["type"] == "text"),
        key=lambda block: block.get("order") or 0,
    )]
    structured_order = [key for key in emitter.order if key.startswith("block:")]
    order_changed = structured_order != extraction_order
    explicit_structure = (structure.startswith(("relation_table", "cards", "card"))
                          or "tabel" in structure or "table" in structure)
    conflict_before = bool((geometry.get("conflict") or {}).get("is_conflict"))
    report = {
        "slug": slug,
        "page": page_number,
        "archetype": archetype,
        "order_mode": order_mode,
        "structure": structure,
        "tables": len(table_blocks),
        "conflict_before": conflict_before,
        "order_changed": order_changed,
        "inversions": inversion_count(extraction_order, structured_order),
        "gate": gate,
        "status": "PASS" if gate["pass"] else "FAIL",
        "conflict_resolved": (conflict_before and gate["pass"]
                              and (order_changed or explicit_structure)),
    }
    return markdown, report


def compose_document(original_text: str, page_markdown: list[str], meta: dict) -> str:
    frontmatter, body = common.strip_frontmatter(original_text)
    _, ocr_part, vision_part = common.split_appendices(body)
    try:
        data = yaml.safe_load(frontmatter) or {}
    except yaml.YAMLError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.update(meta)
    prefix = f"---\n{yaml.dump(data, sort_keys=False, allow_unicode=True).strip()}\n---\n\n"
    parts = ["\n\n".join(page_markdown).strip()]
    if ocr_part.strip():
        parts.append(ocr_part.strip())
    if vision_part.strip():
        parts.append(vision_part.strip())
    return prefix + "\n\n".join(parts) + "\n"


def build_document(meta: dict) -> dict | None:
    slug = meta["slug"]
    geometry_path = common.GEOMETRY_DIR / f"{slug}.json"
    layout_path = common.PROJECT / "storage" / "layout" / f"{slug}.json"
    pagemodel_path = common.PAGEMODEL_DIR / f"{slug}.json"
    extracted_path = common.EXTRACT_DIR / f"{slug}.md"
    if not (geometry_path.exists() and layout_path.exists() and extracted_path.exists()):
        return None
    geometry = common.read_json(geometry_path)
    layout = common.read_json(layout_path)
    pagemodel = common.read_json(pagemodel_path) if pagemodel_path.exists() else None
    geometry_pages = {page["page"]: page for page in geometry.get("pages") or []}
    pagemodel_pages = {page["page"]: page for page in pagemodel.get("pages") or []} if pagemodel else {}

    page_markdown: list[str] = []
    reports: list[dict] = []
    for page in layout.get("pages") or []:
        page_geometry = geometry_pages.get(page["page"])
        if page_geometry is None:
            continue
        pagemodel_page = pagemodel_pages.get(page["page"])
        markdown, report = render_page(slug, page["page"], page, page_geometry, pagemodel_page=pagemodel_page)
        page_markdown.append(markdown)
        reports.append(report)

    original_text = extracted_path.read_text(encoding="utf-8")
    frontmatter_meta = {
        "varian": "terstruktur-b1",
        "urutan_baca": "pagemodel-v2" if pagemodel_pages else "layout-v1",
        "sumber_ekstraksi": str(extracted_path.relative_to(common.PROJECT)),
        "sumber_ekstraksi_sha256": common.sha256_file(extracted_path),
        "geometri_sha256": common.sha256_file(geometry_path),
        "layout_sha256": common.sha256_file(layout_path),
        "pagemodel_v2_sha256": common.sha256_file(pagemodel_path) if pagemodel_path.exists() else None,
        "jumlah_halaman": len(reports),
    }
    structured = compose_document(original_text, page_markdown, frontmatter_meta)
    STRUCTURED_DIR.mkdir(parents=True, exist_ok=True)
    target = STRUCTURED_DIR / f"{slug}.md"
    target.write_text(structured, encoding="utf-8")

    return {
        "slug": slug,
        "file": meta["file"],
        "path": str(target.relative_to(common.PROJECT)),
        "sha256": common.sha256_file(target),
        "bytes": target.stat().st_size,
        "pages": reports,
        "totals": {
            "pages": len(reports),
            "gate_fail": sum(1 for report in reports if not report["gate"]["pass"]),
            "order_changed": sum(1 for report in reports if report["order_changed"]),
            "conflict_before": sum(1 for report in reports if report["conflict_before"]),
            "conflict_resolved": sum(1 for report in reports if report["conflict_resolved"]),
            "tables": sum(report["tables"] for report in reports),
        },
    }


def write_report(documents: list[dict]) -> dict:
    totals = Counter()
    archetypes: Counter = Counter()
    for document in documents:
        for key, value in document["totals"].items():
            totals[key] += value
        for page in document["pages"]:
            archetypes[page["archetype"]] += 1
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "documents": documents,
        "totals": dict(totals),
        "archetypes": dict(sorted(archetypes.items())),
    }
    common.write_json(common.REPORT_DIR / "structured.json", payload)

    lines = [
        "# B1 — Markdown Terstruktur (Derived)",
        "",
        f"Dibuat: {payload['generated_at']}",
        "",
        "Gerbang: unit teks/sel tepat satu kali + multiset token markdown == geometri. "
        "Perbedaan urutan dilaporkan, bukan dianggap kegagalan. Konflik dianggap "
        "**tertangani** bila gate lulus dan (urutan berubah atau strukturnya eksplisit: "
        "tabel/kartu).",
        "",
        "| Arketipe | Halaman |",
        "| :--- | ---: |",
    ]
    for name, count in sorted(archetypes.items(), key=lambda item: -item[1]):
        lines.append(f"| {name} | {count} |")
    lines.extend([
        "",
        f"Total {totals['pages']} halaman · {totals['gate_fail']} gagal gerbang · "
        f"{totals['order_changed']} halaman berubah urutan · "
        f"{totals['conflict_resolved']}/{totals['conflict_before']} konflik urutan tertangani.",
        "",
        "## Per dokumen",
        "",
        "| Dokumen | Halaman | Gate gagal | Urutan berubah | Konflik tertangani |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ])
    for document in documents:
        stats = document["totals"]
        lines.append(
            f"| {document['slug']} | {stats['pages']} | {stats['gate_fail']} "
            f"| {stats['order_changed']} | {stats['conflict_resolved']}/{stats['conflict_before']} |"
        )
    unresolved = [page for document in documents for page in document["pages"]
                  if page["conflict_before"] and not page["conflict_resolved"]]
    if unresolved:
        lines.extend([
            "",
            "## Konflik belum tertangani",
            "",
            "| Dokumen | Hlm | Arketipe | Struktur |",
            "| :--- | ---: | :--- | :--- |",
        ])
        for page in unresolved[:40]:
            lines.append(
                f"| {page['slug'][:36]} | {page['page']} | {page['archetype']} "
                f"| {page['structure']} |"
            )
    failures = [page for document in documents for page in document["pages"]
                if not page["gate"]["pass"]]
    if failures:
        lines.extend([
            "",
            "## Gerbang gagal",
            "",
            "| Dokumen | Hlm | Hilang (unit) | Token hilang | Token tambahan |",
            "| :--- | ---: | ---: | :--- | :--- |",
        ])
        for page in failures[:40]:
            gate = page["gate"]
            lines.append(
                f"| {page['slug'][:36]} | {page['page']} | {len(gate['missing_units'])} "
                f"| {gate['missing_tokens'][:3]} | {gate['extra_tokens'][:3]} |"
            )
    (common.REPORT_DIR / "structured.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Susun markdown terstruktur (derived)")
    parser.add_argument("--only", default=None, help="Substring slug yang diproses")
    args = parser.parse_args()

    documents = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"].lower():
            continue
        document = build_document(meta)
        if document is None:
            print(f"⚠️  {meta['slug']}: geometri/layout/ekstraksi belum siap, dilewati")
            continue
        documents.append(document)
        stats = document["totals"]
        print(f"{meta['slug'][:48]:48s} hlm={stats['pages']:3d} "
              f"gate_gagal={stats['gate_fail']:2d} urutan_berubah={stats['order_changed']:3d} "
              f"konflik_tertangani={stats['conflict_resolved']}/{stats['conflict_before']}")

    if not documents:
        print("⚠️  tidak ada dokumen yang diproses")
        return 1

    payload = write_report(documents)
    totals = payload["totals"]
    print(f"\n✅ {len(documents)} dokumen -> {STRUCTURED_DIR}")
    print(f"   {totals['pages']} halaman · gate gagal {totals['gate_fail']} · "
          f"urutan berubah {totals['order_changed']} · "
          f"konflik selesai {totals['conflict_resolved']}/{totals['conflict_before']}")
    print(f"   laporan: {common.REPORT_DIR / 'structured.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
