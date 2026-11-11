#!/usr/bin/env python3
"""PageModel v2 — pustaka murni pembentuk pohon tata letak (TASK-283 / P0.1).

Input  : potongan artefak `storage/geometry`, `storage/layout`, `storage/elements`
         + sidik jari dokumen dari `identity.source_fingerprint()`.
Output : dokumen PageModel v2 sesuai `storage/pagemodel-v2/schema.json`.
Kontrak: `docs/spec-kontrak-identitas-v2.md`; identitas dari `scripts/identity.py`.

Tanpa I/O dan tanpa waktu/acak: urutan saudara selalu
`(band_index, y0, x0, rank_tipe, id)` sehingga keluaran deterministik.

Keputusan desain (ADR-1..ADR-9) tercatat di
`tasks/02_completed/TASK-283-pagemodel-v2-shadow.md`.
"""

from __future__ import annotations

import re

import identity
import layout_model

SCHEMA_VERSION = "2.1.0"
REGION_ORDER = ("title", "body", "footer")
FIGURE_KINDS = frozenset({"figure", "figure_kecil", "embedded_scan"})
CAPTION_TOLERANCE = 1.0
KIND_RANK = {"card": 0, "block": 1, "table": 2, "figure": 3}
BULLET_RE = layout_model.BULLET_RE


# --------------------------------------------------------------- utilitas

def normalize_text(text: str) -> str:
    """Sama seperti `render_layout.normalize_text` (paritas diuji di unit test)."""
    return re.sub(r"\s+", " ", text or "").strip()


def block_text(block: dict) -> str:
    """Sama seperti `render_layout.block_text`."""
    return normalize_text(" ".join(line.get("text", "") for line in block.get("lines") or []))


def expected_units(geometry_page: dict) -> dict[str, dict]:
    """Unit verbatim halaman — cermin `render_layout.expected_units` (paritas diuji)."""
    units: dict[str, dict] = {}
    for block in geometry_page.get("blocks") or []:
        if block.get("type") == "text":
            text = block_text(block)
            if text:
                units[f"block:{block['id']}"] = {"text": text}
        elif block.get("type") == "table":
            for cell in block.get("cells") or []:
                text = normalize_text(cell.get("text", ""))
                if text:
                    units[f"cell:{block['id']}:{cell['row']}:{cell['col']}"] = {"text": text}
    return units


def _y0(bbox: list[float]) -> float:
    return float(bbox[1])


def _x0(bbox: list[float]) -> float:
    return float(bbox[0])


def _center(bbox: list[float]) -> tuple[float, float]:
    return ((float(bbox[0]) + float(bbox[2])) / 2.0, (float(bbox[1]) + float(bbox[3])) / 2.0)


def _area(bbox: list[float]) -> float:
    return (float(bbox[2]) - float(bbox[0])) * (float(bbox[3]) - float(bbox[1]))


def union_bbox(boxes: list[list[float]]) -> list[float] | None:
    boxes = [box for box in boxes if box and len(box) == 4]
    if not boxes:
        return None
    return [min(float(b[0]) for b in boxes), min(float(b[1]) for b in boxes),
            max(float(b[2]) for b in boxes), max(float(b[3]) for b in boxes)]


def contains(bbox: list[float], point: tuple[float, float], tolerance: float = 0.0) -> bool:
    return (float(bbox[0]) - tolerance <= point[0] <= float(bbox[2]) + tolerance
            and float(bbox[1]) - tolerance <= point[1] <= float(bbox[3]) + tolerance)


def struct_path(*segments: str | int) -> str:
    """`page/<role>/<ordinal>[/<segmen>/<ordinal>...]` — ADR-3."""
    return "/".join(["page", *[str(segment) for segment in segments]])


def line_node_type(text: str) -> str:
    """ADR-7: baris berbutir/nomori menjadi `list_item`, sisanya `line`."""
    return "list_item" if BULLET_RE.match(text) else "line"


