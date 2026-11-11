#!/usr/bin/env python3
"""Renderer template arketipe + skor kemiripan layout (read-only).

Membaca `storage/layout/<slug>.json` dan `storage/geometry/<slug>.json`, lalu:
- menyusun konteks template (judul, badan, band, kartu, sidebar, tabel),
- memilih template arketipe jika kontrak slotnya terpenuhi (jika tidak: fallback),
- merender HTML verbatim (teks hanya di-escape, tidak diubah),
- memeriksa verbatim dari HTML hasil render,
- mengukur kemiripan layout lewat headless Chromium (opsional, jika Playwright ada).

Keluaran: `storage/render/<slug>/pNNN.html` dan
`storage/reports/similarity.{json,md}`. Tidak ada kontrol manual di antarmuka.
"""

from __future__ import annotations

import argparse
import html.parser
import math
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import jinja2

import common
import spatial

TEMPLATE_DIR = common.PROJECT / "templates" / "layout"
RENDER_DIR = common.PROJECT / "storage" / "render"
DIFF_DIR = common.PROJECT / "storage" / "diff"
BUILDER = {"name": "render_layout", "version": 1}

SIMILARITY_WEIGHTS = {"center": 0.40, "order": 0.25, "region": 0.20, "size": 0.15}
PASS_SIMILARITY = 0.60
WARN_SIMILARITY = 0.40
CENTER_TOLERANCE = 0.45

TEMPLATE_RULES = {
    "TABLE": "table.html.j2",
    "RELATION_CARDS": "relation_cards.html.j2",
    "CARD_GRID": "cards.html.j2",
    "MATRIX_2X2": "cards.html.j2",
    "KPI_STAT": "cards.html.j2",
    "SIDEBAR_LIST": "sidebar.html.j2",
    "HIERARCHY": "hierarchy.html.j2",
    "PROCESS_FLOW": "flow.html.j2",
    "CYCLE": "flow.html.j2",
    "TIMELINE": "flow.html.j2",
    "COVER": "centered.html.j2",
    "SECTION_DIVIDER": "centered.html.j2",
    "CLOSING": "centered.html.j2",
    "QUOTE": "centered.html.j2",
    "STATEMENT": "centered.html.j2",
}
DEFAULT_TEMPLATE = "text.html.j2"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def block_text(block: dict) -> str:
    return normalize_text(" ".join(line.get("text", "") for line in block.get("lines") or []))


def block_payload(block: dict) -> dict:
    sizes = [line.get("size") for line in block.get("lines") or [] if line.get("size")]
    return {
        "id": block["id"],
        "text": block_text(block),
        "red": any(line.get("red") for line in block.get("lines") or []),
        "bold": any(line.get("bold") for line in block.get("lines") or []),
        "size": max(sizes) if sizes else None,
        "bbox": [round(value, 1) for value in block["bbox"]],
    }


def table_payload(block: dict) -> dict:
    cols = int(block.get("cols") or 0)
    rows = int(block.get("rows") or 0)
    grid = {(cell["row"], cell["col"]): cell for cell in block.get("cells") or []}
    header = block.get("header") or []
    header_texts = []
    for col in range(cols):
        cell = grid.get((0, col)) or {}
        text = (cell.get("text") or "").strip()
        if not text and col < len(header):
            text = str(header[col] or "").strip()
        header_texts.append(text)
    has_header = any(header_texts)
    header_cells = [{"col": col, "text": text} for col, text in enumerate(header_texts)]
    body_rows = []
    for row in range(1 if has_header else 0, rows):
        line = []
        for col in range(cols):
            cell = grid.get((row, col)) or {}
            line.append({"row": row, "col": col, "text": normalize_text(cell.get("text", ""))})
        body_rows.append(line)

    table_bbox = block.get("bbox") or [0, 0, 1, 1]
    table_width = max(1e-6, table_bbox[2] - table_bbox[0])
    table_height = max(1e-6, table_bbox[3] - table_bbox[1])
    col_widths = []
    for col in range(cols):
        widths = [cell["bbox"][2] - cell["bbox"][0] for (row, column), cell in grid.items()
                  if column == col]
        col_widths.append(statistics.median(widths) / table_width if widths else 1.0 / max(1, cols))
    total_width = sum(col_widths) or 1.0
    col_widths = [width / total_width for width in col_widths]
    row_heights = []
    for row in range(rows):
        heights = [cell["bbox"][3] - cell["bbox"][1] for (row_index, _col), cell in grid.items()
                   if row_index == row]
        row_heights.append(max(heights) / table_height if heights else 1.0 / max(1, rows))
    total_height = sum(row_heights) or 1.0
    row_heights = [height / total_height for height in row_heights]

    return {
        "id": block["id"],
        "cols": cols,
        "rows": rows,
        "has_header": has_header,
        "header_cells": header_cells,
        "body_rows": body_rows,
        "col_widths": [round(width, 4) for width in col_widths],
        "row_heights": [round(height, 4) for height in row_heights],
        "bbox": [round(value, 1) for value in block["bbox"]],
    }


