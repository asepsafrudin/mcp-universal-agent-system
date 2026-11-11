#!/usr/bin/env python3
"""Model tampilan halaman paparan: region, arketipe, mode urutan, dan keterkaitan.

Masukan: satu halaman `storage/geometry/<slug>.json` + fitur gambar vektor
(`spatial.drawings_features`). Keluaran: label arketipe, region judul/badan/kaki,
band baris, edge konektor, tingkat keyakinan, dan alternatif.

Semua keputusan bersifat laporan. Tidak ada teks yang diubah dan tidak ada
koreksi manual: modul ini hanya menilai bentuk tampilan.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter

import spatial

TITLE_ZONE = 0.20
FOOTER_ZONE = 0.88
TOP_TITLE_ZONE = 0.30
MIN_SCORE = 0.35
MAX_CONFIDENCE = 0.95

YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
BULLET_RE = re.compile(r"^\s*(?:[•▪◦‣\-–—]|\d{1,2}[.)])\s+")
ARROW_RE = re.compile(r"[→➔➜⇒⇨↔⇄]")
NUMERIC_RE = re.compile(r"\d")

ORDER_MODES = {
    "TABLE": "row-major-table",
    "MATRIX_2X2": "row-major",
    "CARD_GRID": "row-major",
    "RELATION_CARDS": "row-major",
    "SIDEBAR_LIST": "column-major",
    "DIAGRAM": "graph",
    "HIERARCHY": "tree",
    "PROCESS_FLOW": "flow",
    "CYCLE": "flow",
    "TIMELINE": "linear",
    "HORIZONTAL_TIMELINE": "linear-horizontal",
    "PYRAMID": "linear",
    "KPI_STAT": "row-major",
    "QUOTE": "linear",
    "LIST_BULLETS": "linear",
    "CHART_ANNOTATED": "linear",
    "STATEMENT": "linear",
    "COVER": "linear",
    "SECTION_DIVIDER": "linear",
    "OUTLINE": "linear",
    "CLOSING": "linear",
    "UNKNOWN_INFOGRAPHIC": "row-major",
    "MIXED": "ambiguous",
}

PAGE_ARCHETYPE_MAP = {
    "COVER": "COVER",
    "SECTION_DIVIDER": "SECTION_DIVIDER",
    "OUTLINE": "OUTLINE",
    "CLOSING": "CLOSING",
}


def block_text(block: dict) -> str:
    return " ".join(line.get("text", "") for line in block.get("lines") or []).strip()


def block_size(block: dict) -> float:
    sizes = [line.get("size") for line in block.get("lines") or [] if line.get("size")]
    return max(sizes) if sizes else 0.0


def median_size(blocks: list[dict]) -> float:
    sizes = [line.get("size") for block in blocks for line in block.get("lines") or []
             if line.get("size")]
    return statistics.median(sizes) if sizes else 0.0


def union_bbox(blocks: list[dict]) -> list[float] | None:
    if not blocks:
        return None
    return [
        min(block["bbox"][0] for block in blocks),
        min(block["bbox"][1] for block in blocks),
        max(block["bbox"][2] for block in blocks),
        max(block["bbox"][3] for block in blocks),
    ]


def split_regions(blocks: list[dict], width: float, height: float) -> dict:
    """Pisahkan judul, badan, dan kaki halaman berdasarkan posisi vertikal."""
    title: list[dict] = []
    footer: list[dict] = []
    body: list[dict] = []
    for block in blocks:
        y0, y1 = block["bbox"][1], block["bbox"][3]
        if y0 >= height * FOOTER_ZONE:
            footer.append(block)
        elif y1 <= height * TITLE_ZONE and (block.get("full_width")
                                            or block.get("unassigned")
                                            or block["bbox"][2] - block["bbox"][0] >= 0.5 * width):
            title.append(block)
        else:
            body.append(block)

    if not title:
        candidates = [block for block in body if block["bbox"][3] <= height * TOP_TITLE_ZONE]
        if candidates:
            median = median_size(body)
            largest = max(candidates, key=block_size)
            span = largest["bbox"][2] - largest["bbox"][0]
            size = block_size(largest)
            wide_title = span >= 0.4 * width and size >= median * 1.25
            compact_title = (span >= 0.25 * width and size >= median * 1.35
                             and len(block_text(largest).split()) <= 10
                             and largest["bbox"][3] <= height * 0.18)
            if wide_title or compact_title:
                title = [largest]
                body = [block for block in body if block is not largest]
    return {"title": title, "body": body, "footer": footer}


def _has_cycle(edges: list[dict]) -> bool:
    adjacency: dict[int, set[int]] = {}
    for edge in edges:
        adjacency.setdefault(edge["from"], set()).add(edge["to"])
        adjacency.setdefault(edge["to"], set()).add(edge["from"])
    visited: set[int] = set()

    def visit(node: int, parent: int | None) -> bool:
        visited.add(node)
        for neighbour in adjacency.get(node, set()):
            if neighbour == parent:
                continue
            if neighbour in visited or visit(neighbour, node):
                return True
        return False

    return any(node not in visited and visit(node, None) for node in adjacency)


def _band_ratio(bands: list[list[dict]]) -> float:
    multi = sum(1 for band in bands
                if len({block.get("column") for block in band if block.get("column")}) > 1)
    return multi / len(bands) if bands else 0.0


def _equal_size_ratio(bands: list[list[dict]]) -> float:
    checks = []
    for band in bands:
        if len({block.get("column") for block in band if block.get("column")}) < 2:
            continue
        sizes = [block_size(block) for block in band if block_size(block)]
        checks.append(len(set(sizes)) == 1)
    return sum(checks) / len(checks) if checks else 0.0


def _pyramid_shape(bands: list[list[dict]], width: float) -> bool:
    if len(bands) < 3:
        return False
    widths = []
    centers = []
    for band in bands:
        box = union_bbox(band)
        if not box:
            return False
        widths.append(box[2] - box[0])
        centers.append((box[0] + box[2]) / 2)
    ascending = all(right > left * 1.15 for left, right in zip(widths, widths[1:]))
    descending = all(left > right * 1.15 for left, right in zip(widths, widths[1:]))
    if not (ascending or descending):
        return False
    expected = width / 2
    return all(abs(center - expected) <= 0.12 * width for center in centers)


def _detect_horizontal_timeline(body: list[dict], width: float, height: float) -> tuple[bool, int, str]:
    """Deteksi rangkaian blok horizontal yang membentuk linimasa / kronologi waktu.

    Kriteria ketat:
    - Hanya memproses blok yang memiliki penanda kronologis eksplisit (tahun 4 digit, fase, atau UU bertahun).
    - Harus terdapat >= 3 simpul bertahun/fase yang sejajar secara vertikal (delta y <= 15% tinggi halaman).
    - Tersebar secara horizontal dari kiri ke kanan (rentang X >= 35% lebar halaman).
    """
    # Cari blok-blok yang mengandung tahun atau pola kronologis eksplisit
    year_cues = []
    for b in body:
        txt = block_text(b)
        has_yr = bool(YEAR_RE.search(txt))
        has_phase = bool(re.search(r"\b(?:tahap\s+\d+|fase\s+\d+|periode\s+\d+|milestone|uu\s+\d+/\d{4})\b", txt, re.I))
        if has_yr or has_phase:
            year_cues.append(b)

    if len(year_cues) < 3:
        return False, 0, ""

    # Sort berdasarkan sumbu x0
    sorted_x = sorted(year_cues, key=lambda b: b["bbox"][0])

    # Cari subset berjejer dengan y-center yang berdekatan
    best_chain: list[dict] = []
    for anchor in sorted_x:
        ay_mid = (anchor["bbox"][1] + anchor["bbox"][3]) / 2
        chain = [b for b in sorted_x if abs(((b["bbox"][1] + b["bbox"][3]) / 2) - ay_mid) <= 0.15 * height]
        if len(chain) > len(best_chain):
            best_chain = chain

    if len(best_chain) >= 3:
        x_min = min(b["bbox"][0] for b in best_chain)
        x_max = max(b["bbox"][2] for b in best_chain)
        x_span = x_max - x_min
        if x_span >= 0.35 * width:
            return True, len(best_chain), f"{len(best_chain)} simpul sejajar Y horizontal (span {x_span / width:.0%})"

    return False, 0, ""


def _detect_matrix_2x2_symmetric(body: list[dict], width: float, height: float) -> tuple[bool, str]:
    """Deteksi layout 4 kuadran simetris (Q1, Q2, Q3, Q4) berbasis posisi blok tanpa bergantung vektor kartu.

    Kriteria:
    - Harus ada minimal 4 blok teks non-selebar halaman.
    - Blok terdistribusi seimbang di 4 kuadran (Q1, Q2, Q3, Q4) terhadap pusat (width/2, height/2).
    - Rasio selisih jumlah antar-kuadran tidak timpang (maks <= 2 * min).
    """
    if len(body) < 4:
        return False, ""

    mid_x = width / 2
    mid_y = height / 2

    q1, q2, q3, q4 = [], [], [], []
    for b in body:
        bx_mid = (b["bbox"][0] + b["bbox"][2]) / 2
        by_mid = (b["bbox"][1] + b["bbox"][3]) / 2
        # Abaikan blok yang selebar halaman
        if b["bbox"][2] - b["bbox"][0] > 0.65 * width:
            continue
        if bx_mid < mid_x and by_mid < mid_y:
            q1.append(b)
        elif bx_mid >= mid_x and by_mid < mid_y:
            q2.append(b)
        elif bx_mid < mid_x and by_mid >= mid_y:
            q3.append(b)
        else:
            q4.append(b)

    counts = [len(q1), len(q2), len(q3), len(q4)]
    # Semua 4 kuadran harus terisi dan tidak timpang berat
    if all(c >= 1 for c in counts) and max(counts) <= 2 * min(counts):
        return True, f"4 kuadran simetris teks (Q1:{len(q1)}, Q2:{len(q2)}, Q3:{len(q3)}, Q4:{len(q4)})"

    return False, ""


def classify(page_geometry: dict, drawings: dict, page_archetype: str,
             regions: dict) -> dict:
    """Nilai beberapa arketipe dan kembalikan pemenang + alternatif."""
    width = float(page_geometry.get("width") or 1)
    height = float(page_geometry.get("height") or 1)
    body = regions["body"]
    body_ids = {block["id"] for block in body}
    blocks = page_geometry.get("blocks") or []
    tables = [block for block in blocks if block["type"] == "table"]
    images = page_geometry.get("images") or []
    lines = [line for block in body for line in block.get("lines") or []]
    median = median_size(body) or 10.0
    columns = page_geometry.get("columns") or []
    bands = spatial.band_groups(body)
    band_ratio = _band_ratio(bands)
    edges = [edge for edge in drawings.get("edges") or []
             if edge["from"] in body_ids and edge["to"] in body_ids]
    cards = drawings.get("card_groups") or []
    card_group = cards[0] if cards else None

    candidates: dict[str, dict] = {}

    def add(label: str, score: float, evidence: str) -> None:
        if score <= 0:
            return
        current = candidates.get(label)
        if current is None or score > current["score"]:
            candidates[label] = {"score": round(min(score, MAX_CONFIDENCE), 3),
                                 "evidence": evidence}

    if page_archetype in PAGE_ARCHETYPE_MAP:
        add(PAGE_ARCHETYPE_MAP[page_archetype], 0.85, f"arketipe L2 {page_archetype}")

    table_area = sum((table["bbox"][2] - table["bbox"][0]) * (table["bbox"][3] - table["bbox"][1])
                     for table in tables) / (width * height or 1)
    cells = sum(len(table.get("cells") or []) for table in tables)
    if tables:
        if table_area >= 0.30:
            add("TABLE", 0.85, f"{len(tables)} tabel, {cells} sel, luas {table_area:.0%}")
        elif cells >= 8 and table_area >= 0.18:
            add("TABLE", 0.75, f"{len(tables)} tabel, {cells} sel, luas {table_area:.0%}")
        elif cells >= 3 and table_area >= 0.12:
            add("TABLE", 0.55, f"{len(tables)} tabel, {cells} sel")
        else:
            add("TABLE", 0.30, "tabel kecil/tersebar")

    if len(columns) >= 2 and band_ratio >= 0.45 and len(bands) >= 2:
        equal = _equal_size_ratio(bands)
        score = 0.45 + 0.35 * band_ratio + 0.10 * equal
        add("RELATION_CARDS", score,
            f"{len(columns)} kolom, {band_ratio:.0%} band berpasangan, {equal:.0%} ukuran sama")

    if len(columns) >= 2 and band_ratio < 0.45:
        counts = Counter(block.get("column") for block in body if block.get("column"))
        if len(counts) >= 2:
            low_column = min(counts, key=counts.get)
            high_column = max(counts, key=counts.get)
            low_count, high_count = counts[low_column], counts[high_column]
            if low_count >= 2 and high_count >= 1.7 * low_count:
                add("SIDEBAR_LIST", 0.62,
                    f"panel kolom {low_column} ({low_count} blok) + daftar kolom "
                    f"{high_column} ({high_count} blok)")

    if card_group:
        grid = spatial.grid_shape(card_group["bboxes"], width, height)
        rows, cols = grid["rows"], grid["cols"]
        if rows >= 2 and cols >= 2:
            label = "MATRIX_2X2" if (rows == 2 and cols == 2) else "CARD_GRID"
            add(label, 0.80, f"{card_group['count']} kartu tersusun {rows}x{cols}")
        elif rows == 1 and cols >= 3:
            if ARROW_RE.search(" ".join(block_text(block) for block in body)) or edges:
                add("PROCESS_FLOW", 0.60, f"{cols} kartu sebaris dengan penanda alur")
            else:
                add("KPI_STAT", 0.58, f"{cols} kartu sebaris")
        elif cols == 1 and rows >= 3:
            add("KPI_STAT", 0.50, f"{rows} kartu bertumpuk")

    if edges:
        out_degree = Counter(edge["from"] for edge in edges)
        degree = Counter()
        for edge in edges:
            degree[edge["from"]] += 1
            degree[edge["to"]] += 1
        nodes = len(degree)
        max_out = max(out_degree.values())
        max_degree = max(degree.values())
        has_cycle = nodes >= 3 and _has_cycle(edges)
        if max_out >= 2 and nodes >= 3:
            add("HIERARCHY", 0.55 + 0.10 * min(3, max_out - 1),
                f"{len(edges)} edge, {max_out} anak pada satu simpul")
        if has_cycle and max_degree <= 3:
            add("CYCLE", 0.68, f"lingkaran {nodes} simpul")
        if nodes >= 3 and max_degree <= 2:
            add("PROCESS_FLOW", 0.45 if has_cycle else 0.60 + 0.05 * min(3, len(edges) - 1),
                f"rantai {nodes} simpul, derajat maks {max_degree}")

    if not edges and len(bands) >= 3:
        counts = [len(band) for band in bands]
        if (counts[0] == 1 and counts[-1] >= 3
                and all(right >= left for left, right in zip(counts, counts[1:]))):
            add("HIERARCHY", 0.50, "tingkatan 1→banyak tanpa konektor")

    # Evaluasi HORIZONTAL_TIMELINE (simpul horizontal linimasa)
    is_ht, ht_count, ht_ev = _detect_horizontal_timeline(body, width, height)
    if is_ht:
        add("HORIZONTAL_TIMELINE", 0.75, ht_ev)
        add("TIMELINE", 0.70, ht_ev)

    year_blocks = [block for block in body if YEAR_RE.search(block_text(block))]
    if len(year_blocks) >= 3 and len({block.get("column") for block in year_blocks
                                      if block.get("column")}) >= 2:
        # Jika bukan simpul horizontal sejajar spesifik, beri skor TIMELINE vertikal/kolom
        add("TIMELINE", 0.70, f"{len(year_blocks)} blok bertahun")

    # Evaluasi MATRIX_2X2 simetris (jika belum terdeteksi dari kartu)
    if "MATRIX_2X2" not in candidates:
        is_mat, mat_ev = _detect_matrix_2x2_symmetric(body, width, height)
        if is_mat:
            add("MATRIX_2X2", 0.72, mat_ev)

    if _pyramid_shape(bands, width):
        add("PYRAMID", 0.55, "lebar band monoton dan terpusat")

    big_blocks = [block for block in body
                  if len(block_text(block).split()) <= 6
                  and NUMERIC_RE.search(block_text(block))
                  and block_size(block) >= median * 1.35]
    if len(big_blocks) >= 3:
        add("KPI_STAT", 0.62, f"{len(big_blocks)} blok angka besar")

    bullet_lines = sum(1 for line in lines if BULLET_RE.match(line.get("text", "")))
    if bullet_lines >= 4:
        add("LIST_BULLETS", 0.55, f"{bullet_lines} baris berbutir/nomor")

    if body and len(body) <= 2:
        widest = max(body, key=lambda block: block["bbox"][2] - block["bbox"][0])
        others = [block for block in body if block is not widest]
        baseline = median_size(others) if others else 0.0
        size = block_size(widest)
        if (widest["bbox"][2] - widest["bbox"][0] >= 0.45 * width
                and size >= 14 and (not baseline or size >= baseline * 1.2)):
            add("QUOTE", 0.55, "satu blok besar selebar halaman")

    figure_images = sum(1 for image in images
                        if (image.get("kind") or "") in ("figure", "embedded_scan", "figure_kecil"))
    if not tables and len(body) <= 6 and (figure_images >= 3 or drawings.get("segment_count", 0) >= 20):
        add("CHART_ANNOTATED", 0.55,
            f"{figure_images} gambar, {drawings.get('segment_count', 0)} segmen")

    if (not tables and not card_group and len(body) <= 10
            and drawings.get("segment_count", 0) >= 45):
        add("DIAGRAM", 0.58,
            f"{drawings.get('segment_count', 0)} segmen tanpa tabel/kartu")

    if body and len(body) <= 2 and max(block_size(block) for block in body) >= 18:
        add("STATEMENT", 0.52, "≤2 blok teks besar")
    if (not tables and not columns and len(body) <= 5 and median >= 16
            and drawings.get("segment_count", 0) == 0):
        add("STATEMENT", 0.50, "teks besar tanpa kolom/tabel/garis")

    joined = " ".join(block_text(block) for block in body).upper()
    if "SIKLUS" in joined or "CYCLE" in joined:
        add("CYCLE", 0.55, "kata kunci siklus")
    if "PIRAMIDA" in joined:
        add("PYRAMID", 0.50, "kata kunci piramida")
    if ARROW_RE.search(joined):
        add("PROCESS_FLOW", 0.50, "glif panah pada teks")

    if not body and page_archetype not in PAGE_ARCHETYPE_MAP:
        add("STATEMENT", 0.45, "tanpa blok badan")

    # Pelindung UNKNOWN_INFOGRAPHIC: halaman dengan grafis / gambar banyak dan teks terpecah tanpa pola baku
    seg_cnt = int(drawings.get("segment_count") or 0)
    if not tables and (seg_cnt >= 25 or figure_images >= 2) and len(body) >= 4:
        add("UNKNOWN_INFOGRAPHIC", 0.52, f"halaman infografis non-standar ({seg_cnt} segmen, {figure_images} figur, {len(body)} blok)")

    ranked = sorted(candidates.items(), key=lambda item: (-item[1]["score"], item[0]))
    if not ranked or ranked[0][1]["score"] < MIN_SCORE:
        label, info = "MIXED", {"score": 0.40, "evidence": "tidak ada aturan kuat"}
        ranked = [(label, info)] + [item for item in ranked if item[0] != label]
    else:
        label, info = ranked[0]

    alternatives = [
        {"archetype": name, "score": value["score"], "evidence": value["evidence"]}
        for name, value in ranked[1:4] if value["score"] >= 0.30
    ]

    regions_out = []
    for role, key, archetype in (("title", "title", "TITLE"),
                                 ("body", "body", label),
                                 ("footer", "footer", "FOOTER")):
        group = regions[key]
        if not group:
            continue
        regions_out.append({
            "role": role,
            "archetype": archetype,
            "block_ids": [block["id"] for block in group],
            "bbox": [round(value, 1) for value in union_bbox(group)],
        })

    return {
        "archetype": label,
        "confidence": info["score"],
        "evidence": info["evidence"],
        "alternatives": alternatives,
        "order_mode": ORDER_MODES.get(label, "ambiguous"),
        "regions": regions_out,
        "bands": [[block["id"] for block in band] for band in bands],
        "edges": edges,
        "features": {
            "blocks": len(body),
            "columns": len(columns),
            "bands": len(bands),
            "multi_band_ratio": round(band_ratio, 3),
            "segments": int(drawings.get("segment_count") or 0),
            "edges": len(edges),
            "card_groups": len(cards),
            "cards": int(card_group["count"]) if card_group else 0,
            "tables": len(tables),
            "table_cells": cells,
            "table_area_ratio": round(table_area, 3),
            "images": len(images),
            "median_font": round(median, 1),
            "year_blocks": len(year_blocks),
            "bullet_lines": bullet_lines,
        },
        "notes": [
            note for note in (
                "tanpa konektor" if not edges else "",
                "confidence rendah" if info["score"] < 0.5 else "",
                "badan tanpa blok" if not body else "",
            ) if note
        ],
    }


def page_layout(page_geometry: dict, drawings: dict, page_archetype: str = "") -> dict:
    width = float(page_geometry.get("width") or 1)
    height = float(page_geometry.get("height") or 1)
    text_blocks = [block for block in page_geometry.get("blocks") or []
                   if block["type"] == "text"]
    regions = split_regions(text_blocks, width, height)
    result = classify(page_geometry, drawings, page_archetype, regions)
    result["page"] = page_geometry.get("page")
    result["width"] = round(width, 1)
    result["height"] = round(height, 1)
    return result
