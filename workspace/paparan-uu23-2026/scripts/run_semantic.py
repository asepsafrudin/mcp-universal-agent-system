#!/usr/bin/env python3
"""L3 runner — isi kartu semantik per halaman dengan Qwen2.5-VL (job API RunPod).

Input : storage/semantic/<slug>.json (seeds dari build_semantic_seed.py)
Output: kartu terisi di file yang sama + storage/reports/semantic.md
Gerbang: setiap kartu diverifikasi (angka harus ada di halaman/daftar, kutipan verbatim).

Biaya: satu panggilan per halaman; halaman bergambar mengirim citra (--max-side).
Default TIDAK menjalankan apa pun tanpa --pages/--all (mencegah pemborosan token).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx

import common
import semantic_lib
from vision_gaps import ensure_page_image, prepare_image


def call_model(endpoint: str, prompt: str, image: Path | None, timeout: int, max_side: int,
               max_tokens: int = 1200) -> str:
    api_key = (os.getenv("RUNPOD_VLLM_API_KEY") or os.getenv("RUNPOD_API_KEY", "")).strip()
    base = f"https://api.runpod.ai/v2/{endpoint}"
    headers = {"Authorization": f"Bearer {api_key}"}

    content = [{"type": "text", "text": prompt}]
    if image and image.exists():
        scaled = prepare_image(image, max_side)
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64," + base64.b64encode(scaled.read_bytes()).decode()},
            }
        )
    payload = {
        "input": {
            "messages": [{"role": "user", "content": content}],
            "sampling_params": {"temperature": 0.1, "max_tokens": max_tokens},
        }
    }

    with httpx.Client(timeout=90) as client:
        submitted = client.post(f"{base}/run", headers=headers, json=payload)
        if submitted.status_code >= 400:
            raise RuntimeError(f"submit {submitted.status_code}: {submitted.text[:200]}")
        job_id = submitted.json().get("id")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            time.sleep(5)
            status = client.get(f"{base}/status/{job_id}", headers=headers).json()
            state = status.get("status")
            if state == "COMPLETED":
                return deep_text(status.get("output"))
            if state in ("FAILED", "CANCELLED", "TIMED_OUT"):
                raise RuntimeError(f"{state}: {str(status.get('error'))[:200]}")
        raise RuntimeError(f"polling timeout {timeout}s")


def strip_page_number_data(card: dict, page: int) -> int:
    """Buang 'data' yang sebenarnya hanya nomor halaman (noise model)."""
    data = card.get("data")
    if not isinstance(data, list):
        return 0
    kept = [
        item for item in data
        if not (
            isinstance(item, dict)
            and str(item.get("nilai", "")).strip() == str(page)
            and re.search(r"\b(?:halaman|page|nomor\s+halaman)\b", str(item.get("konteks", "")), re.IGNORECASE)
        )
    ]
    removed = len(data) - len(kept)
    if removed:
        card["data"] = kept
    return removed


def merge_deterministic_anomalies(card: dict, seed: dict) -> None:
    """Temuan gerbang numerik deterministik wajib masuk kartu (tidak bergantung model)."""
    existing = card.setdefault("anomali", [])
    dumped = json.dumps(existing, ensure_ascii=False)
    for item in seed.get("anomalies") or []:
        message = str(item.get("message", ""))
        if not message:
            continue
        if message[:40] in dumped:
            continue
        existing.append({"jenis": item.get("gate", "numeric_gate"), "deskripsi": message,
                         "sumber": "numeric_gate"})
        dumped = json.dumps(existing, ensure_ascii=False)


def deep_text(obj) -> str:
    parts: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ("content", "text") and isinstance(value, str):
                parts.append(value)
            else:
                parts.append(deep_text(value))
    elif isinstance(obj, list):
        parts.extend(deep_text(item) for item in obj)
    return "\n".join(part for part in parts if part)


def collect_rows() -> list[tuple[str, int, str, int]]:
    """Agregasi seluruh kartu dari semua sidecar (bukan hanya batch terakhir)."""
    rows: list[tuple[str, int, str, int]] = []
    for path in sorted((common.PROJECT / "storage" / "semantic").glob("*.json")):
        sidecar = common.read_json(path)
        slug = sidecar.get("slug") or path.stem
        cards = sidecar.get("model_cards") or {}
        for key in sorted(cards, key=lambda value: int(value)):
            entry = cards[key]
            if entry.get("error"):
                rows.append((slug, int(key), "error", 0))
            elif entry.get("card"):
                rows.append((slug, int(key), "ok", len(entry.get("findings") or [])))
    return rows


def write_report(endpoint_label: str) -> tuple[int, int, int]:
    rows = collect_rows()
    ok = sum(1 for row in rows if row[2] == "ok")
    findings = sum(row[3] for row in rows)
    lines = ["# L3 — Kartu Semantik per Halaman", "",
             f"Dibuat: {time.strftime('%Y-%m-%dT%H:%M:%S')} · endpoint `{endpoint_label}`", "",
             f"Hasil: **{ok}/{len(rows)} kartu** berhasil, **{findings} temuan verifikasi**.", "",
             "| Dokumen | Hlm | Status | Temuan |", "| :--- | ---: | :--- | ---: |"]
    for slug, page, status, count in rows:
        lines.append(f"| {slug} | {page} | {status} | {count} |")
    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (common.REPORT_DIR / "semantic.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ok, len(rows), findings


def merge_only(only: str | None, pages: str | None) -> int:
    """Terapkan anomali deterministik & verifikasi ulang pada kartu yang sudah ada (tanpa model)."""
    wanted = {int(p) for p in pages.split(",")} if pages else None
    touched = 0
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        if only and only.lower() not in slug:
            continue
        sidecar_path = common.PROJECT / "storage" / "semantic" / f"{slug}.json"
        if not sidecar_path.exists():
            continue
        sidecar = common.read_json(sidecar_path)
        norm = common.context_path(slug)
        _, body = common.strip_frontmatter(norm.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        pages_text = common.page_segments(main_body)
        seeds = {seed["page"]: seed for seed in sidecar.get("seeds", [])}
        for key, entry in (sidecar.get("model_cards") or {}).items():
            number = int(key)
            if wanted and number not in wanted:
                continue
            card = entry.get("card")
            if not isinstance(card, dict) or number not in seeds:
                continue
            merge_deterministic_anomalies(card, seeds[number])
            strip_page_number_data(card, number)
            repairs = semantic_lib.repair_quotes(card, pages_text.get(number, ""))
            if repairs:
                entry.setdefault("kutipan_perbaikan", []).extend(repairs)
            entry["findings"] = semantic_lib.verify_card(card, pages_text.get(number, ""), slug, number)
            entry["status_verifikasi"] = semantic_lib.verification_status(entry["findings"])
            touched += 1
        common.write_json(sidecar_path, sidecar)
    ok, total, findings = write_report("merge-only (tanpa model)")
    print(f"✅ merge-only: {touched} kartu diverifikasi; total {ok}/{total} kartu, {findings} temuan")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Isi kartu semantik L3")
    parser.add_argument("--only", default=None)
    parser.add_argument("--pages", default=None, help="Daftar halaman, mis. 4,5,8")
    parser.add_argument("--all", action="store_true", help="Semua seed (mahal)")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--merge-only", action="store_true", help="Tanpa model: gabung anomali & verifikasi ulang")
    parser.add_argument("--endpoint", default=None)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--max-side", type=int, default=1200)
    parser.add_argument("--max-tokens", type=int, default=1200)
    args = parser.parse_args()

    if args.merge_only:
        return merge_only(args.only, args.pages)

    common.load_runpod_env()
    endpoint = args.endpoint or os.getenv("RUNPOD_VLLM_VISION_ENDPOINT_ID", "")
    if not endpoint:
        print("❌ endpoint vision kosong (set RUNPOD_VLLM_VISION_ENDPOINT_ID atau --endpoint)")
        return 1
    if not args.pages and not args.all:
        print("ℹ️  tentukan --pages 4,5,8 atau --all (mencegah pemborosan token)")
        return 1

    wanted = {int(p) for p in args.pages.split(",")} if args.pages else None
    rows = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        slug = meta["slug"]
        if args.only and args.only.lower() not in slug:
            continue
        sidecar_path = common.PROJECT / "storage" / "semantic" / f"{slug}.json"
        if not sidecar_path.exists():
            continue
        sidecar = common.read_json(sidecar_path)
        norm = common.context_path(slug)
        _, body = common.strip_frontmatter(norm.read_text(encoding="utf-8"))
        main_body, _, _ = common.split_appendices(body)
        pages_text = common.page_segments(main_body)

        for seed in sidecar.get("seeds", []):
            number = seed["page"]
            if wanted and number not in wanted:
                continue
            key = str(number)
            cards = sidecar.setdefault("model_cards", {})
            if key in cards and not args.force:
                continue
            page_text = pages_text.get(number, "")
            has_image = bool(seed.get("images"))
            prompt = semantic_lib.build_prompt(seed, page_text, has_image)
            image = ensure_page_image(meta, "pdf_pages", number) if has_image else None
            print(f"  {slug[:40]:40s} hlm {number:2d} ({seed['archetype']})…", end="", flush=True)
            try:
                raw = call_model(endpoint, prompt, image, args.timeout, args.max_side, args.max_tokens)
                card = semantic_lib.parse_json_block(raw)
                if not card:
                    cards[key] = {"error": "unparsable", "raw": raw[:4000], "ts": time.strftime("%FT%T")}
                    print(" GAGAL-parse")
                    rows.append((slug, number, "error", 0))
                    continue
                merge_deterministic_anomalies(card, seed)
                strip_page_number_data(card, number)
                repairs = semantic_lib.repair_quotes(card, page_text)
                findings = semantic_lib.verify_card(card, page_text, slug, number)
                cards[key] = {
                    "card": card,
                    "findings": findings,
                    "engine": "qwen2.5-vl-7b (pilot)",
                    "endpoint": endpoint,
                    "ts": time.strftime("%FT%T"),
                    "status_verifikasi": semantic_lib.verification_status(findings),
                }
                if repairs:
                    cards[key]["kutipan_perbaikan"] = repairs
                print(f" ok ({len(findings)} temuan)")
                rows.append((slug, number, "ok", len(findings)))
            except Exception as exc:  # noqa: BLE001
                cards[key] = {"error": f"{type(exc).__name__}: {exc}", "ts": time.strftime("%FT%T")}
                print(f" GAGAL ({type(exc).__name__})")
                rows.append((slug, number, "error", 0))

        sidecar["schema_version"] = semantic_lib.SCHEMA_VERSION
        common.write_json(sidecar_path, sidecar)

    run_ok = sum(1 for r in rows if r[2] == "ok")
    run_findings = sum(r[3] for r in rows)
    ok, total, findings = write_report(endpoint)
    print(f"\n✅ batch: {run_ok}/{len(rows)} kartu, {run_findings} temuan | "
          f"total {ok}/{total} kartu, {findings} temuan -> storage/reports/semantic.md")
    return 0 if len(rows) == run_ok else 1


if __name__ == "__main__":
    sys.exit(main())