POSTER_SKIP_IMAGE_KINDS = {"background", "template"}
POSTER_MIN_IMAGE_AREA = 0.002


def crop_box(bbox: list[float], page_width: float, page_height: float,
             image_width: int, image_height: int) -> tuple[int, int, int, int] | None:
    if page_width <= 0 or page_height <= 0:
        return None
    scale_x = image_width / page_width
    scale_y = image_height / page_height
    x0 = max(0, min(image_width, round(bbox[0] * scale_x)))
    y0 = max(0, min(image_height, round(bbox[1] * scale_y)))
    x1 = max(0, min(image_width, round(bbox[2] * scale_x)))
    y1 = max(0, min(image_height, round(bbox[3] * scale_y)))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return (x0, y0, x1, y1)


def generate_poster_images(slug: str, page_number: int, geometry: dict,
                           assets_dir: Path, page_png: Path) -> list[dict]:
    """Crop gambar sumber (figure/scan/icon) untuk halaman poster + manifest hash."""
    if not page_png.exists():
        return []
    from PIL import Image

    page_width = float(geometry.get("width") or 0)
    page_height = float(geometry.get("height") or 0)
    if page_width <= 0 or page_height <= 0:
        return []
    assets_dir.mkdir(parents=True, exist_ok=True)
    source_hash = common.sha256_file(page_png)
    images = []
    manifest = []
    with Image.open(page_png) as handle:
        canvas = handle.convert("RGB")
        for index, image in enumerate(geometry.get("images") or []):
            kind = image.get("kind") or ""
            if kind in POSTER_SKIP_IMAGE_KINDS:
                continue
            if float(image.get("area_ratio") or 0) < POSTER_MIN_IMAGE_AREA:
                continue
            bbox = image.get("bbox")
            if not bbox:
                continue
            box = crop_box(bbox, page_width, page_height, canvas.width, canvas.height)
            if box is None:
                continue
            crop = canvas.crop(box)
            name = f"p{page_number:03d}-img{index:02d}.jpg"
            target = assets_dir / name
            crop.save(target, format="JPEG", quality=88)
            digest = common.sha256_file(target)
            images.append({
                "path": f"assets/{name}",
                "bbox": [round(float(value), 1) for value in bbox],
                "kind": kind,
                "sha256": digest,
            })
            manifest.append({
                "file": name,
                "kind": kind,
                "source_bbox": [round(float(value), 1) for value in bbox],
                "crop_box": list(box),
                "sha256": digest,
            })
    if manifest:
        common.write_json(assets_dir / f"p{page_number:03d}-images.json", {
            "slug": slug,
            "page": page_number,
            "source_page_png": str(page_png.relative_to(common.PROJECT))
            if page_png.is_relative_to(common.PROJECT) else str(page_png),
            "source_sha256": source_hash,
            "images": manifest,
        })
    return images


def assign_cards(layout: dict, body: list[dict], bands: list[list[dict]],
                 width: float, height: float) -> tuple[list[dict], list[dict], int]:
    groups = (layout.get("drawings") or {}).get("card_groups") or []
    if groups:
        boxes = groups[0]["bboxes"]
        cards = [{"bbox": box, "blocks": []} for box in boxes]
        leftover = []
        for block in body:
            center_x = (block["bbox"][0] + block["bbox"][2]) / 2
            center_y = (block["bbox"][1] + block["bbox"][3]) / 2
            target = None
            for card in cards:
                box = card["bbox"]
                if box[0] <= center_x <= box[2] and box[1] <= center_y <= box[3]:
                    target = card
                    break
            if target is None:
                leftover.append(block)
            else:
                target["blocks"].append(block)
        cards = [card for card in cards if card["blocks"]]
        grid = spatial.grid_shape(boxes, width, height)
        return cards, leftover, max(1, min(4, grid["cols"]))

    cards = [{"bbox": None, "blocks": band} for band in bands if band]
    leftover = [block for block in body if not any(block in band for band in bands)]
    cols = max((len(band) for band in bands), default=1)
    return cards, leftover, max(1, min(4, cols))


