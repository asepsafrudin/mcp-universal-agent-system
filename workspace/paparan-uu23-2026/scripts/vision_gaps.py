#!/usr/bin/env python3
"""FASE 5 — baca halaman/slide yang OCR-nya lemah dengan model vision Qwen2.5-VL.

Target diambil dari storage/reports/fidelity.json (weak_pages/weak_slides). Hasil
disimpan di storage/vision/<slug>.json dan dilampirkan ke <slug>.md pada bagian
"Lampiran Vision" yang ditandai sebagai deskripsi model, bukan teks verbatim.

Catatan model: Qwen2.5-VL 7B di endpoint RunPod memiliki context 4096 token. Citra
200 dpi (A4) memakan ~5.000 token, sehingga setiap halaman diperkecil dulu ke
--max-side (default 1200 px) sebelum dikirim.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import os
import sys
import time
from pathlib import Path

import httpx

import common

MCP_ROOT = common.ROOT / "core" / "mcp-unified"
PAGES_DIR = common.OCR_DIR / "pages"
SCALED_DIR = common.VISION_DIR / "pages"
MIN_VISION_CHARS = 200

PROMPT = (
    "Anda membaca satu halaman paparan pemerintah (slide) yang berisi diagram, bagan, "
    "atau tata letak visual, bukan teks mengalir. Lakukan empat hal: "
    "(1) tuliskan judul halaman apa adanya; "
    "(2) tuliskan seluruh teks yang terbaca secara verbatim, dipisah per blok; "
    "(3) uraikan struktur diagram: elemen, label, arah panah/hierarki, dan relasi antar elemen; "
    "(4) sebutkan angka atau data yang terlihat. "
    "Gunakan Bahasa Indonesia. Jangan menambahkan informasi yang tidak terlihat pada gambar; "
    "bila ada bagian tidak terbaca, tulis [tidak terbaca]."
)


def vision_quality(text: str) -> dict:
    cleaned = (text or "").strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    if not lines:
        return {"chars": 0, "single_word_ratio": 1.0, "weak": True}
    single = sum(1 for line in lines if len(line.split()) == 1)
    ratio = round(single / len(lines), 2)
    return {
        "chars": len(cleaned),
        "single_word_ratio": ratio,
        "weak": len(cleaned) < MIN_VISION_CHARS or ratio > 0.40,
    }


def prepare_image(source: Path, max_side: int) -> Path:
    """Perkecil citra agar token gambar tidak melampaui context model."""
    from PIL import Image

    SCALED_DIR.mkdir(parents=True, exist_ok=True)
    target = SCALED_DIR / f"{source.stem}-{max_side}px.png"
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return target
    with Image.open(source) as img:
        img = img.convert("RGB")
        ratio = min(1.0, max_side / max(img.size))
        if ratio < 1.0:
            size = (max(1, int(img.width * ratio)), max(1, int(img.height * ratio)))
            img = img.resize(size, Image.LANCZOS)
        img.save(target, "PNG", optimize=True)
    return target


def _deep_text(obj) -> str:
    parts: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ("content", "text") and isinstance(value, str):
                parts.append(value)
            else:
                parts.append(_deep_text(value))
    elif isinstance(obj, list):
        parts.extend(_deep_text(item) for item in obj)
    return "\n".join(part for part in parts if part)


def job_runner(endpoint: str, timeout: int):
    """Jalur job API /run; path OpenAI-compatible pada endpoint ini mengembalikan 502."""
    api_key = (os.getenv("RUNPOD_VLLM_API_KEY") or os.getenv("RUNPOD_API_KEY", "")).strip()
    base = f"https://api.runpod.ai/v2/{endpoint}"
    headers = {"Authorization": f"Bearer {api_key}"}

    async def call(image_path: Path, prompt: str) -> dict:
        payload = {
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": "data:image/png;base64,"
                                    + base64.b64encode(image_path.read_bytes()).decode("utf-8")
                                },
                            },
                        ],
                    }
                ],
                "sampling_params": {"temperature": 0.1, "max_tokens": 1000},
            }
        }
        async with httpx.AsyncClient(timeout=90) as client:
            submitted = await client.post(f"{base}/run", headers=headers, json=payload)
            if submitted.status_code >= 400:
                return {
                    "success": False,
                    "error": f"submit {submitted.status_code}: {submitted.text[:200]}",
                    "pages": [],
                }
            job_id = submitted.json().get("id")
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                await asyncio.sleep(5)
                status = (await client.get(f"{base}/status/{job_id}", headers=headers)).json()
                state = status.get("status")
                if state == "COMPLETED":
                    return {"success": True, "pages": [{"markdown": _deep_text(status.get("output"))}]}
                if state in ("FAILED", "CANCELLED", "TIMED_OUT"):
                    return {
                        "success": False,
                        "error": f"{state}: {str(status.get('error'))[:200]}",
                        "pages": [],
                    }
            return {"success": False, "error": f"polling timeout {timeout}s", "pages": []}

    call.endpoint = endpoint  # type: ignore[attr-defined]
    return call


def openai_runner(endpoint: str | None, timeout: int):
    if str(MCP_ROOT) not in sys.path:
        sys.path.insert(0, str(MCP_ROOT))
    from integrations.runpod.vllm_vision import VLLMVisionProcessor

    processor = VLLMVisionProcessor(endpoint_id=endpoint)

    async def call(image_path: Path, prompt: str) -> dict:
        text = await processor._call_vllm_vision(
            base64.b64encode(image_path.read_bytes()).decode("utf-8"),
            custom_prompt=prompt,
            timeout=timeout,
        )
        return {"success": True, "pages": [{"markdown": text}]}

    call.endpoint = processor.endpoint_id  # type: ignore[attr-defined]
    return call


def runner(endpoint: str | None, timeout: int, mode: str):
    if mode == "job":
        target = endpoint or os.getenv("RUNPOD_VLLM_VISION_ENDPOINT_ID", "")
        return job_runner(target, timeout)
    return openai_runner(endpoint, timeout)


def page_image(slug: str, kind: str, number: int) -> Path:
    prefix = "p" if kind == "pdf_pages" else "s"
    return PAGES_DIR / f"{slug}-{prefix}{number:02d}.png"


def ensure_page_image(meta: dict, kind: str, number: int) -> Path:
    """Ambil gambar halaman; bila belum ada, render dari PDF (turunan atau sumber)."""
    image = page_image(meta["slug"], kind, number)
    if image.exists():
        return image
    source = Path(meta["converted"]["pdf"]) if meta.get("converted") else common.source_path(meta)
    if source.suffix.lower() == ".pdf" and source.exists():
        import fitz

        PAGES_DIR.mkdir(parents=True, exist_ok=True)
        with fitz.open(str(source)) as doc:
            if 1 <= number <= doc.page_count:
                pix = doc[number - 1].get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72))
                pix.save(str(image))
    return image


async def read_page(fn, image: Path) -> dict:
    if not image.exists():
        return {"success": False, "chars": 0, "text": "", "error": f"gambar tidak ada: {image.name}"}
    try:
        payload = await fn(image, PROMPT)
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "chars": 0, "text": "", "error": f"{type(exc).__name__}: {exc}"}

    pages = payload.get("pages") or []
    text = "\n\n".join(p.get("markdown", "") for p in pages).strip()
    quality = vision_quality(text)
    return {
        "success": bool(payload.get("success")) and not quality["weak"],
        "chars": quality["chars"],
        "single_word_ratio": quality["single_word_ratio"],
        "text": text,
        "error": payload.get("error"),
    }


async def process_document(meta: dict, weak: dict, fn, max_side: int, force: bool) -> dict:
    slug = meta["slug"]
    path = common.VISION_DIR / f"{slug}.json"
    sidecar = common.read_json(path) if path.exists() else {}
    sidecar.setdefault("slug", slug)
    sidecar.setdefault("generated_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
    sidecar.setdefault("engine", "qwen2.5-vl (RunPod vLLM)")
    if getattr(fn, "endpoint", None):
        sidecar["endpoint"] = fn.endpoint
    sidecar["max_side"] = max_side
    sidecar.setdefault("pdf_pages", {})
    sidecar.setdefault("slides", {})

    page_targets = list(dict.fromkeys(list(weak.get("weak_pages", [])) + list(weak.get("image_only_pages", []))))
    slide_targets = list(dict.fromkeys(list(weak.get("weak_slides", [])) + list(weak.get("thin_slides", []))))
    for bucket, numbers in (("pdf_pages", page_targets), ("slides", slide_targets)):
        for number in numbers:
            key = str(number)
            if key in sidecar[bucket] and not force:
                continue
            source = ensure_page_image(meta, bucket, number)
            image = prepare_image(source, max_side) if source.exists() else source
            result = await read_page(fn, image)
            sidecar[bucket][key] = result
            label = "p" if bucket == "pdf_pages" else "s"
            print(f"    {label}{number:02d}: {result['chars']} char{' (lemah)' if not result['success'] else ''}")

    common.write_json(path, sidecar)
    return sidecar


def build_appendix(sidecar: dict) -> str:
    lines = [
        common.APPENDIX_VISION_MARKER.strip(),
        "",
        "> Sumber: model vision Qwen2.5-VL atas halaman/slide yang OCR-nya lemah.",
        "> Isi di bawah adalah **deskripsi model**, bukan teks verbatim, dan belum diverifikasi manusia.",
        "",
    ]
    for kind, title in (("pdf_pages", "Halaman"), ("slides", "Slide")):
        for key, entry in sorted(sidecar.get(kind, {}).items(), key=lambda kv: int(kv[0])):
            status = "layak" if entry.get("success") else "lemah"
            lines += [f"### {title} {key} (Vision — {status}, {entry.get('chars', 0)} karakter)", ""]
            lines.append(entry.get("text") or f"*[Vision gagal: {entry.get('error') or 'tanpa teks'}]*")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def summary(sidecar: dict) -> dict:
    def tally(bucket: dict) -> dict:
        ok = sum(1 for entry in bucket.values() if entry.get("success"))
        return {"total": len(bucket), "layak": ok, "lemah": len(bucket) - ok}

    return {"pdf_pages": tally(sidecar.get("pdf_pages", {})), "slides": tally(sidecar.get("slides", {}))}


async def main_async(args) -> int:
    common.load_runpod_env()
    fn = runner(args.endpoint, args.timeout, args.mode)

    fidelity_path = common.REPORT_DIR / "fidelity.json"
    if not fidelity_path.exists():
        print("❌ fidelity.json belum ada")
        return 1

    fidelity = {item["slug"]: item for item in common.read_json(fidelity_path)["documents"]}
    targets = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        data = fidelity.get(meta["slug"], {})
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        sidecar_path = common.VISION_DIR / f"{meta['slug']}.json"
        has_sidecar = sidecar_path.exists() and bool(common.read_json(sidecar_path).get("pdf_pages") or common.read_json(sidecar_path).get("slides"))
        if (
            data.get("weak_pages")
            or data.get("weak_slides")
            or data.get("image_only_pages")
            or data.get("thin_slides")
            or has_sidecar
        ):
            targets.append((meta, data))

    if not targets:
        print("✅ Tidak ada halaman dengan OCR lemah")
        return 0

    print(f"🖼️  {len(targets)} dokumen dengan OCR lemah; vision Qwen2.5-VL (mode={args.mode})\n")
    done = []
    for meta, data in targets:
        print(f"  {meta['slug']}")
        sidecar = await process_document(meta, data, fn, args.max_side, args.force)
        md_path = common.EXTRACT_DIR / f"{meta['slug']}.md"
        if md_path.exists():
            common.rebuild_document(md_path, vision_part=build_appendix(sidecar))
        done.append({"slug": meta["slug"], **summary(sidecar)})

    ok = sum(d["pdf_pages"]["layak"] + d["slides"]["layak"] for d in done)
    total = sum(d["pdf_pages"]["total"] + d["slides"]["total"] for d in done)
    print(f"\n✅ Vision layak pada {ok}/{total} halaman")
    print("   Jalankan fidelity_checks.py + build_index.py untuk memperbarui verdict")
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Vision Qwen2.5-VL untuk celah OCR lemah")
    parser.add_argument("--only", default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--endpoint", default=None, help="Endpoint vision RunPod (default dari env)")
    parser.add_argument("--timeout", type=int, default=600, help="Timeout per halaman (detik)")
    parser.add_argument("--mode", choices=("job", "openai"), default="job", help="Jalur API RunPod")
    parser.add_argument("--max-side", type=int, default=1200, help="Sisi terpanjang citra (piksel)")
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