def band_index_map(layout_page: dict) -> tuple[dict[int, int], int]:
    """Peta block_id → indeks band. Blok di luar band memakai `len(bands)`."""
    mapping: dict[int, int] = {}
    bands = layout_page.get("bands") or []
    for index, band in enumerate(bands):
        for block_id in band or []:
            mapping.setdefault(int(block_id), index)
    return mapping, len(bands)


def _order_key(band: int, bbox: list[float], rank: int, ident: int | str,
               column_rank: int = 0) -> tuple:
    """Urutan saudara: band_index -> column_rank -> y0 -> x0 -> rank -> ident."""
    return (band, column_rank, _y0(bbox), _x0(bbox), rank, str(ident))


def _paths(entries: list[dict], base: str):
    """Urutkan saudara lalu hasilkan (entry, struct_path) dengan ordinal per segmen — ADR-3."""
    counters: dict[str, int] = {}
    for entry in sorted(entries, key=lambda item: item["key"]):
        segment = entry["segment"]
        ordinal = counters.get(segment, 0)
        counters[segment] = ordinal + 1
        yield entry, f"{base}/{segment}/{ordinal}"


def _place(entries: list[dict], base: str) -> list[dict]:
    return [entry["build"](path) for entry, path in _paths(entries, base)]


def make_node(fp: str, page: int, node_type: str, path: str, bbox: list[float],
              role: str, text: str | None = None, children: list[dict] | None = None,
              caption: str | None = None, vector_density: float | None = None,
              rowspan: int | None = None, colspan: int | None = None) -> dict:
    """Node dengan properti yang diizinkan skema (ADR-2 & P0.2)."""
    node = {
        "node_id": identity.node_id(fp, page, node_type, path),
        "node_type": node_type,
        "struct_path": path,
        "bbox": [float(value) for value in bbox],
        "role": role,
    }
    if text:
        node["text"] = text
    if caption:
        node["caption"] = caption
    if vector_density is not None:
        node["vector_density"] = float(vector_density)
    if rowspan is not None and rowspan > 1:
        node["rowspan"] = int(rowspan)
    if colspan is not None and colspan > 1:
        node["colspan"] = int(colspan)
    if children:
        node["children"] = children
    return node


# ------------------------------------------------------------- pembangun

def text_block_node(fp: str, page: int, path: str, block: dict, role: str) -> tuple[dict, dict]:
    entries = []
    for index, line in enumerate(block.get("lines") or []):
        text = normalize_text(line.get("text", ""))
        bbox = line.get("bbox")
        if not text or not bbox:
            continue
        node_type = line_node_type(text)
        entries.append({
            "key": (_y0(bbox), _x0(bbox), index),
            "segment": node_type,
            "build": lambda target, bbox=bbox, text=text, node_type=node_type: make_node(
                fp, page, node_type, target, bbox, "line", text),
        })
    children = _place(entries, path)
    node = make_node(fp, page, "block", path, block["bbox"], role,
                     text=block_text(block), children=children)
    unit = {"nodes": [node["node_id"]], "text": block_text(block)}
    return node, unit


def compute_cell_spans(cells: list[dict], num_rows: int, num_cols: int) -> dict[tuple[int, int], tuple[int, int]]:
    """Hitung (rowspan, colspan) untuk setiap sel ber-bbox dalam tabel."""
    present = {(int(c["row"]), int(c["col"])): c for c in cells}
    spans: dict[tuple[int, int], tuple[int, int]] = {}
    covered = set()
    for r in range(num_rows):
        for c in range(num_cols):
            if (r, c) not in present or (r, c) in covered:
                continue
            colspan = 1
            for next_c in range(c + 1, num_cols):
                if (r, next_c) in present or (r, next_c) in covered:
                    break
                colspan += 1
            rowspan = 1
            for next_r in range(r + 1, num_rows):
                can_expand = True
                for col_k in range(c, c + colspan):
                    if (next_r, col_k) in present or (next_r, col_k) in covered:
                        can_expand = False
                        break
                if not can_expand:
                    break
                rowspan += 1
            for dr in range(rowspan):
                for dc in range(colspan):
                    covered.add((r + dr, c + dc))
            spans[(r, c)] = (rowspan, colspan)
    return spans