def is_header_band(first: list[dict], rest: list[list[dict]]) -> bool:
    """Baris pertama berisi label kolom pendek, baris lain berisi uraian panjang."""
    if not first or not rest:
        return False
    if max(len(block_text(block)) for block in first) > 40:
        return False
    lengths = [len(block_text(block)) for band in rest for block in band]
    return bool(lengths) and statistics.median(lengths) >= 50


def relation_grid(body: list[dict], bands: list[list[dict]]) -> dict:
    """Bentuk baris x kolom untuk RELATION_CARDS, dengan header kolom terpisah.

    Satu sel boleh memuat beberapa blok (mis. judul kartu + uraian). Semua blok
    yang tidak punya kolom masuk `leftover` agar tidak ada teks yang hilang.
    """
    band_list = [band for band in bands if band]
    header_band: list[dict] = []
    if len(band_list) >= 2 and is_header_band(band_list[0], band_list[1:]):
        header_band = band_list[0]
        band_list = band_list[1:]
    column_ids = sorted({block.get("column") for band in band_list
                         for block in band if block.get("column")})

    def cells(band: list[dict]) -> tuple[list[list[dict]], list[dict]]:
        if not column_ids:
            return [list(band)], []
        groups: dict[int, list[dict]] = {column: [] for column in column_ids}
        extras = []
        for block in band:
            column = block.get("column")
            if column in groups:
                groups[column].append(block)
            else:
                extras.append(block)
        return [groups[column] for column in column_ids], extras

    headers, header_extras = cells(header_band) if header_band else ([], [])
    rows, row_extras = [], []
    for band in band_list:
        row_cells, extras = cells(band)
        rows.append([[block_payload(block) for block in cell] for cell in row_cells])
        row_extras.extend(extras)
    leftover = header_extras + row_extras
    return {
        "headers": [[block_payload(block) for block in cell] for cell in headers],
        "rows": rows,
        "leftover": leftover,
        "cols": max(1, min(4, len(column_ids) or max((len(band) for band in band_list), default=1))),
    }


def flatten_bands(bands: list[list[dict]]) -> list[dict]:
    ordered = []
    for band in bands:
        ordered.extend(sorted(band, key=lambda block: block["bbox"][0]))
    return ordered


def split_sidebar(body: list[dict]) -> dict:
    counts = Counter(block.get("column") for block in body if block.get("column"))
    if len(counts) < 2:
        return {"left": [], "right": []}
    low_column = min(counts, key=counts.get)
    high_column = max(counts, key=counts.get)
    left = sorted([block for block in body if block.get("column") == low_column],
                  key=lambda block: (block["bbox"][1], block["bbox"][0]))
    right = sorted([block for block in body if block.get("column") == high_column],
                   key=lambda block: (block["bbox"][1], block["bbox"][0]))
    used = {block["id"] for block in left} | {block["id"] for block in right}
    right += [block for block in body if block["id"] not in used]
    return {"left": left, "right": right}


def build_context(slug: str, page: int, layout: dict, geometry: dict) -> dict:
    width = float(geometry.get("width") or 1)
    height = float(geometry.get("height") or 1)
    text_blocks = {block["id"]: block for block in geometry.get("blocks") or []
                   if block["type"] == "text"}
    regions = {region["role"]: region for region in layout.get("regions") or []}

    def region_blocks(role: str) -> list[dict]:
        ids = (regions.get(role) or {}).get("block_ids") or []
        blocks = [text_blocks[block_id] for block_id in ids if block_id in text_blocks]
        return sorted(blocks, key=lambda block: (block["bbox"][1], block["bbox"][0]))

    title = region_blocks("title")
    footer = region_blocks("footer")
    body_ids = set((regions.get("body") or {}).get("block_ids") or [])
    covered = {block["id"] for block in title} | {block["id"] for block in footer} | body_ids
    body_ids |= {block_id for block_id in text_blocks if block_id not in covered}
    body = sorted([text_blocks[block_id] for block_id in body_ids if block_id in text_blocks],
                  key=lambda block: (block["bbox"][1], block["bbox"][0]))

    bands = spatial.band_groups(body)
    tables = [table_payload(block) for block in geometry.get("blocks") or []
              if block["type"] == "table"]
    cards, leftover, card_cols = assign_cards(layout, body, bands, width, height)
    relation = relation_grid(body, bands)
    sidebar = split_sidebar(body)
    table_area = sum((table["bbox"][2] - table["bbox"][0]) * (table["bbox"][3] - table["bbox"][1])
                     for table in geometry.get("blocks") or [] if table["type"] == "table")
    table_fill = (len(tables) == 1 and len(body) <= 2
                  and table_area / (width * height) >= 0.35)
    levels = [[block_payload(block) for block in band] for band in bands]
    steps = [block_payload(block) for block in flatten_bands(bands)]

    return {
        "slug": slug,
        "page": page,
        "width": round(width, 1),
        "height": round(height, 1),
        "archetype": layout.get("archetype") or "MIXED",
        "order_mode": layout.get("order_mode") or "ambiguous",
        "layout_class": "",
        "suppress_title": False,
        "table_fill": table_fill,
        "title": [block_payload(block) for block in title],
        "body": [block_payload(block) for block in body],
        "footer": [block_payload(block) for block in footer],
        "tables": tables,
        "cards": [{"bbox": card["bbox"],
                   "blocks": [block_payload(block) for block in card["blocks"]]}
                  for card in cards],
        "card_cols": card_cols,
        "leftover": [block_payload(block) for block in leftover],
        "relation_rows": relation["rows"],
        "relation_headers": relation["headers"],
        "relation_leftover": [block_payload(block) for block in relation["leftover"]],
        "relation_cols": relation["cols"],
        "sidebar": {
            "left": [block_payload(block) for block in sidebar["left"]],
            "right": [block_payload(block) for block in sidebar["right"]],
        },
        "poster_blocks": [block_payload(block) for block in flatten_bands(
            spatial.band_groups(list(text_blocks.values())))],
        "poster_images": [],
        "levels": levels,
        "steps": steps,
        "notes": [],
    }


