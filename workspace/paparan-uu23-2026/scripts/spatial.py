#!/usr/bin/env python3
"""Model spasial halaman: blok teks, kolom, urutan baca, dan deteksi konflik.

Modul ini satu-satunya tempat logika geometri halaman. Alat review
(`build_page_diff_html.py`) dan pembangun artefak (`build_geometry.py`) memakai
modul yang sama agar tidak ada dua rekonstruksi kolom yang bisa berbeda.

Urutan ekstraksi mereplikasi aturan `pdf_vector_adapter.py`:
- blok di dalam bbox tabel dilewati (teks sel diwakili tabel),
- header/footer berjalan di zona margin dilewati pada halaman bertabel,
- elemen diurutkan menaik berdasarkan `y0` (tabel diprioritaskan bila y0 sama).

Urutan spasial adalah usulan: blok selebar halaman (atas), kolom kiri→kanan,
lalu blok selebar halaman (bawah). Selisih antara keduanya dicatat sebagai
`conflict` dan hanya dilaporkan — tidak ada koreksi otomatis di sini.
"""

from __future__ import annotations

import math
import re
from typing import Any, Iterable

FULL_WIDTH_RATIO = 0.7
MIN_COLUMN_WIDTH_RATIO = 0.15
COLUMN_OVERLAP_RATIO = 0.3
MIN_GROUP_TEXT_CHARS = 60
TABLE_BBOX_TOLERANCE = 2.0
MARGIN_ZONE_RATIO = 0.06
MARGIN_MAX_WORDS = 6
CONFLICT_MIN_SWITCHES = 3
CONFLICT_MIN_RATE = 0.3

CONNECTOR_MIN_LENGTH = 16.0
CONNECTOR_MAX_WIDTH = 2.5
CARD_MIN_AREA_RATIO = 0.004
CARD_MAX_AREA_RATIO = 0.30
CARD_MIN_SIDE = 18.0
CARD_SIZE_TOLERANCE = 6.0
EDGE_TOLERANCE = 8.0


def _round_bbox(raw: Iterable[float]) -> list[float]:
    return [round(float(value), 1) for value in raw]


def span_color(span: dict) -> str:
    return f"#{int(span.get('color') or 0) & 0xFFFFFF:06x}"


def is_red(color: str) -> bool:
    """Ambang merah untuk penanda norma (perkiraan; keputusan tetap di lapisan L3)."""
    red, green, blue = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return red > 150 and green < 90 and blue < 90


def line_typography(line: dict) -> dict:
    """Ringkas tipografi satu baris dari span dominan (terbanyak karakter)."""
    spans = [span for span in line.get("spans", []) if span.get("text")]
    if not spans:
        return {}
    main = max(spans, key=lambda span: len(span.get("text", "")))
    color = span_color(main)
    return {
        "size": round(float(main.get("size") or 0), 1),
        "bold": any(int(span.get("flags") or 0) & 16 for span in spans),
        "italic": any(int(span.get("flags") or 0) & 2 for span in spans),
        "color": color,
        "red": is_red(color),
    }


def text_block(raw: dict) -> dict | None:
    """Ubah blok PyMuPDF (`get_text("dict")`) menjadi blok teks bersih + bbox baris."""
    lines = []
    for line in raw.get("lines", []):
        text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
        if not text:
            continue
        lines.append({"bbox": _round_bbox(line["bbox"]), "text": text, **line_typography(line)})
    if not lines:
        return None
    return {
        "type": "text",
        "bbox": _round_bbox(raw["bbox"]),
        "lines": lines,
        "text": re.sub(r"\s+", " ", " ".join(line["text"] for line in lines)).strip(),
    }