def table_node(fp: str, page: int, path: str, block: dict, role: str) -> tuple[dict, dict[str, dict], int]:
    """Pohon table→row→cell. Sel gabungan memiliki rowspan dan colspan (ADR-5 & P0.2)."""
    cells = list(block.get("cells") or [])
    num_rows = int(block.get("rows") or 0)
    num_cols = int(block.get("cols") or 0)
    spans = compute_cell_spans(cells, num_rows, num_cols)
    recovered = sum(rs * cs - 1 for rs, cs in spans.values() if rs > 1 or cs > 1)

    rows = sorted({int(cell["row"]) for cell in cells})
    entries = []
    units: dict[str, dict] = {}
    for row_index, row_number in enumerate(rows):
        row_cells = sorted([cell for cell in cells if int(cell["row"]) == row_number],
                           key=lambda cell: int(cell["col"]))
        cell_entries = []
        for col_index, cell in enumerate(row_cells):
            text = normalize_text(cell.get("text", ""))
            bbox = cell.get("bbox")
            if not bbox:
                continue
            r_coord = int(cell["row"])
            c_coord = int(cell["col"])
            r_span, c_span = spans.get((r_coord, c_coord), (1, 1))
            lines_data = cell.get("lines") or []
            line_entries = []
            for l_idx, l_obj in enumerate(lines_data):
                l_text = normalize_text(l_obj.get("text", ""))
                l_bbox = l_obj.get("bbox")
                if l_text and l_bbox:
                    line_entries.append({
                        "key": (_y0(l_bbox), _x0(l_bbox), l_idx),
                        "segment": "line",
                        "build": lambda target, l_bbox=l_bbox, l_text=l_text: make_node(
                            fp, page, "line", target, l_bbox, "line", l_text),
                    })

            entry = {
                "key": (_y0(bbox), _x0(bbox), int(cell["col"])),
                "segment": "cell",
                "build": lambda target, bbox=bbox, text=text, r_span=r_span, c_span=c_span, line_entries=line_entries: make_node(
                    fp, page, "cell", target, bbox, "cell", text,
                    children=_place(line_entries, target) if line_entries else None,
                    rowspan=r_span if r_span > 1 else None,
                    colspan=c_span if c_span > 1 else None),
            }
            if text:
                unit_key = f"cell:{block.get('id')}:{cell['row']}:{cell['col']}"
                entry["_unit"] = (unit_key, text)
            cell_entries.append(entry)
        if not cell_entries:
            continue
        row_bbox = union_bbox([cell["bbox"] for cell in row_cells if cell.get("bbox")]) or block["bbox"]
        entries.append({
            "key": (_y0(row_bbox), _x0(row_bbox), row_index),
            "segment": "row",
            "build": lambda target, row_bbox=row_bbox, cell_entries=cell_entries: make_node(
                fp, page, "row", target, row_bbox, "row", children=_build_cells(cell_entries, target, units)),
        })
    children = _place(entries, path)
    node = make_node(fp, page, "table", path, block["bbox"], role, children=children)
    return node, units, recovered


def _build_cells(entries: list[dict], base: str, units: dict[str, dict]) -> list[dict]:
    nodes = []
    for entry, path in _paths(entries, base):
        node = entry["build"](path)
        if "_unit" in entry:
            key, text = entry["_unit"]
            units[key] = {"nodes": [node["node_id"]], "text": text}
        nodes.append(node)
    return nodes


def figure_node(fp: str, page: int, path: str, image: dict, caption: str | None) -> dict:
    bbox = image["bbox"]
    children = None
    if caption:
        caption_path = f"{path}/caption/0"
        children = [make_node(fp, page, "caption", caption_path, bbox, "caption", caption)]
    vector_density = image.get("vector_density")
    return make_node(fp, page, "figure", path, bbox, "figure", children=children,
                     vector_density=vector_density)


def figure_images(elements_page: dict) -> list[dict]:
    """Gambar yang layak menjadi node `figure` (ADR-6)."""
    images = [image for image in elements_page.get("images") or []
              if image.get("kind") in FIGURE_KINDS and image.get("bbox")
              and _area(image["bbox"]) > 0]
    return sorted(images, key=lambda image: (_y0(image["bbox"]), _x0(image["bbox"])))