def choose_template(archetype: str, context: dict) -> tuple[str, str]:
    """Kembalikan (template, alasan fallback). Alasan kosong = kontrak terpenuhi."""
    template = TEMPLATE_RULES.get(archetype, DEFAULT_TEMPLATE)
    if template == "table.html.j2" and not context["tables"]:
        return DEFAULT_TEMPLATE, "kontrak TABLE gagal: tidak ada tabel"
    if template == "cards.html.j2" and not context["cards"]:
        return DEFAULT_TEMPLATE, "kontrak kartu gagal: tidak ada kartu"
    if template == "relation_cards.html.j2" and len(context["relation_rows"]) < 1:
        return DEFAULT_TEMPLATE, "kontrak kartu relasi gagal: tidak ada baris"
    if template == "sidebar.html.j2" and not (context["sidebar"]["left"]
                                              and context["sidebar"]["right"]):
        return DEFAULT_TEMPLATE, "kontrak sidebar gagal: kolom tidak lengkap"
    if template == "hierarchy.html.j2" and len(context["levels"]) < 2:
        return DEFAULT_TEMPLATE, "kontrak hierarki gagal: kurang dari 2 tingkat"
    if template == "flow.html.j2" and len(context["steps"]) < 2:
        return DEFAULT_TEMPLATE, "kontrak alur gagal: kurang dari 2 langkah"
    return template, ""


def expected_units(geometry: dict) -> dict[str, dict]:
    """Unit verbatim: teks blok + teks sel tabel (kosong tidak dihitung)."""
    units: dict[str, dict] = {}
    for block in geometry.get("blocks") or []:
        if block["type"] == "text":
            text = block_text(block)
            if text:
                units[f"block:{block['id']}"] = {"text": text}
        elif block["type"] == "table":
            for cell in block.get("cells") or []:
                text = normalize_text(cell.get("text", ""))
                if text:
                    units[f"cell:{block['id']}:{cell['row']}:{cell['col']}"] = {"text": text}
    return units


def source_rects(geometry: dict) -> dict[str, dict]:
    width = float(geometry.get("width") or 1)
    height = float(geometry.get("height") or 1)
    rects: dict[str, dict] = {}
    for block in geometry.get("blocks") or []:
        if block["type"] not in ("text", "table"):
            continue
        x0, y0, x1, y1 = block["bbox"]
        key = f"block:{block['id']}" if block["type"] == "text" else f"table:{block['id']}"
        rects[key] = {
            "x": x0 / width, "y": y0 / height,
            "w": (x1 - x0) / width, "h": (y1 - y0) / height,
        }
        if block["type"] == "table":
            for cell in block.get("cells") or []:
                bx0, by0, bx1, by1 = cell["bbox"]
                rects[f"cell:{block['id']}:{cell['row']}:{cell['col']}"] = {
                    "x": bx0 / width, "y": by0 / height,
                    "w": (bx1 - bx0) / width, "h": (by1 - by0) / height,
                }
    return rects


