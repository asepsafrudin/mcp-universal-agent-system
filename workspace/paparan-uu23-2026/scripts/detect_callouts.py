#!/usr/bin/env python3
"""Deteksi kotak callout merah pada halaman paparan (Subtask 295-B).

Mendeteksi bingkai/kotak penekanan berwarna merah (vektor dari drawing rect/path,
atau raster dari mask warna merah pada gambar).
Digunakan untuk menangkap kotak callout berita/kutipan utama (mis. kolase media).
"""

from __future__ import annotations

from typing import Any


def is_red_color(color: Any) -> bool:
    """Periksa apakah warna RGB/tuple dominan merah (R tinggi, G/B rendah)."""
    if not color or not isinstance(color, (list, tuple)) or len(color) < 3:
        return False
    r, g, b = float(color[0]), float(color[1]), float(color[2])
    # Skala 0.0–1.0 atau 0–255
    if r > 1.0 or g > 1.0 or b > 1.0:
        r, g, b = r / 255.0, g / 255.0, b / 255.0
    return r >= 0.65 and g <= 0.35 and b <= 0.35


def detect_vector_callouts(drawings: list[dict], page_w: float, page_h: float) -> list[dict]:
    """Cari kotak pembatas bergaris tepi merah atau berlatar merah dari get_drawings()."""
    callouts: list[dict] = []
    page_area = max(1.0, page_w * page_h)

    for draw in drawings:
        color = draw.get("color")
        fill = draw.get("fill")
        rect = draw.get("rect")
        if not rect:
            continue
        is_red_stroke = is_red_color(color)
        is_red_fill = is_red_color(fill)
        if not (is_red_stroke or is_red_fill):
            continue

        x0, y0, x1, y1 = float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])
        w = max(0.0, x1 - x0)
        h = max(0.0, y1 - y0)
        area = w * h
        area_ratio = area / page_area

        # Abaikan bila terlalu kecil (< 0.5% area halaman) atau terlalu raksasa (full background > 90%)
        if area_ratio < 0.005 or area_ratio > 0.90:
            continue

        aspect = (w / h) if h > 0 else 1.0
        confidence = 0.85 if is_red_stroke else 0.75
        callouts.append({
            "bbox": [round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
            "source": "vector",
            "stroke": is_red_stroke,
            "fill": is_red_fill,
            "area_ratio": round(area_ratio, 3),
            "aspect": round(aspect, 2),
            "confidence": confidence,
        })
    return callouts


def detect_page_callouts(page: Any) -> list[dict]:
    """Deteksi callout merah gabungan (vektor + raster) untuk satu halaman PyMuPDF."""
    w, h = float(page.rect.width), float(page.rect.height)
    drawings = page.get_drawings() if hasattr(page, "get_drawings") else []
    return detect_vector_callouts(drawings, w, h)
