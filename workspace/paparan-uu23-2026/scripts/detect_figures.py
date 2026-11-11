#!/usr/bin/env python3
"""Deteksi halaman bergrafik/visual (infografis, bagan, diagram, cover).

Aturan (berbasis vektor + kepadatan teks; luas gambar tidak dipakai karena background slide
berlapis membuat rasionya menyesatkan):
- drawings >= 60  -> halaman padat vektor (bagan/diagram)
- panjang teks < 60 -> pembatas/cover
Output: storage/reports/figures.json
"""

from __future__ import annotations

import sys
from pathlib import Path

import common

TH_DRAWINGS = 60
TH_TEXT_IMAGES = 150
TH_TEXT = 60


def detect(meta: dict) -> list[dict]:
    src = Path(meta["converted"]["pdf"]) if meta.get("converted") else common.source_path(meta)
    if src.suffix.lower() != ".pdf" or not src.exists():
        return []
    import fitz

    pages: list[dict] = []
    with fitz.open(str(src)) as doc:
        for i, page in enumerate(doc, start=1):
            draws = len(page.get_drawings())
            images = len(page.get_image_info())
            text_chars = len(page.get_text("text").strip())
            reason = None
            if draws >= TH_DRAWINGS:
                reason = "bagan/diagram (padat vektor)"
            elif text_chars < TH_TEXT:
                reason = "pembatas/cover"
            if reason:
                pages.append(
                    {
                        "page": i,
                        "drawings": draws,
                        "images": images,
                        "text_chars": text_chars,
                        "reason": reason,
                        "image": f"diff/{meta['slug']}/p{i:03d}.png",
                    }
                )
    return pages


def main() -> int:
    documents = {}
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        pages = detect(meta)
        if pages:
            documents[meta["slug"]] = pages

    common.write_json(
        common.REPORT_DIR / "figures.json",
        {
            "generated_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
            "rule": {"drawings_min": TH_DRAWINGS, "text_max": TH_TEXT},
            "count": sum(len(v) for v in documents.values()),
            "documents": documents,
        },
    )
    total = sum(len(v) for v in documents.values())
    print(f"✅ {total} halaman bergrafik pada {len(documents)} dokumen -> storage/reports/figures.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())