class UnitParser(html.parser.HTMLParser):
    """Ambil teks dari elemen ber-`data-block-id` / `data-cell` (bukan label template)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, dict]] = []
        self.current_table: str | None = None
        self.capture: str | None = None
        self.buffer: list[str] = []
        self.units: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: (value or "") for name, value in attrs}
        self.stack.append((tag, attributes))
        if "data-table-id" in attributes:
            self.current_table = attributes["data-table-id"]
        if "data-block-id" in attributes:
            self.capture = f"block:{attributes['data-block-id']}"
            self.buffer = []
        elif "data-cell" in attributes and self.current_table:
            row, col = attributes["data-cell"].split(",")
            self.capture = f"cell:{self.current_table}:{row}:{col}"
            self.buffer = []

    def handle_endtag(self, tag: str) -> None:
        if self.capture is not None:
            self.units.setdefault(self.capture, []).append(normalize_text("".join(self.buffer)))
            self.capture = None
            self.buffer = []
        while self.stack:
            open_tag, attributes = self.stack.pop()
            if open_tag == tag:
                if "data-table-id" in attributes:
                    self.current_table = None
                break

    def handle_data(self, data: str) -> None:
        if self.capture is not None:
            self.buffer.append(data)


def parsed_units(html_text: str) -> dict[str, list[str]]:
    parser = UnitParser()
    parser.feed(html_text)
    parser.close()
    return parser.units


def verbatim_report(expected: dict[str, dict], rendered: dict[str, list[str]]) -> dict:
    matched = 0
    missing, mismatch, duplicate = [], [], []
    for key, unit in expected.items():
        texts = rendered.get(key)
        if not texts:
            missing.append(key)
            continue
        if texts[0] == unit["text"]:
            matched += 1
            if len(texts) > 1:
                duplicate.append(key)
        else:
            mismatch.append(key)
    extra = [key for key in rendered if key not in expected]
    total = len(expected)
    return {
        "score": round(matched / total, 4) if total else 1.0,
        "expected": total,
        "matched": matched,
        "missing": missing,
        "mismatch": mismatch,
        "duplicate": duplicate,
        "extra": extra,
    }


def _union(rects: list[dict]) -> dict | None:
    if not rects:
        return None
    x0 = min(rect["x"] for rect in rects)
    y0 = min(rect["y"] for rect in rects)
    x1 = max(rect["x"] + rect["w"] for rect in rects)
    y1 = max(rect["y"] + rect["h"] for rect in rects)
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


def _iou(left: dict | None, right: dict | None) -> float:
    if not left or not right:
        return 0.0
    x0 = max(left["x"], right["x"])
    y0 = max(left["y"], right["y"])
    x1 = min(left["x"] + left["w"], right["x"] + right["w"])
    y1 = min(left["y"] + left["h"], right["y"] + right["h"])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    intersection = (x1 - x0) * (y1 - y0)
    union = left["w"] * left["h"] + right["w"] * right["h"] - intersection
    return intersection / union if union > 0 else 0.0


def _order_score(keys: list[str], source: dict[str, dict], rendered: dict[str, dict]) -> float:
    source_order = sorted(keys, key=lambda key: (source[key]["y"], source[key]["x"]))
    rank = {key: index for index, key in enumerate(
        sorted(keys, key=lambda key: (rendered[key]["y"], rendered[key]["x"])))}
    pairs = concordant = 0
    for left in range(len(source_order)):
        for right in range(left + 1, len(source_order)):
            pairs += 1
            if rank[source_order[left]] < rank[source_order[right]]:
                concordant += 1
    return concordant / pairs if pairs else 1.0


def similarity_report(source: dict[str, dict], rendered: dict[str, dict]) -> dict:
    keys = [key for key in source if key in rendered]
    coverage = len(keys) / len(source) if source else 1.0
    if not keys:
        return {"similarity": 0.0, "coverage": round(coverage, 4),
                "center": 0.0, "order": 0.0, "region": 0.0, "size": 0.0}
    center_values, size_values = [], []
    for key in keys:
        src, ren = source[key], rendered[key]
        dx = (src["x"] + src["w"] / 2) - (ren["x"] + ren["w"] / 2)
        dy = (src["y"] + src["h"] / 2) - (ren["y"] + ren["h"] / 2)
        center_values.append(max(0.0, 1.0 - math.hypot(dx, dy) / CENTER_TOLERANCE))
        size_values.append(min(src["w"], ren["w"]) / max(src["w"], ren["w"], 1e-6))
    center = sum(center_values) / len(center_values)
    size = sum(size_values) / len(size_values)
    order = _order_score(keys, source, rendered)
    region = _iou(_union([source[key] for key in keys]),
                  _union([rendered[key] for key in keys]))
    similarity = (SIMILARITY_WEIGHTS["center"] * center
                  + SIMILARITY_WEIGHTS["order"] * order
                  + SIMILARITY_WEIGHTS["region"] * region
                  + SIMILARITY_WEIGHTS["size"] * size)
    return {
        "similarity": round(similarity, 4),
        "coverage": round(coverage, 4),
        "center": round(center, 4),
        "order": round(order, 4),
        "region": round(region, 4),
        "size": round(size, 4),
        "units": len(keys),
    }


def measure_files(paths: list[Path]) -> dict[str, dict]:
    """Ukur rect elemen hasil render dengan Chromium headless (opsional)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {}
    script = """
    () => {
      const slide = document.querySelector('.slide, .poster');
      if (!slide) return {};
      const box = slide.getBoundingClientRect();
      const out = {};
      const push = (key, el) => {
        const rect = el.getBoundingClientRect();
        out[key] = {
          x: (rect.left - box.left) / box.width,
          y: (rect.top - box.top) / box.height,
          w: rect.width / box.width,
          h: rect.height / box.height
        };
      };
      document.querySelectorAll('[data-block-id]').forEach(el =>
        push('block:' + el.getAttribute('data-block-id'), el));
      document.querySelectorAll('[data-table-id]').forEach(el => {
        const tableId = el.getAttribute('data-table-id');
        push('table:' + tableId, el);
        el.querySelectorAll('[data-cell]').forEach(cell => {
          const key = cell.getAttribute('data-cell').split(',');
          push('cell:' + tableId + ':' + key[0] + ':' + key[1], cell);
        });
      });
      return out;
    }
    """
    results: dict[str, dict] = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1600})
        for path in paths:
            page.goto(path.as_uri(), wait_until="load")
            results[str(path)] = page.evaluate(script)
        browser.close()
    return results