def table_payload(table: Any, words: list[tuple] | None = None) -> dict:
    """Ambil bbox sel + teks verbatim dari tabel `find_tables()`.

    Jika `words` (dari `page.get_text("words")`) diberikan, klip kata per sel
    dan kelompokkan menjadi baris (`lines`) ber-bbox di dalam sel tersebut.
    """
    extracted = table.extract() or []
    cells = []
    for row_index, row in enumerate(getattr(table, "rows", []) or []):
        for col_index, bbox in enumerate(getattr(row, "cells", []) or []):
            if bbox is None:  # sel gabungan: tidak punya kotak sendiri
                continue
            text = ""
            if row_index < len(extracted) and col_index < len(extracted[row_index]):
                text = str(extracted[row_index][col_index] or "")
            round_cell_bbox = _round_bbox(bbox)

            cell_lines: list[dict] = []
            if words:
                cell_words = []
                for w in words:
                    # w: (x0, y0, x1, y1, word, block_no, line_no, word_no)
                    cx = (w[0] + w[2]) / 2.0
                    cy = (w[1] + w[3]) / 2.0
                    if (round_cell_bbox[0] - 1.0 <= cx <= round_cell_bbox[2] + 1.0
                            and round_cell_bbox[1] - 1.0 <= cy <= round_cell_bbox[3] + 1.0):
                        cell_words.append(w)
                # Kelompokkan per baris berdasarkan y (toleransi 3pt)
                if cell_words:
                    cell_words.sort(key=lambda w: (w[1], w[0]))
                    current_line: list[tuple] = []
                    for w in cell_words:
                        if not current_line:
                            current_line.append(w)
                        else:
                            # Jika selisih y0 kecil, anggap baris sama
                            if abs(w[1] - current_line[0][1]) <= 3.5:
                                current_line.append(w)
                            else:
                                current_line.sort(key=lambda item: item[0])
                                l_text = " ".join(item[4] for item in current_line)
                                l_bbox = [
                                    round(min(item[0] for item in current_line), 1),
                                    round(min(item[1] for item in current_line), 1),
                                    round(max(item[2] for item in current_line), 1),
                                    round(max(item[3] for item in current_line), 1),
                                ]
                                cell_lines.append({"bbox": l_bbox, "text": l_text})
                                current_line = [w]
                    if current_line:
                        current_line.sort(key=lambda item: item[0])
                        l_text = " ".join(item[4] for item in current_line)
                        l_bbox = [
                            round(min(item[0] for item in current_line), 1),
                            round(min(item[1] for item in current_line), 1),
                            round(max(item[2] for item in current_line), 1),
                            round(max(item[3] for item in current_line), 1),
                        ]
                        cell_lines.append({"bbox": l_bbox, "text": l_text})

            cell_dict = {
                "row": row_index,
                "col": col_index,
                "bbox": round_cell_bbox,
                "text": re.sub(r"\s+", " ", text).strip(),
            }
            if cell_lines:
                cell_dict["lines"] = cell_lines
            cells.append(cell_dict)
    header_source = extracted[0] if extracted else (
        getattr(getattr(table, "header", None), "names", None) or [])
    columns = getattr(table, "col_count", None) or (max((cell["col"] for cell in cells), default=-1) + 1)
    return {
        "rows": len(getattr(table, "rows", []) or []),
        "cols": columns,
        "header": [re.sub(r"\s+", " ", str(name or "")).strip() for name in header_source],
        "cells": cells,
    }


def _inside_any_table(bbox: list[float], table_bboxes: list[tuple]) -> bool:
    cx = (bbox[0] + bbox[2]) / 2.0
    cy = (bbox[1] + bbox[3]) / 2.0
    for table in table_bboxes:
        if ((table[0] - TABLE_BBOX_TOLERANCE) <= cx <= (table[2] + TABLE_BBOX_TOLERANCE)
                and (table[1] - TABLE_BBOX_TOLERANCE) <= cy <= (table[3] + TABLE_BBOX_TOLERANCE)):
            return True
    return False


def _is_running_margin(block: dict, page_height: float) -> bool:
    x0, y0, x1, y1 = block["bbox"]
    in_top = y1 <= page_height * MARGIN_ZONE_RATIO
    in_bottom = y0 >= page_height * (1.0 - MARGIN_ZONE_RATIO)
    if not (in_top or in_bottom):
        return False
    return len(block["text"].split()) <= MARGIN_MAX_WORDS