def caption_for(image: dict, pairs: list[dict]) -> str | None:
    for pair in pairs:
        other = pair.get("image_bbox")
        if not other or len(other) != 4:
            continue
        if all(abs(float(a) - float(b)) <= CAPTION_TOLERANCE for a, b in zip(image["bbox"], other)):
            caption = normalize_text(pair.get("callout_excerpt", ""))
            return caption or None
    return None


def assign_cards(card_boxes: list[list[float]], blocks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Cermin `render_layout.assign_cards` jalur `card_groups` (tanpa fallback bands)."""
    cards = [{"bbox": list(box), "blocks": []} for box in card_boxes]
    leftover = []
    for block in blocks:
        point = _center(block["bbox"])
        target = next((card for card in cards if contains(card["bbox"], point)), None)
        if target is None:
            leftover.append(block)
        else:
            target["blocks"].append(block)
    return [card for card in cards if card["blocks"]], leftover


# ---------------------------------------------------------------- halaman

def _role_assignment(blocks: list[dict], layout_page: dict) -> dict[int, str]:
    """Peran region per block: `block_ids` layout dulu, lalu containment, sisanya body."""
    regions = layout_page.get("regions") or []
    assignment: dict[int, str] = {}
    for region in regions:
        role = region.get("role") or "body"
        for block_id in region.get("block_ids") or []:
            assignment.setdefault(int(block_id), role)
    boxes = [(region.get("role") or "body", region.get("bbox")) for region in regions]
    boxes = [(role, bbox) for role, bbox in boxes if bbox and len(bbox) == 4]
    for block in blocks:
        block_id = int(block["id"])
        if block_id in assignment or not block.get("bbox"):
            continue
        point = _center(block["bbox"])
        hit = next((role for role, bbox in boxes if contains(bbox, point)), "body")
        assignment[block_id] = hit if hit in REGION_ORDER else "body"
    return assignment


def _role_of_point(point: tuple[float, float], layout_page: dict) -> str:
    for region in layout_page.get("regions") or []:
        bbox = region.get("bbox")
        if bbox and len(bbox) == 4 and contains(bbox, point):
            role = region.get("role") or "body"
            return role if role in REGION_ORDER else "body"
    return "body"


def build_page(doc: str, page: int, geometry_page: dict, layout_page: dict,
               elements_page: dict, fp: str,
               semantic_page: dict | None = None,
               legacy_order: bool = False) -> tuple[dict, dict[str, dict], dict]:
    layout_page = layout_page or {}
    elements_page = elements_page or {}
    width = float(geometry_page.get("width") or 0.0)
    height = float(geometry_page.get("height") or 0.0)
    blocks = geometry_page.get("blocks") or []
    band_map, band_fallback = band_index_map(layout_page)

    kutipan_texts: list[str] = []
    if semantic_page:
        card = semantic_page.get("card") if isinstance(semantic_page, dict) and "card" in semantic_page else semantic_page
        if isinstance(card, dict):
            for k in card.get("kutipan") or []:
                norm_k = normalize_text(k)
                if norm_k:
                    kutipan_texts.append(norm_k)

    assignment = _role_assignment(blocks, layout_page)
    buckets: dict[str, list[dict]] = {role: [] for role in REGION_ORDER}
    for block in blocks:
        role = assignment.get(int(block["id"]), "body")
        buckets[role if role in buckets else "body"].append(block)

    pairs = elements_page.get("pairs") or []
    figure_buckets: dict[str, list[dict]] = {role: [] for role in REGION_ORDER}
    for image in figure_images(elements_page):
        figure_buckets[_role_of_point(_center(image["bbox"]), layout_page)].append(image)

    layout_boxes = {region.get("role"): region.get("bbox")
                    for region in layout_page.get("regions") or [] if region.get("bbox")}
    card_boxes = ((layout_page.get("drawings") or {}).get("card_groups") or [])
    units: dict[str, dict] = {}
    diagnostics = {"cards": 0, "figures": 0, "merged_or_missing_cells": 0,
                   "recovered_spanned_cells": 0, "regions": 0}

    regions: list[dict] = []
    role_counters: dict[str, int] = {role: 0 for role in REGION_ORDER}
    for role in REGION_ORDER:
        members = buckets[role]
        images = figure_buckets[role]
        if not members and not images:
            continue
        region_path = f"page/{role}/{role_counters[role]}"
        entries = _region_entries(doc, page, fp, role, members, images, pairs,
                                  band_map, band_fallback, card_boxes, units, diagnostics,
                                  kutipan_texts, legacy_order=legacy_order)
        children = _place(entries, region_path)
        bbox = layout_boxes.get(role) or union_bbox([child["bbox"] for child in children])
        if not bbox:
            continue
        regions.append(make_node(fp, page, "region", region_path, bbox, role, children=children))
        role_counters[role] += 1
        diagnostics["regions"] += 1

    page_payload = {
        "page": int(page),
        "width": width,
        "height": height,
        "reading_order": reading_order(regions),
        "regions": regions,
    }
    for block in blocks:
        if block.get("type") == "table":
            declared = int(block.get("rows") or 0) * int(block.get("cols") or 0)
            diagnostics["merged_or_missing_cells"] += max(0, declared - len(block.get("cells") or []))
    return page_payload, units, diagnostics


def _region_entries(doc, page, fp, role, members, images, pairs, band_map,
                    band_fallback, card_boxes, units, diagnostics,
                    kutipan_texts: list[str] | None = None,
                    legacy_order: bool = False) -> list[dict]:
    entries: list[dict] = []
    texts = [block for block in members if block.get("type") == "text"]
    others = [block for block in members if block.get("type") != "text"]

    cards: list[dict] = []
    leftover = texts
    if role == "body" and card_boxes:
        cards, leftover = assign_cards(card_boxes[0]["bboxes"], texts)
        diagnostics["cards"] += len(cards)

    for block in leftover + others:
        band = band_map.get(int(block["id"]), band_fallback)
        if block.get("type") == "table":
            entries.append({
                "key": _order_key(band, block["bbox"], KIND_RANK["table"], block["id"]),
                "segment": "table",
                "build": lambda target, block=block, role=role: _table_entry(
                    fp, page, target, block, role, units, diagnostics),
            })
        else:
            block_t = block_text(block)
            is_kutipan = any(k in block_t or block_t in k for k in (kutipan_texts or []))
            block_role = "kutipan" if is_kutipan else role
            col_rank = 0 if legacy_order else int(block.get("column") or 0)
            entries.append({
                "key": _order_key(band, block["bbox"], KIND_RANK["block"], block["id"], column_rank=col_rank),
                "segment": "block",
                "build": lambda target, block=block, block_role=block_role: _block_entry(
                    fp, page, target, block, block_role, units),
            })

    for card in cards:
        members_inside = card["blocks"]
        band = min((band_map.get(int(block["id"]), band_fallback) for block in members_inside),
                   default=band_fallback)
        entries.append({
            "key": _order_key(band, card["bbox"], KIND_RANK["card"], round(_y0(card["bbox"]), 2)),
            "segment": "card",
            "build": lambda target, card=card, band=band: _card_entry(
                fp, page, target, card, band, band_map, band_fallback, role, units, kutipan_texts),
        })

    for image in images:
        entries.append({
            "key": _order_key(band_fallback, image["bbox"], KIND_RANK["figure"],
                              round(_x0(image["bbox"]), 2)),
            "segment": "figure",
            "build": lambda target, image=image: _figure_entry(
                fp, page, target, image, pairs, diagnostics),
        })
    return entries


def _block_entry(fp, page, path, block, role, units) -> dict:
    node, unit = text_block_node(fp, page, path, block, role)
    units[f"block:{block['id']}"] = unit
    return node


def _table_entry(fp, page, path, block, role, units, diagnostics) -> dict:
    node, cell_units, recovered = table_node(fp, page, path, block, role)
    units.update(cell_units)
    diagnostics["recovered_spanned_cells"] += recovered
    return node


def _card_entry(fp, page, path, card, band, band_map, band_fallback, role, units,
                kutipan_texts: list[str] | None = None) -> dict:
    entries = []
    for block in card["blocks"]:
        block_band = band_map.get(int(block["id"]), band_fallback)
        block_t = block_text(block)
        is_kutipan = any(k in block_t or block_t in k for k in (kutipan_texts or []))
        block_role = "kutipan" if is_kutipan else role
        entries.append({
            "key": _order_key(block_band, block["bbox"], KIND_RANK["block"], block["id"]),
            "segment": "block",
            "build": lambda target, block=block, block_role=block_role: _block_entry(
                fp, page, target, block, block_role, units),
        })
    children = _place(entries, path)
    return make_node(fp, page, "region", path, card["bbox"], "card", children=children)


def _figure_entry(fp, page, path, image, pairs, diagnostics) -> dict:
    diagnostics["figures"] += 1
    return figure_node(fp, page, path, image, caption_for(image, pairs))


# ---------------------------------------------------------------- dokumen

def reading_order(regions: list[dict]) -> list[str]:
    """Leaf node (tanpa children) dalam urutan lintas-halaman kanonik — ADR-4."""
    order: list[str] = []
    for region in regions:
        order.extend(leaves(region))
    return order


def leaves(node: dict) -> list[str]:
    order: list[str] = []

    def walk(current: dict) -> None:
        children = current.get("children")
        if not children:
            order.append(current["node_id"])
            return
        for child in children:
            walk(child)

    walk(node)
    return order


def build_document(doc: str, fp: str, source_parent: str | None, pages: list[dict]) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "doc": doc,
        "source_fingerprint": fp,
        "source_parent": source_parent,
        "pages": pages,
    }


def iter_nodes(page_payload: dict):
    """Telusuri seluruh node satu halaman (region → ... → leaf)."""
    stack = list(reversed(page_payload.get("regions") or []))
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.get("children") or []))


def recompute_node_id(payload: dict) -> list[dict]:
    """Hitung ulang setiap node_id dari kontrak; kembalikan yang tidak konsisten."""
    problems = []
    fp = payload.get("source_fingerprint") or ""
    for page_payload in payload.get("pages") or []:
        page = int(page_payload.get("page") or 0)
        for node in iter_nodes(page_payload):
            try:
                expected = identity.node_id(fp, page, node.get("node_type"), node.get("struct_path") or "")
            except ValueError as error:
                problems.append({"page": page, "struct_path": node.get("struct_path"), "error": str(error)})
                continue
            if expected != node.get("node_id"):
                problems.append({"page": page, "struct_path": node.get("struct_path"),
                                 "expected": expected, "actual": node.get("node_id")})
    return problems


def coverage_gate(units: dict[str, dict], geometry_page: dict) -> dict:
    """Setiap unit verbatim geometri harus hadir tepat satu kali sebagai leaf."""
    expected = expected_units(geometry_page)
    missing = sorted(set(expected) - set(units))
    extra = sorted(set(units) - set(expected))
    duplicated = sorted(key for key, unit in units.items() if len(unit["nodes"]) != 1)
    mismatched = sorted(key for key in set(expected) & set(units)
                        if expected[key]["text"] != units[key]["text"])
    return {"missing": missing, "extra": extra, "duplicated": duplicated,
            "mismatched": mismatched, "expected": len(expected)}


def validate_document(payload: dict, schema_path) -> None:
    """Validasi terhadap JSON Schema (Draft 2020-12); tanpa `jsonschema` dilewati."""
    try:
        import jsonschema
    except ImportError:
        print("⚠ jsonschema tidak tersedia; validasi skema dilewati")
        return
    import json

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    problems = [f"{'/'.join(str(part) for part in error.absolute_path)}: {error.message}"
                for error in validator.iter_errors(payload)]
    if problems:
        raise SystemExit("❌ dokumen tidak sesuai skema:\n" + "\n".join(problems[:20]))