def build_document(meta: dict, env: jinja2.Environment) -> dict | None:
    layout_path = common.PROJECT / "storage" / "layout" / f"{meta['slug']}.json"
    geometry_path = common.GEOMETRY_DIR / f"{meta['slug']}.json"
    if not layout_path.exists() or not geometry_path.exists():
        return None
    layout_payload = common.read_json(layout_path)
    geometry_payload = common.read_json(geometry_path)
    geometry_pages = {page["page"]: page for page in geometry_payload.get("pages") or []}
    layout_pages = {page["page"]: page for page in layout_payload.get("pages") or []}

    target = RENDER_DIR / meta["slug"]
    target.mkdir(parents=True, exist_ok=True)
    entries = []
    for page_number, layout in sorted(layout_pages.items()):
        geometry = geometry_pages.get(page_number)
        if geometry is None:
            continue
        context = build_context(meta["slug"], page_number, layout, geometry)
        template_name, fallback = choose_template(context["archetype"], context)
        context["template"] = template_name
        centered = template_name == "centered.html.j2"
        context["layout_class"] = "is-centered" if centered else ""
        context["suppress_title"] = centered
        try:
            html_text = env.get_template(template_name).render(**context)
        except jinja2.TemplateError as exc:  # noqa: BLE001 - tampilkan sebagai temuan
            template_name, fallback = DEFAULT_TEMPLATE, f"render gagal: {exc}"
            context["template"] = template_name
            html_text = env.get_template(template_name).render(**context)
        path = target / f"p{page_number:03d}.html"
        path.write_text(html_text, encoding="utf-8")
        report = verbatim_report(expected_units(geometry), parsed_units(html_text))

        poster_html = env.get_template("poster.html.j2").render(**context)
        poster_path = target / f"p{page_number:03d}-poster.html"
        poster_path.write_text(poster_html, encoding="utf-8")
        poster_report = verbatim_report(expected_units(geometry), parsed_units(poster_html))

        entries.append({
            "slug": meta["slug"],
            "page": page_number,
            "archetype": context["archetype"],
            "order_mode": context["order_mode"],
            "template": template_name,
            "template_fallback": fallback,
            "path": str(path.relative_to(common.PROJECT)),
            "verbatim": report,
            "source": source_rects(geometry),
            "poster": {
                "path": str(poster_path.relative_to(common.PROJECT)),
                "verbatim": poster_report,
            },
            "poster_selected": False,
            "poster_images": 0,
            "poster_context": context,
            "poster_geometry": geometry,
        })
    return {
        "slug": meta["slug"],
        "file": meta["file"],
        "source": layout_payload.get("source") or {},
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "pages": entries,
    }


