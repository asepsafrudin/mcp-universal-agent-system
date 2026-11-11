#!/usr/bin/env python3
"""Isi celah ekstraksi dengan OCR RunPod untuk halaman/slide tanpa layer teks.

Sumber celah diambil dari storage/reports/fidelity.json. Hasil disimpan sebagai
sidecar storage/ocr/<slug>.json dan dilampirkan ke <slug>.md pada bagian
"Lampiran OCR" yang eksplisit ditandai belum diverifikasi manusia.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import common

APPENDIX_MARKER = common.APPENDIX_OCR_MARKER
PAGES_DIR = common.PROJECT / "storage" / "ocr" / "pages"
OCR_DIR = common.PROJECT / "storage" / "ocr"
RENDER_DIR = common.PROJECT / "storage" / "ocr" / "_render"
MCP_ROOT = common.ROOT / "core" / "mcp-unified"
MIN_OCR_CHARS = 10


def ocr_runner():
    if str(MCP_ROOT) not in sys.path:
        sys.path.insert(0, str(MCP_ROOT))
    from integrations.runpod.tools import runpod_ocr_process

    return runpod_ocr_process, os.getenv("RUNPOD_OCR_ENDPOINT_ID")


def render_pdf_page(source: Path, page: int, target: Path, dpi: int) -> Path:
    import fitz

    target.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open(str(source)) as doc:
        pix = doc[page - 1].get_pixmap(dpi=dpi)
        pix.save(str(target))
    return target


def render_pdf_region(source: Path, page: int, bbox: list[float], target: Path, dpi: int) -> Path:
    """Render hanya region/potongan bbox tertentu pada halaman PDF."""
    import fitz

    target.parent.mkdir(parents=True, exist_ok=True)
    with fitz.open(str(source)) as doc:
        clip_rect = fitz.Rect(bbox[0], bbox[1], bbox[2], bbox[3])
        pix = doc[page - 1].get_pixmap(dpi=dpi, clip=clip_rect)
        pix.save(str(target))
    return target


def pptx_to_pdf(source: Path) -> Path:
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "soffice",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(RENDER_DIR),
            str(source),
        ],
        check=True,
        capture_output=True,
        timeout=300,
    )
    return RENDER_DIR / (source.stem + ".pdf")


def extract_text(payload: dict) -> str:
    data = payload.get("data")
    if isinstance(data, dict):
        text = data.get("raw_text") or ""
        if not text and isinstance(data.get("data"), dict):
            text = data["data"].get("raw_text") or ""
        return (text or "").strip()
    return ""


async def ocr_image(runner, endpoint: str | None, image_path: Path) -> dict:
    fn = runner
    payload = await fn(
        image_base64=base64.b64encode(image_path.read_bytes()).decode("utf-8"),
        endpoint_id=endpoint,
        save_to_memory=False,
    )
    text = extract_text(payload)
    return {
        "success": bool(payload.get("success")) and len(text) >= MIN_OCR_CHARS,
        "chars": len(text),
        "text": text,
        "job_id": payload.get("job_id"),
        "error": payload.get("error"),
    }


async def process_document(meta: dict, gaps: dict, runner, endpoint, dpi: int, force: bool) -> dict:
    slug = meta["slug"]
    sidecar_path = OCR_DIR / f"{slug}.json"
    sidecar = common.read_json(sidecar_path) if sidecar_path.exists() else {}
    sidecar.setdefault("slug", slug)
    sidecar.setdefault("generated_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
    sidecar.setdefault("engine", "runpod_ocr")
    sidecar.setdefault("pdf_pages", {})
    sidecar.setdefault("slides", {})

    source = common.source_path(meta)
    pdf_pages = gaps.get("image_only_pages", [])
    thin_slides = gaps.get("thin_slides", [])

    for page in pdf_pages:
        key = str(page)
        if key in sidecar["pdf_pages"] and not force:
            continue
        image = PAGES_DIR / f"{slug}-p{page:02d}.png"
        try:
            render_pdf_page(source, page, image, dpi)
            result = await ocr_image(runner, endpoint, image)
        except Exception as exc:  # noqa: BLE001
            result = {"success": False, "chars": 0, "text": "", "error": f"{type(exc).__name__}: {exc}"}
        sidecar["pdf_pages"][key] = result
        print(f"    p{page:02d}: {result['chars']} char{' (gagal)' if not result['success'] else ''}")

    if thin_slides:
        converted = None
        for slide in thin_slides:
            key = str(slide)
            if key in sidecar["slides"] and not force:
                continue
            try:
                if converted is None:
                    converted = pptx_to_pdf(source)
                image = PAGES_DIR / f"{slug}-s{slide:02d}.png"
                render_pdf_page(converted, slide, image, dpi)
                result = await ocr_image(runner, endpoint, image)
            except Exception as exc:  # noqa: BLE001
                result = {"success": False, "chars": 0, "text": "", "error": f"{type(exc).__name__}: {exc}"}
            sidecar["slides"][key] = result
            print(f"    s{slide:02d}: {result['chars']} char{' (gagal)' if not result['success'] else ''}")

    common.write_json(sidecar_path, sidecar)
    return sidecar


def select_regions_for_document(slug: str) -> list[dict]:
    """Pilih region target OCR berdasarkan bukti visual (Subtask 295-A):
    
    1. kind == embedded_scan
    2. rasio_area_gambar >= 0.15 DAN cakupan_token < 0.70
    3. ada bingkai merah (red callout) terdeteksi
    4. arketipe == DASHBOARD_UI
    """
    regions_to_ocr: list[dict] = []
    elem_path = common.ELEMENTS_DIR / f"{slug}.json"
    if not elem_path.exists():
        return regions_to_ocr

    elem_data = common.read_json(elem_path)
    fidelity_path = common.REPORT_DIR / "fidelity.json"
    weak_ratios: dict[int, float] = {}
    if fidelity_path.exists():
        f_data = common.read_json(fidelity_path)
        for doc in f_data.get("documents") or []:
            if doc.get("slug") == slug:
                for wp in (doc.get("coverage") or {}).get("weak_pages") or []:
                    weak_ratios[int(wp.get("page") or 0)] = float(wp.get("ratio") or 0.0)

    for p_info in elem_data.get("pages") or []:
        page_num = int(p_info.get("page") or 0)
        arch = p_info.get("archetype")
        images = p_info.get("images") or []
        red_callouts = p_info.get("red_callouts") or []
        dashboard = p_info.get("dashboard") or {}
        token_ratio = weak_ratios.get(page_num, 1.0)

        # 1. embedded_scan
        for img in images:
            if img.get("kind") == "embedded_scan":
                regions_to_ocr.append({
                    "page": page_num,
                    "bbox": img.get("bbox"),
                    "trigger_reason": "embedded_scan",
                    "content_type": "text",
                })

        # 2. Gambar besar (>=0.15) dengan cakupan token lemah (<0.70)
        for img in images:
            if img.get("area_ratio", 0) >= 0.15 and token_ratio < 0.70 and img.get("kind") not in ("template", "background"):
                regions_to_ocr.append({
                    "page": page_num,
                    "bbox": img.get("bbox"),
                    "trigger_reason": f"large_image_weak_token (area={img.get('area_ratio')}, token_ratio={token_ratio})",
                    "content_type": "text",
                })

        # 3. Callout merah
        for c in red_callouts:
            regions_to_ocr.append({
                "page": page_num,
                "bbox": c.get("bbox"),
                "trigger_reason": f"red_callout ({c.get('source')})",
                "content_type": "text",
            })

        # 4. DASHBOARD_UI
        if arch == "DASHBOARD_UI" and dashboard.get("target_bbox"):
            regions_to_ocr.append({
                "page": page_num,
                "bbox": dashboard.get("target_bbox"),
                "trigger_reason": f"dashboard_ui ({dashboard.get('ui_kind')})",
                "content_type": "table_markdown",
            })

    return regions_to_ocr


async def process_regions(meta: dict, runner, endpoint, dpi: int, force: bool) -> dict:
    """Proses OCR selektif per region dengan cache dan provenance (Subtask 295-A/D)."""
    import hashlib

    slug = meta["slug"]
    source = common.source_path(meta)
    regions_def = select_regions_for_document(slug)
    out_dir = common.OCR_REGIONS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = common.OCR_CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)

    out_file = out_dir / f"{slug}.json"
    results = []

    for idx, reg in enumerate(regions_def, start=1):
        page = reg["page"]
        bbox = reg["bbox"]
        if not bbox or len(bbox) != 4:
            continue
        crop_path = PAGES_DIR / f"{slug}-p{page:02d}-reg{idx}.png"
        try:
            render_pdf_region(source, page, bbox, crop_path, dpi)
            img_bytes = crop_path.read_bytes()
            img_sha256 = hashlib.sha256(img_bytes).hexdigest()
            cache_file = cache_dir / f"{img_sha256}.json"

            if cache_file.exists() and not force:
                entry = common.read_json(cache_file)
                entry["cached"] = True
            else:
                ocr_res = await ocr_image(runner, endpoint, crop_path)
                entry = {
                    "page": page,
                    "bbox": bbox,
                    "text": ocr_res.get("text") or "",
                    "chars": ocr_res.get("chars") or 0,
                    "engine": "runpod_ocr",
                    "confidence": 0.85 if ocr_res.get("success") else 0.0,
                    "trigger_reason": reg["trigger_reason"],
                    "content_type": reg["content_type"],
                    "page_image_sha256": img_sha256,
                    "reviewed_by_human": False,
                    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "cached": False,
                }
                common.write_json(cache_file, entry)
            results.append(entry)
        except Exception as exc:
            results.append({
                "page": page,
                "bbox": bbox,
                "text": "",
                "error": str(exc),
                "engine": "runpod_ocr",
                "trigger_reason": reg["trigger_reason"],
                "reviewed_by_human": False,
            })

    output_payload = {
        "slug": slug,
        "total_regions": len(results),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "regions": results,
    }
    common.write_json(out_file, output_payload)
    return output_payload


def build_appendix(meta: dict, sidecar: dict) -> str:
    lines = [
        APPENDIX_MARKER.strip(),
        "",
        "> Sumber: OCR RunPod atas halaman/slide tanpa layer teks. Teks **belum diverifikasi manusia**",
        "> dan tidak setara dengan hasil ekstraksi verbatim.",
        "",
    ]
    for key, entry in sorted(sidecar.get("pdf_pages", {}).items(), key=lambda kv: int(kv[0])):
        status = "berhasil" if entry.get("success") else "gagal/kosong"
        lines += [f"### Halaman {key} (OCR — {status}, {entry.get('chars', 0)} karakter)", "", "```text"]
        lines.append(entry.get("text") or f"*[OCR {status}: {entry.get('error') or 'tanpa teks'}]")
        lines += ["```", ""]
    for key, entry in sorted(sidecar.get("slides", {}).items(), key=lambda kv: int(kv[0])):
        status = "berhasil" if entry.get("success") else "gagal/kosong"
        lines += [f"### Slide {key} (OCR — {status}, {entry.get('chars', 0)} karakter)", "", "```text"]
        lines.append(entry.get("text") or f"*[OCR {status}: {entry.get('error') or 'tanpa teks'}]")
        lines += ["```", ""]
    return "\n".join(lines)


def summary(sidecar: dict) -> dict:
    def tally(bucket: dict) -> dict:
        ok = sum(1 for entry in bucket.values() if entry.get("success"))
        return {"total": len(bucket), "berhasil": ok, "gagal": len(bucket) - ok}

    return {"pdf_pages": tally(sidecar.get("pdf_pages", {})), "slides": tally(sidecar.get("slides", {}))}


async def main_async(args) -> int:
    common.load_runpod_env()
    runner, endpoint = ocr_runner()

    fidelity_path = common.REPORT_DIR / "fidelity.json"
    if not fidelity_path.exists():
        print("❌ fidelity.json belum ada; jalankan fidelity_checks.py dulu")
        return 1

    if args.regions:
        print(f"🎯 Menjalankan OCR Region Selektif (Subtask 295-A/D)\n")
        reg_done = []
        cache_hits = 0
        cache_misses = 0
        total_chars = 0

        for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
            meta = common.read_json(meta_path)
            if args.only and args.only.lower() not in meta["slug"]:
                continue
            payload = await process_regions(meta, runner, endpoint, args.dpi, args.force)
            if payload.get("total_regions", 0) > 0:
                print(f"  {meta['slug']}: {payload['total_regions']} region terproses")
                reg_done.append(payload)
                for reg in payload.get("regions") or []:
                    total_chars += len(reg.get("text") or "")
                    if reg.get("cached"):
                        cache_hits += 1
                    else:
                        cache_misses += 1

        usage_report = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "documents_checked": len(reg_done),
            "total_regions": cache_hits + cache_misses,
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "total_chars_extracted": total_chars,
            "engine": "runpod_ocr",
            "estimated_cost_usd": round(cache_misses * 0.0005, 4),
        }
        usage_path = common.REPORT_DIR / "ocr-usage.json"
        common.write_json(usage_path, usage_report)
        print(f"\n✅ Selesai OCR Region: {len(reg_done)} dokumen dengan target region.")
        print(f"   Laporan penggunaan disimpan di {usage_path}")
        return 0

    targets = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        gaps = fidelity.get(meta["slug"], {})
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        sidecar_path = common.OCR_DIR / f"{meta['slug']}.json"
        has_sidecar = sidecar_path.exists() and bool(common.read_json(sidecar_path).get("pdf_pages") or common.read_json(sidecar_path).get("slides"))
        if gaps.get("image_only_pages") or gaps.get("thin_slides") or has_sidecar:
            targets.append((meta, gaps))

    if not targets:
        print("✅ Tidak ada celah OCR")
        return 0

    print(f"🔎 {len(targets)} dokumen berlubang; OCR via RunPod (dpi={args.dpi})\n")
    done = []
    for meta, gaps in targets:
        print(f"  {meta['slug']}")
        sidecar = await process_document(meta, gaps, runner, endpoint, args.dpi, args.force)
        md_path = common.EXTRACT_DIR / f"{meta['slug']}.md"
        if md_path.exists():
            common.rebuild_document(md_path, ocr_part=build_appendix(meta, sidecar))
        done.append({"slug": meta["slug"], **summary(sidecar)})

    if RENDER_DIR.exists():
        shutil.rmtree(RENDER_DIR, ignore_errors=True)

    total_ok = sum(d["pdf_pages"]["berhasil"] + d["slides"]["berhasil"] for d in done)
    total_gap = sum(d["pdf_pages"]["total"] + d["slides"]["total"] for d in done)
    print(f"\n✅ OCR {total_ok}/{total_gap} celah berhasil diisi")
    print("   Jalankan fidelity_checks.py + build_index.py untuk memperbarui verdict")
    return 0 if total_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="OCR halaman/slide tanpa layer teks atau region selektif")
    parser.add_argument("--only", default=None)
    parser.add_argument("--force", action="store_true", help="OCR ulang walau sidecar/cache sudah ada")
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--regions", action="store_true", help="Jalankan OCR region-targeted untuk callout merah, embedded scan, dan UI dashboard")
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
