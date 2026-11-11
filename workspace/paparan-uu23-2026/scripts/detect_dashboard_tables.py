#!/usr/bin/env python3
"""Deteksi tabel antarmuka pengguna dashboard aplikasi (Subtask 295-C).

Mendeteksi tangkapan layar sistem aplikasi/dashboard (SIPD, SDPDN, SPSE, dll.)
berdasarkan keberadaan kata kunci UI sistem, grid rapat, dan pola tabel visual.
"""

from __future__ import annotations

import re
from typing import Any

UI_KEYWORDS = [
    "sipd", "sdpdn", "spse", "lpse", "satu data", "e-budgeting",
    "dashboard", "kemendagri.go.id", "kemenkeu.go.id", "simda",
    "apbd", "sub rincian objek", "pagu indikatif", "realisasi anggaran"
]


def detect_dashboard_ui(page_text: str, images: list[dict], drawings_count: int = 0) -> dict | None:
    """Deteksi apakah halaman merupakan tampilan tangkapan layar antarmuka dashboard aplikasi."""
    text_lower = page_text.lower()
    keyword_hits = [kw for kw in UI_KEYWORDS if kw in text_lower]

    # Halaman memiliki gambar yang dominan atau beberapa gambar potongan UI
    has_large_image = any(img.get("area_ratio", 0) >= 0.20 for img in images)
    image_count = len(images)

    # Kondisi pemicu:
    # 1. Terdapat kata kunci sistem aplikasi spesifik (SIPD, SDPDN, SPSE, dll.)
    # 2. Atau kombinasi kata kunci anggaran/dashboard + gambar besar
    is_ui = False
    ui_kind = "GENERIC_DASHBOARD"
    confidence = 0.0

    if any(kw in keyword_hits for kw in ("sipd", "sdpdn", "spse", "lpse", "simda")):
        is_ui = True
        ui_kind = "GOVERNMENT_APP_UI"
        confidence = 0.90
    elif len(keyword_hits) >= 2 and (has_large_image or image_count >= 1):
        is_ui = True
        ui_kind = "DASHBOARD_TABLE"
        confidence = 0.80
    elif "dashboard" in keyword_hits and drawings_count >= 30:
        is_ui = True
        ui_kind = "CHART_DASHBOARD"
        confidence = 0.75

    if not is_ui:
        return None

    # Cari kandidat bounding box tabel/kontainer dari gambar terbesar
    target_bbox = None
    if images:
        largest_img = max(images, key=lambda img: img.get("area_ratio", 0))
        target_bbox = largest_img.get("bbox")

    return {
        "is_dashboard": True,
        "ui_kind": ui_kind,
        "confidence": confidence,
        "keywords_found": keyword_hits,
        "target_bbox": target_bbox,
    }
