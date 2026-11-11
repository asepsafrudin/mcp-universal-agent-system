#!/usr/bin/env python3
"""L2 — Inventaris elemen & arketipe halaman (deterministik, tanpa model).

Untuk setiap halaman PDF/PDF-turunan:
- `page_archetype`: COVER, OUTLINE, SECTION_DIVIDER, CHART_AND_LIST, CHART,
  TABLE_DENSE, CONTENT_DENSE, SPARSE, CLOSING.
- klasifikasi gambar: `background`, `embedded_scan`, `figure`, `figure_kecil`, `icon`.
- `paired_elements`: pasangan gambar tempelan (embedded_scan/figure) ↔ blok callout
  terdekat (kanan/kiri/bawah) berdasarkan bbox geometri.

Keluaran: storage/elements/<slug>.json + storage/reports/elements.{json,md}
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import common
import detect_callouts
import detect_dashboard_tables

# Ambang arketipe
DIVIDER_MAX_CHARS = 140
DIVIDER_MAX_WORDS = 15
COVER_MAX_CHARS = 600
OUTLINE_MAX_CHARS = 900
DENSE_MIN_CHARS = 300
CHART_MIN_DRAWINGS = 60
TABLE_MIN_ROWS = 8

# Ambang gambar (fraksi luas halaman)
BG_AREA_RATIO = 0.60
ICON_AREA_RATIO = 0.01
SCAN_MIN_AREA = 0.04
SCAN_MAX_AREA = 0.60
SCAN_ASPECT = (0.55, 0.90)  # potret dokumen
CALLOW_GAP_X = 0.08
CALLOW_GAP_Y = 0.06

LIST_LINE_RE = re.compile(r"^\s*(\d{1,2})\.\s+\S")
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
OUTLINE_WORDS = ("OUTLINE", "DAFTAR ISI", "AGENDA", "SUSUNAN ACARA")


def list_runs(text: str) -> int:
    runs = 0
    expected = 1
    active = False
    for line in text.splitlines():
        match = LIST_LINE_RE.match(line)
        if match:
            number = int(match.group(1))
            if number == expected:
                active = True
                expected += 1
            elif number == 1:
                if active:
                    runs += 1
                active, expected = True, 2
            else:
                if active:
                    runs += 1
                active, expected = False, 1
        else:
            if active:
                runs += 1
            active, expected = False, 1
    if active:
        runs += 1
    return runs


def table_rows(text: str) -> int:
    return sum(1 for line in text.splitlines() if TABLE_ROW_RE.match(line))


TEMPLATE_MIN_PAGES = 3
TEMPLATE_PAGE_FRACTION = 0.30


def recurring_signatures(pages_with: dict[tuple[int, int], int], total_pages: int) -> set[tuple[int, int]]:
    """Ukuran gambar yang muncul di banyak halaman = templat/latar, bukan tempelan."""
    threshold = max(TEMPLATE_MIN_PAGES, int(total_pages * TEMPLATE_PAGE_FRACTION))
    return {sig for sig, count in pages_with.items() if count >= threshold}


def classify_image(area_ratio: float, aspect: float) -> str:
    if area_ratio >= BG_AREA_RATIO:
        return "background"
    if area_ratio < ICON_AREA_RATIO:
        return "icon"
    if SCAN_MIN_AREA <= area_ratio <= SCAN_MAX_AREA and SCAN_ASPECT[0] <= aspect <= SCAN_ASPECT[1]:
        return "embedded_scan"
    if area_ratio < 0.04:
        return "figure_kecil"
    return "figure"


def classify_page(metrics: dict) -> str:
    text = metrics["text"]
    upper = text.upper()
    chars = metrics["text_chars"]
    words = metrics["words"]
    if "TERIMA KASIH" in upper and chars < 400:
        return "CLOSING"
    if metrics["page"] == 1 and chars < COVER_MAX_CHARS:
        return "COVER"
    if any(word in upper for word in OUTLINE_WORDS) and chars < OUTLINE_MAX_CHARS:
        return "OUTLINE"
    if chars < DIVIDER_MAX_CHARS and words <= DIVIDER_MAX_WORDS:
        return "SECTION_DIVIDER"
    if metrics["drawings"] >= CHART_MIN_DRAWINGS and metrics["list_runs"] >= 2:
        return "CHART_AND_LIST"
    if metrics["drawings"] >= CHART_MIN_DRAWINGS or metrics["figure_images"] >= 1:
        return "CHART"
    if metrics["table_rows"] >= TABLE_MIN_ROWS:
        return "TABLE_DENSE"
    if chars >= DENSE_MIN_CHARS:
        return "CONTENT_DENSE"
    return "SPARSE"


def _overlap(a: tuple, b: tuple, axis: str) -> float:
    if axis == "y":
        low, high = max(a[1], b[1]), min(a[3], b[3])
    else:
        low, high = max(a[0], b[0]), min(a[2], b[2])
    span = high - low
    if span <= 0:
        return 0.0
    base = min(a[3] - a[1], b[3] - b[1]) if axis == "y" else min(a[2] - a[0], b[2] - b[0])
    return span / base if base else 0.0


def pair_elements(images: list[dict], blocks: list[dict], page_w: float, page_h: float) -> list[dict]:
    """Pasangkan gambar tempelan dengan blok callout terdekat (kanan/kiri/bawah)."""
    pairs: list[dict] = []
    candidates = [b for b in blocks if b["chars"] >= 10]
    for image in images:
        if image["kind"] != "embedded_scan":
            continue
        if image["area_ratio"] < SCAN_MIN_AREA:
            continue
        best = None
        for block in candidates:
            ib, bb = image["bbox"], block["bbox"]
            options = []
            gap = bb[0] - ib[2]
            if gap >= 0 and gap <= CALLOW_GAP_X * page_w and _overlap(ib, bb, "y") >= 0.4:
                options.append(("kanan", gap))
            gap = ib[0] - bb[2]
            if gap >= 0 and gap <= CALLOW_GAP_X * page_w and _overlap(ib, bb, "y") >= 0.4:
                options.append(("kiri", gap))
            gap = bb[1] - ib[3]
            if gap >= 0 and gap <= CALLOW_GAP_Y * page_h and _overlap(ib, bb, "x") >= 0.3:
                options.append(("bawah", gap))
            if not options:
                continue
            side, gap = min(options, key=lambda item: item[1])
            if best is None or gap < best["gap"]:
                best = {
                    "image_bbox": [round(v, 1) for v in ib],
                    "callout_bbox": [round(v, 1) for v in bb],
                    "side": side,
                    "gap": round(gap, 1),
                    "callout_excerpt": block["text"][:120],
                }
        if best:
            pairs.append(best)
    return pairs


def analyze_pdf(meta: dict, page_texts: dict[int, str]) -> dict:
    import fitz

    src = Path(meta["converted"]["pdf"]) if meta.get("converted") else common.source_path(meta)
    if src.suffix.lower() != ".pdf" or not src.exists():
        return {"slug": meta["slug"], "pages": [], "counts": {}}

    pages: list[dict] = []
    with fitz.open(str(src)) as doc:
        total_pages = doc.page_count
        pages_with: dict[tuple[int, int], int] = {}
        for page in doc:
            seen: set[tuple[int, int]] = set()
            for info in page.get_image_info():
                bbox = info["bbox"]
                sig = (round(bbox[2] - bbox[0]), round(bbox[3] - bbox[1]))
                seen.add(sig)
            for sig in seen:
                pages_with[sig] = pages_with.get(sig, 0) + 1
        templates = recurring_signatures(pages_with, total_pages)

        for idx, page in enumerate(doc, start=1):
            text = page_texts.get(idx, "")
            page_w, page_h = page.rect.width, page.rect.height
            area = page_w * page_h or 1.0

            images = []
            for info in page.get_image_info():
                bbox = info["bbox"]
                w = max(0.0, bbox[2] - bbox[0])
                h = max(0.0, bbox[3] - bbox[1])
                ratio = (w * h) / area
                aspect = (w / h) if h else 1.0
                sig = (round(w), round(h))
                kind = "template" if sig in templates else classify_image(ratio, aspect)
                images.append({"bbox": list(bbox), "area_ratio": round(ratio, 3),
                               "aspect": round(aspect, 3), "kind": kind})

            blocks = []
            for block in page.get_text("dict").get("blocks", []):
                if block.get("type") != 0:
                    continue
                block_text = "".join(
                    span.get("text", "")
                    for line in block.get("lines", [])
                    for span in line.get("spans", [])
                ).strip()
                if block_text:
                    blocks.append({"bbox": list(block["bbox"]), "chars": len(block_text),
                                   "text": re.sub(r"\s+", " ", block_text)})

            metrics = {
                "page": idx,
                "text": text,
                "text_chars": len(text.strip()),
                "words": len(text.split()),
                "drawings": len(page.get_drawings()),
                "list_runs": list_runs(text),
                "table_rows": table_rows(text),
                "figure_images": sum(1 for i in images if i["kind"] in ("embedded_scan", "figure")),
            }
            # Deteksi UI Dashboard dan Callout Merah
            dashboard_info = detect_dashboard_tables.detect_dashboard_ui(text, images, metrics["drawings"])
            red_callouts = detect_callouts.detect_page_callouts(page)

            if dashboard_info:
                archetype = "DASHBOARD_UI"
            else:
                archetype = classify_page(metrics)

            pairs = pair_elements(images, blocks, page_w, page_h)
            pages.append({
                "page": idx,
                "archetype": archetype,
                "metrics": {k: v for k, v in metrics.items() if k != "text"},
                "images": images,
                "text_blocks": len(blocks),
                "pairs": pairs,
                "red_callouts": red_callouts,
                "dashboard": dashboard_info,
            })

    archetypes: dict[str, int] = {}
    kinds: dict[str, int] = {}
    for item in pages:
        archetypes[item["archetype"]] = archetypes.get(item["archetype"], 0) + 1
        for image in item["images"]:
            kinds[image["kind"]] = kinds.get(image["kind"], 0) + 1
    counts = {
        "pages": len(pages),
        "archetypes": dict(sorted(archetypes.items())),
        "image_kinds": dict(sorted(kinds.items())),
        "pairs": sum(len(item["pairs"]) for item in pages),
        "embedded_scans": kinds.get("embedded_scan", 0),
        "templates": kinds.get("template", 0),
    }
    return {"slug": meta["slug"], "pages": pages, "counts": counts}


def main() -> int:
    parser = argparse.ArgumentParser(description="L2 inventaris elemen & arketipe halaman")
    parser.add_argument("--only", default=None)
    args = parser.parse_args()

    results = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        norm = common.NORMALIZED_DIR / f"{meta['slug']}.md"
        if not norm.exists():
            continue
        _, body = common.strip_frontmatter(norm.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        page_texts = common.page_segments(main_body)
        result = analyze_pdf(meta, page_texts)
        if result["pages"]:
            common.write_json(common.PROJECT / "storage" / "elements" / f"{meta['slug']}.json", result)
            results.append(result)

    payload = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "documents": results,
               "totals": {
                   "documents": len(results),
                   "pages": sum(r["counts"]["pages"] for r in results),
                   "pairs": sum(r["counts"]["pairs"] for r in results),
                   "embedded_scans": sum(r["counts"]["embedded_scans"] for r in results),
               }}
    common.write_json(common.REPORT_DIR / "elements.json", payload)

    lines = ["# L2 — Arketipe Halaman & Elemen", "",
             f"Dibuat: {payload['generated_at']}", "",
             f"Total {payload['totals']['pages']} halaman · {payload['totals']['pairs']} pasangan "
             f"gambar↔callout · {payload['totals']['embedded_scans']} gambar tempelan.", "",
             "| Dokumen | Halaman | Arketipe | Pasangan | Scan |", "| :--- | ---: | :--- | ---: | ---: |"]
    for result in results:
        arch = ", ".join(f"{k} {v}" for k, v in result["counts"]["archetypes"].items())
        lines.append(f"| {result['slug']} | {result['counts']['pages']} | {arch} "
                     f"| {result['counts']['pairs']} | {result['counts']['embedded_scans']} |")
    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (common.REPORT_DIR / "elements.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for result in results:
        c = result["counts"]
        print(f"{result['slug'][:50]:50s} hlm={c['pages']:3d} pairs={c['pairs']:2d} scan={c['embedded_scans']:2d} "
              f"{c['archetypes']}")
    print(f"\n✅ {len(results)} dokumen -> storage/elements/ & storage/reports/elements.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())