def column_model(blocks: list[dict], page_width: float) -> dict | None:
    """Kelompokkan blok teks menjadi kolom berdasarkan tumpang-tindih x.

    `blocks` memakai bentuk baku modul ini (`bbox` empat nilai). Hasil berisi
    indeks blok per kolom, daftar blok selebar halaman, dan posisi atas/bawah.
    """
    if not blocks or page_width <= 0:
        return None
    full = [index for index, block in enumerate(blocks)
            if block["bbox"][2] - block["bbox"][0] >= FULL_WIDTH_RATIO * page_width]
    narrow = [index for index, block in enumerate(blocks)
              if block["bbox"][2] - block["bbox"][0] < FULL_WIDTH_RATIO * page_width]
    if len(narrow) < 2:
        return None

    parent = list(range(len(narrow)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for i in range(len(narrow)):
        for j in range(i + 1, len(narrow)):
            a, b = blocks[narrow[i]]["bbox"], blocks[narrow[j]]["bbox"]
            overlap = min(a[2], b[2]) - max(a[0], b[0])
            smallest = min(a[2] - a[0], b[2] - b[0])
            if smallest > 0 and overlap > COLUMN_OVERLAP_RATIO * smallest:
                union(i, j)

    groups: dict[int, list[int]] = {}
    for position, block_index in enumerate(narrow):
        groups.setdefault(find(position), []).append(block_index)

    columns = []
    for group in groups.values():
        x0 = min(blocks[index]["bbox"][0] for index in group)
        x1 = max(blocks[index]["bbox"][2] for index in group)
        if x1 - x0 < MIN_COLUMN_WIDTH_RATIO * page_width:
            continue
        if len(group) < 2 and sum(len(blocks[index]["text"]) for index in group) < MIN_GROUP_TEXT_CHARS:
            continue
        columns.append({"x0": x0, "x1": x1,
                        "members": sorted(group, key=lambda i: (blocks[i]["bbox"][1], blocks[i]["bbox"][0]))})
    if len(columns) < 2:
        return None
    columns.sort(key=lambda column: column["x0"])
    for number, column in enumerate(columns, start=1):
        column["id"] = number

    narrow_top = min(blocks[index]["bbox"][1] for index in narrow)
    narrow_bottom = max(blocks[index]["bbox"][3] for index in narrow)
    full_top: list[int] = []
    full_bottom: list[int] = []
    for index in sorted(full, key=lambda i: blocks[i]["bbox"][1]):
        if blocks[index]["bbox"][3] <= narrow_top + 2:
            full_top.append(index)
        elif blocks[index]["bbox"][1] >= narrow_bottom - 2:
            full_bottom.append(index)
        else:
            full_top.append(index)

    column_of = {index: column["id"] for column in columns for index in column["members"]}
    return {
        "columns": columns,
        "full_width": sorted(full),
        "full_top": full_top,
        "full_bottom": full_bottom,
        "column_of": column_of,
    }


def conflict_stats(blocks: list[dict], model: dict,
                   archetype: str | None = None,
                   reading_order: str | None = None) -> dict:
    """Bandingkan urutan ekstraksi (y0) dengan keanggotaan kolom.

    Jika arketipe terbukti non-linear sah (mis. HORIZONTAL_TIMELINE, MATRIX_2X2,
    RELATION_CARDS, CARD_GRID, DIAGRAM, HIERARCHY, PROCESS_FLOW, UNKNOWN_INFOGRAPHIC)
    dan urutan ekstraksi bersesuaian, `is_conflict` ditekan menjadi False.
    """
    column_of = model.get("column_of") or {}
    sequence = sorted(column_of, key=lambda index: (blocks[index]["bbox"][1], blocks[index]["bbox"][0]))
    switches = sum(1 for left, right in zip(sequence, sequence[1:])
                   if column_of[left] != column_of[right])
    rate = switches / max(1, len(sequence) - 1)
    base_conflict = switches >= CONFLICT_MIN_SWITCHES and rate >= CONFLICT_MIN_RATE

    # Penekanan bila arketipe non-linear infografis terverifikasi
    NON_LINEAR_ARCHETYPES = {
        "HORIZONTAL_TIMELINE", "MATRIX_2X2", "RELATION_CARDS",
        "CARD_GRID", "DIAGRAM", "HIERARCHY", "PROCESS_FLOW", "CYCLE",
        "UNKNOWN_INFOGRAPHIC",
    }
    is_nonlinear_infographic = (
        (archetype in NON_LINEAR_ARCHETYPES)
        or (reading_order in ("row-major", "linear-horizontal", "graph", "tree", "flow"))
    )
    is_conflict = base_conflict and not is_nonlinear_infographic

    return {
        "switches": switches,
        "rate": round(rate, 3),
        "is_conflict": is_conflict,
        "base_conflict": base_conflict,
        "archetype": archetype,
        "reading_order": reading_order,
    }


def spatial_ranks(blocks: list[dict], model: dict) -> dict[int, int]:
    """Usulan urutan baca: selebar halaman atas → kolom kiri ke kanan → bawah."""
    order: list[int] = list(sorted(model["full_top"],
                                   key=lambda index: (blocks[index]["bbox"][1], blocks[index]["bbox"][0])))
    for column in model["columns"]:
        order.extend(sorted(column["members"],
                            key=lambda index: (blocks[index]["bbox"][1], blocks[index]["bbox"][0])))
    order.extend(sorted(model["full_bottom"],
                        key=lambda index: (blocks[index]["bbox"][1], blocks[index]["bbox"][0])))
    return {block_index: rank for rank, block_index in enumerate(order, start=1)}


def page_geometry(page: Any, elements_page: dict | None = None) -> dict:
    """Bangun geometri satu halaman dari objek halaman PyMuPDF.

    `elements_page` (dari `storage/elements/<slug>.json`) menyumbang bbox gambar
    dan pasangan gambar↔callout agar klasifikasinya tidak diduplikasi di sini.
    """
    width = float(page.rect.width)
    height = float(page.rect.height)

    try:
        finder = page.find_tables()
    except Exception:  # noqa: BLE001 - halaman tanpa dukungan tabel
        finder = None
    tables = list(getattr(finder, "tables", []) or [])
    table_bboxes = [tuple(float(value) for value in table.bbox) for table in tables]

    text_blocks: list[dict] = []
    for raw in page.get_text("dict").get("blocks", []):
        if raw.get("type") != 0:
            continue
        block = text_block(raw)
        if block is None:
            continue
        if table_bboxes:
            if _inside_any_table(block["bbox"], table_bboxes):
                continue
            if _is_running_margin(block, height):
                continue
        text_blocks.append(block)

    model = column_model(text_blocks, width)
    conflict = conflict_stats(text_blocks, model) if model else {"switches": 0, "rate": 0.0,
                                                                 "is_conflict": False}
    ranks = spatial_ranks(text_blocks, model) if model else {}

    elements: list[tuple[str, float, Any]] = []
    for table in tables:
        elements.append(("table", float(table.bbox[1]), table))
    for index, block in enumerate(text_blocks):
        elements.append(("text", block["bbox"][1], index))
    elements.sort(key=lambda item: (item[1], 0 if item[0] == "table" else 1))

    page_words = None
    if hasattr(page, "get_text"):
        try:
            page_words = page.get_text("words")
        except Exception:
            page_words = None
    blocks: list[dict] = []
    for order, (kind, _y0, payload) in enumerate(elements, start=1):
        if kind == "table":
            blocks.append({
                "id": order,
                "type": "table",
                "bbox": _round_bbox(payload.bbox),
                "order": order,
                "column": None,
                "full_width": False,
                "unassigned": False,
                "order_spatial": None,
                **table_payload(payload, words=page_words),
            })
            continue
        block = text_blocks[payload]
        column = (model or {}).get("column_of", {}).get(payload)
        full_width = payload in set((model or {}).get("full_width") or [])
        blocks.append({
            "id": order,
            "type": "text",
            "bbox": block["bbox"],
            "order": order,
            "column": column,
            "full_width": full_width,
            "unassigned": column is None and not full_width,
            "order_spatial": ranks.get(payload),
            "lines": block["lines"],
        })

    images = []
    for image in (elements_page or {}).get("images") or []:
        images.append({
            "bbox": _round_bbox(image["bbox"]),
            "kind": image.get("kind"),
            "area_ratio": image.get("area_ratio"),
            "aspect": image.get("aspect"),
        })

    return {
        "page": int(page.number) + 1 if hasattr(page, "number") else None,
        "width": round(width, 1),
        "height": round(height, 1),
        "columns": [
            {"id": column["id"], "x0": round(column["x0"], 1), "x1": round(column["x1"], 1),
             "blocks": len(column["members"])}
            for column in (model or {}).get("columns", [])
        ],
        "conflict": conflict,
        "blocks": blocks,
        "images": images,
        "pairs": (elements_page or {}).get("pairs") or [],
    }


def legacy_layout(blocks: list[dict], page_width: float) -> dict | None:
    """Bentuk lama untuk tab tata letak: daftar teks per kolom.

    Dipertahankan agar alat review tetap kompatibel; sumbernya tetap `column_model`.
    """
    shaped = [{"bbox": [block["x0"], block["y0"], block["x1"], block["y1"]],
               "text": block.get("text", "")} for block in blocks]
    model = column_model(shaped, page_width)
    if not model:
        return None
    return {
        "columns": [{"x0": column["x0"],
                     "blocks": [shaped[index]["text"] for index in column["members"]]}
                    for column in model["columns"]],
        "full_top": [shaped[index]["text"] for index in model["full_top"]],
        "full_bottom": [shaped[index]["text"] for index in model["full_bottom"]],
    }


def geometry_layout(page_geometry_payload: dict) -> dict | None:
    """Ubah artefak geometri halaman menjadi bentuk `legacy_layout`.

    Hanya blok berkolom dan blok selebar halaman yang ditampilkan; blok di luar
    kolom (mis. nomor halaman) dan tabel/gambar tetap terlihat di overlay citra.
    """
    columns = page_geometry_payload.get("columns") or []
    if not columns:
        return None
    texts = {column["id"]: [] for column in columns}
    full: list[tuple[float, str]] = []
    narrow_bottom = 0.0
    for block in page_geometry_payload.get("blocks") or []:
        if block["type"] != "text":
            continue
        text = " ".join(line["text"] for line in block.get("lines") or [])
        if block.get("column"):
            texts[block["column"]].append((block["bbox"][1], text))
            narrow_bottom = max(narrow_bottom, block["bbox"][3])
        elif block.get("full_width"):
            full.append((block["bbox"][1], text))
    top = [item for item in full if item[0] < narrow_bottom - 2]
    bottom = [item for item in full if item[0] >= narrow_bottom - 2]
    return {
        "columns": [{"x0": column["x0"],
                     "blocks": [text for _y, text in sorted(texts[column["id"]])]}
                    for column in columns],
        "full_top": [text for _y, text in sorted(top)],
        "full_bottom": [text for _y, text in sorted(bottom)],
    }


def _round_point(point: Iterable[float]) -> list[float]:
    return [round(float(value), 1) for value in point]


def _bbox_inside(bbox: list[float], outer: tuple | list, tolerance: float = 0.0) -> bool:
    return (bbox[0] >= float(outer[0]) - tolerance and bbox[1] >= float(outer[1]) - tolerance
            and bbox[2] <= float(outer[2]) + tolerance and bbox[3] <= float(outer[3]) + tolerance)


def group_cards(rects: list[dict]) -> list[dict]:
    """Kelompokkan kotak berukuran hampir sama yang muncul berulang (kandidat kartu)."""
    buckets: dict[tuple[float, float], list[dict]] = {}
    for rect in rects:
        key = (round(rect["w"] / CARD_SIZE_TOLERANCE) * CARD_SIZE_TOLERANCE,
               round(rect["h"] / CARD_SIZE_TOLERANCE) * CARD_SIZE_TOLERANCE)
        buckets.setdefault(key, []).append(rect)
    groups = []
    for (width, height), items in buckets.items():
        if len(items) >= 3:
            groups.append({
                "width": round(width, 1),
                "height": round(height, 1),
                "count": len(items),
                "bboxes": [item["bbox"] for item in items[:24]],
            })
    groups.sort(key=lambda group: -group["count"])
    return groups


def drawings_features(page: Any, table_bboxes: list[tuple]) -> dict:
    """Ambil segmen garis kandidat konektor dan bentuk kartu dari `get_drawings()`.

    Bentuk memakai bbox gambar utuh (`drawing["rect"]`), bukan hanya item `re`,
    karena kartu/chevron hasil ekspor slide sering digambar sebagai kurva/garis.
    Segmen garis dan bentuk di dalam bbox tabel dibuang agar garis tabel tidak
    dianggap konektor atau kartu.
    """
    page_area = float(page.rect.width) * float(page.rect.height) or 1.0
    segments: list[dict] = []
    shapes: list[dict] = []
    seen: set[tuple] = set()
    for drawing in page.get_drawings():
        stroke_width = float(drawing.get("width") or 0)
        for item in drawing.get("items", []):
            if item[0] != "l":
                continue
            p1 = (float(item[1].x), float(item[1].y))
            p2 = (float(item[2].x), float(item[2].y))
            length = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if length < CONNECTOR_MIN_LENGTH or stroke_width > CONNECTOR_MAX_WIDTH:
                continue
            bbox = [min(p1[0], p2[0]), min(p1[1], p2[1]),
                    max(p1[0], p2[0]), max(p1[1], p2[1])]
            if any(_bbox_inside(bbox, table, 1.0) for table in table_bboxes):
                continue
            segments.append({"p1": _round_point(p1), "p2": _round_point(p2),
                             "length": round(length, 1)})

        rect = drawing.get("rect")
        if rect is None:
            continue
        x0, x1 = sorted((float(rect.x0), float(rect.x1)))
        y0, y1 = sorted((float(rect.y0), float(rect.y1)))
        width, height = x1 - x0, y1 - y0
        if width <= 0 or height <= 0 or min(width, height) < CARD_MIN_SIDE:
            continue
        bbox = [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)]
        area_ratio = (width * height) / page_area
        if not (CARD_MIN_AREA_RATIO <= area_ratio <= CARD_MAX_AREA_RATIO):
            continue
        if any(_bbox_inside(bbox, table, 1.0) for table in table_bboxes):
            continue
        key = tuple(bbox)
        if key in seen:
            continue
        seen.add(key)
        shapes.append({"bbox": bbox, "w": round(width, 1), "h": round(height, 1)})

    return {
        "segments": segments,
        "segment_count": len(segments),
        "rect_count": len(shapes),
        "shapes": shapes,
        "card_groups": group_cards(shapes),
    }


def _cluster_count(values: list[float], tolerance: float) -> int:
    count = 0
    previous = None
    for value in sorted(values):
        if previous is None or value - previous > tolerance:
            count += 1
        previous = value
    return count


def grid_shape(bboxes: list[list[float]], width: float, height: float) -> dict:
    """Perkirakan jumlah baris/kolom dari pusat kotak-kotak."""
    xs = [(bbox[0] + bbox[2]) / 2 for bbox in bboxes]
    ys = [(bbox[1] + bbox[3]) / 2 for bbox in bboxes]
    return {
        "rows": _cluster_count(ys, 0.10 * height),
        "cols": _cluster_count(xs, 0.08 * width),
    }


def _nearest_block(point: Iterable[float], blocks: list[dict], tolerance: float) -> int | None:
    x, y = float(point[0]), float(point[1])
    best, best_distance = None, tolerance
    for block in blocks:
        x0, y0, x1, y1 = block["bbox"]
        dx = 0.0 if x0 - tolerance <= x <= x1 + tolerance else min(abs(x - x0), abs(x - x1))
        dy = 0.0 if y0 - tolerance <= y <= y1 + tolerance else min(abs(y - y0), abs(y - y1))
        distance = math.hypot(dx, dy)
        if distance <= best_distance:
            best, best_distance = block["id"], distance
    return best


def attach_edges(segments: list[dict], blocks: list[dict],
                 tolerance: float = EDGE_TOLERANCE) -> list[dict]:
    """Hubungkan ujung segmen ke blok terdekat; satu pasangan = satu edge."""
    counters: dict[tuple[int, int], dict] = {}
    for segment in segments:
        left = _nearest_block(segment["p1"], blocks, tolerance)
        right = _nearest_block(segment["p2"], blocks, tolerance)
        if left is None or right is None or left == right:
            continue
        key = (min(left, right), max(left, right))
        entry = counters.setdefault(key, {"count": 0, "sample": segment})
        entry["count"] += 1
    return [
        {
            "from": left,
            "to": right,
            "segments": entry["count"],
            "directed": False,
            "evidence": "line",
            "sample": entry["sample"],
        }
        for (left, right), entry in sorted(counters.items())
    ]


def band_groups(blocks: list[dict], overlap_ratio: float = 0.5) -> list[list[dict]]:
    """Kelompokkan blok ke baris visual (band) berdasarkan tumpang-tindih vertikal."""
    ordered = sorted(blocks, key=lambda block: (block["bbox"][1], block["bbox"][0]))
    bands: list[list[dict]] = []
    for block in ordered:
        y0, y1 = block["bbox"][1], block["bbox"][3]
        if bands:
            band = bands[-1]
            top = min(item["bbox"][1] for item in band)
            bottom = max(item["bbox"][3] for item in band)
            overlap = min(bottom, y1) - max(top, y0)
            smallest = min(bottom - top, y1 - y0)
            if smallest > 0 and overlap > overlap_ratio * smallest:
                band.append(block)
                continue
        bands.append([block])
    return bands