def page_verdict(verbatim_score: float, similarity: float | None) -> str:
    if verbatim_score < 1.0:
        return "FAIL"
    if similarity is None:
        return "UNMEASURED"
    if similarity >= PASS_SIMILARITY:
        return "PASS"
    if similarity >= WARN_SIMILARITY:
        return "WARN"
    return "FAIL"


def write_report(documents: list[dict], measured: bool) -> dict:
    pages = [page for document in documents for page in document["pages"]]
    for page in pages:
        page["poster_selected"] = page.get("poster_selected", False)
        page["poster_images"] = page.get("poster_images", 0)
        page.pop("poster", None)
        page.pop("poster_context", None)
        page.pop("poster_geometry", None)
        rendered = page.pop("rendered", None)
        if measured and rendered and len(page["source"]) >= 2:
            similarity = similarity_report(page["source"], rendered)
        else:
            similarity = None
        page["similarity"] = similarity
        page["verdict"] = page_verdict(page["verbatim"]["score"],
                                       similarity["similarity"] if similarity else None)
        page.pop("source", None)

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": BUILDER,
        "measured": measured,
        "weights": SIMILARITY_WEIGHTS,
        "thresholds": {"pass": PASS_SIMILARITY, "warn": WARN_SIMILARITY},
        "documents": documents,
        "totals": {
            "pages": len(pages),
            "passed": sum(1 for page in pages if page["verdict"] == "PASS"),
            "warn": sum(1 for page in pages if page["verdict"] == "WARN"),
            "fail": sum(1 for page in pages if page["verdict"] == "FAIL"),
            "unmeasured": sum(1 for page in pages if page["verdict"] == "UNMEASURED"),
            "verbatim_fail": sum(1 for page in pages if page["verbatim"]["score"] < 1.0),
            "fallback": sum(1 for page in pages if page["template_fallback"]),
            "poster_selected": sum(1 for page in pages if page["poster_selected"]),
            "poster_images": sum(page["poster_images"] for page in pages),
        },
    }
    common.write_json(common.REPORT_DIR / "similarity.json", summary)

    by_archetype: dict[str, list[dict]] = {}
    for page in pages:
        by_archetype.setdefault(page["archetype"], []).append(page)
    lines = [
        "# Render Template & Kemiripan Layout",
        "",
        f"Dibuat: {summary['generated_at']} · pengukuran DOM: {'ya' if measured else 'tidak'}",
        "",
        "Dua sumbu terpisah: **verbatim** (teks harus identik) dan **kemiripan layout** "
        f"(bobot pusat {SIMILARITY_WEIGHTS['center']}, urutan {SIMILARITY_WEIGHTS['order']}, "
        f"wilayah {SIMILARITY_WEIGHTS['region']}, ukuran {SIMILARITY_WEIGHTS['size']}). "
        "Halaman dengan kurang dari 2 unit teks/tabel ditandai UNMEASURED karena kemiripan "
        "layout tidak bermakna untuk halaman yang isinya hampir seluruhnya gambar.",
        "",
        "| Arketipe | Halaman | Verbatim 100% | Rerata kemiripan | PASS / WARN / FAIL |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for archetype, group in sorted(by_archetype.items(), key=lambda item: -len(item[1])):
        verbatim_ok = sum(1 for page in group if page["verbatim"]["score"] == 1.0)
        sims = [page["similarity"]["similarity"] for page in group if page["similarity"]]
        mean_sim = f"{sum(sims) / len(sims):.3f}" if sims else "—"
        counts = Counter(page["verdict"] for page in group)
        lines.append(
            f"| {archetype} | {len(group)} | {verbatim_ok} | {mean_sim} "
            f"| {counts['PASS']} / {counts['WARN']} / {counts['FAIL']} |"
        )
    lines.extend([
        "",
        f"Total {summary['totals']['pages']} halaman · "
        f"{summary['totals']['verbatim_fail']} verbatim tidak utuh · "
        f"{summary['totals']['fallback']} fallback template · "
        f"{summary['totals']['poster_selected']} poster menggantikan template arketipe "
        f"({summary['totals']['poster_images']} aset gambar sumber) · "
        f"PASS {summary['totals']['passed']} / WARN {summary['totals']['warn']} / "
        f"FAIL {summary['totals']['fail']} / UNMEASURED {summary['totals']['unmeasured']}.",
        "",
        "## Skor terendah",
        "",
        "| Dokumen | Hlm | Arketipe | Template | Verbatim | Kemiripan | Verdict |",
        "| :--- | ---: | :--- | :--- | ---: | ---: | :--- |",
    ])
    low = sorted([page for page in pages if page["similarity"]],
                 key=lambda page: page["similarity"]["similarity"])[:25]
    for page in low:
        lines.append(
            f"| {page['slug'][:38]} | {page['page']} | {page['archetype']} "
            f"| {page['template']} | {page['verbatim']['score']} "
            f"| {page['similarity']['similarity']} | {page['verdict']} |"
        )
    (common.REPORT_DIR / "similarity.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Render template arketipe + skor kemiripan")
    parser.add_argument("--only", default=None, help="Substring slug yang diproses")
    parser.add_argument("--no-measure", action="store_true",
                        help="Lewati pengukuran DOM (tanpa Chromium)")
    args = parser.parse_args()

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=jinja2.select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["normalize"] = normalize_text

    documents = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"].lower():
            continue
        document = build_document(meta, env)
        if document is None:
            print(f"⚠️  {meta['slug']}: layout/geometri belum siap, dilewati")
            continue
        documents.append(document)
        verbatim_fail = sum(1 for page in document["pages"]
                            if page["verbatim"]["score"] < 1.0)
        fallback = sum(1 for page in document["pages"] if page["template_fallback"])
        print(f"{meta['slug'][:48]:48s} hlm={len(document['pages']):3d} "
              f"verbatim_gagal={verbatim_fail:2d} fallback={fallback:2d}")

    if not documents:
        print("⚠️  tidak ada dokumen yang dirender")
        return 1

    measured = False
    if not args.no_measure:
        paths = [common.PROJECT / page["path"]
                 for document in documents for page in document["pages"]]
        measurements = measure_files(paths)
        if not measurements:
            print("⚠️  Playwright/Chromium tidak tersedia; skor kemiripan dilewati")
        else:
            measured = True
            for document in documents:
                for page in document["pages"]:
                    page["rendered"] = measurements.get(str(common.PROJECT / page["path"]), {})

            candidates = []
            for document in documents:
                for page in document["pages"]:
                    if len(page["source"]) < 2 or page["verbatim"]["score"] < 1.0:
                        continue
                    similarity = similarity_report(page["source"], page["rendered"])
                    if similarity["similarity"] < WARN_SIMILARITY:
                        candidates.append((page, similarity))
            poster_paths = [common.PROJECT / page["poster"]["path"] for page, _ in candidates]
            poster_measurements = measure_files(poster_paths) if poster_paths else {}
            selected = 0
            for page, semantic_similarity in candidates:
                rendered = poster_measurements.get(str(common.PROJECT / page["poster"]["path"]))
                if not rendered or page["poster"]["verbatim"]["score"] < 1.0:
                    continue
                poster_similarity = similarity_report(page["source"], rendered)
                if poster_similarity["similarity"] <= semantic_similarity["similarity"]:
                    continue
                page["semantic_template"] = page["template"]
                page["template"] = "poster.html.j2"
                page["path"] = page["poster"]["path"]
                page["verbatim"] = page["poster"]["verbatim"]
                page["rendered"] = rendered
                page["poster_selected"] = True
                assets_dir = common.PROJECT / "storage" / "render" / page["slug"] / "assets"
                page_png = DIFF_DIR / page["slug"] / f"p{page['page']:03d}.png"
                images = generate_poster_images(page["slug"], page["page"],
                                                page["poster_geometry"], assets_dir, page_png)
                if images:
                    context = page["poster_context"]
                    context["poster_images"] = images
                    poster_file = common.PROJECT / page["poster"]["path"]
                    poster_html = env.get_template("poster.html.j2").render(**context)
                    poster_file.write_text(poster_html, encoding="utf-8")
                    report = verbatim_report(expected_units(page["poster_geometry"]),
                                             parsed_units(poster_html))
                    if report["score"] == 1.0:
                        page["verbatim"] = report
                        page["poster"]["verbatim"] = report
                        page["poster_images"] = len(images)
                    else:
                        context["poster_images"] = []
                        poster_html = env.get_template("poster.html.j2").render(**context)
                        poster_file.write_text(poster_html, encoding="utf-8")
                selected += 1
            print(f"   poster dipilih untuk {selected} dari {len(candidates)} kandidat FAIL")

    summary = write_report(documents, measured)
    totals = summary["totals"]
    print(f"\n✅ {len(documents)} dokumen -> {RENDER_DIR}")
    print(f"   {totals['pages']} halaman · verbatim gagal {totals['verbatim_fail']} · "
          f"fallback {totals['fallback']}")
    print(f"   PASS {totals['passed']} / WARN {totals['warn']} / FAIL {totals['fail']} "
          f"/ UNMEASURED {totals['unmeasured']}")
    print(f"   laporan: {common.REPORT_DIR / 'similarity.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
