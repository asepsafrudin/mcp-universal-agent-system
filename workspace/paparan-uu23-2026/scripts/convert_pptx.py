#!/usr/bin/env python3
"""Konversi PPTX -> PDF (derived canonical) dengan provenance + gerbang token.

Menusia menyimulasikan: PPTX asli tidak diubah; PDF hasil disimpan ke
storage/conv/<stem>.pdf, sidecar provenance ke storage/conv/_meta/<stem>.json.
Gerbang konsistensi membandingkan kumpulan kata (token) antara teks asli PPTX
(python-pptx) dan teks PDF terkonversi (PyMuPDF); bila cakupan < 0.85 ditandai.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import common

CONV_DIR = common.PROJECT / "storage" / "conv"
META_DIR = CONV_DIR / "_meta"
DPI_CACHE = None

RE = __import__("re")


def token_counter(text: str) -> Counter:
    return Counter(RE.findall(r"[0-9a-zA-Z\u00c0-\u024f]+", text.lower()))


def soffice_version() -> str:
    try:
        out = subprocess.run(["soffice", "--version"], capture_output=True, text=True, timeout=30)
        return (out.stdout or out.stderr).strip().split("\n")[0][:60]
    except Exception:  # noqa: BLE001
        return "unknown"


def convert_one(meta_path_ignored: str) -> None:
    pass


def process(source: Path, force: bool) -> dict:
    stem = source.stem
    pdf = CONV_DIR / f"{stem}.pdf"
    sidecar_path = META_DIR / f"{stem}.json"
    src_sha = common.sha256_file(source)

    if sidecar_path.exists() and pdf.exists() and not force:
        existing = common.read_json(sidecar_path)
        if existing.get("source_sha256") == src_sha:
            existing["skipped"] = True
            return existing

    CONV_DIR.mkdir(parents=True, exist_ok=True)
    META_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    result = subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(CONV_DIR), str(source)],
        capture_output=True, text=True, timeout=600,
    )
    if result.returncode != 0 or not pdf.exists():
        return {"stem": stem, "success": False, "error": (result.stderr or "konversi gagal")[:300]}

    # Gerbang token: teks PPTX asli vs PDF terkonversi
    pptx_text = "\n".join(common.pptx_slide_profile(source)[0])
    import fitz
    with fitz.open(str(pdf)) as doc:
        pdf_text = "\n".join(page.get_text("text") for page in doc)
    src_tokens = token_counter(pptx_text)
    pdf_tokens = token_counter(pdf_text)
    common_tokens = src_tokens & pdf_tokens  # Counter intersection (min counts)
    match_count = sum(common_tokens.values())
    src_total = sum(src_tokens.values())
    coverage = round(match_count / src_total, 4) if src_total else 0.0

    sidecar = {
        "stem": stem,
        "file": source.name,
        "success": True,
        "source_path": str(source),
        "source_sha256": src_sha,
        "source_bytes": source.stat().st_size,
        "converted_pdf": str(pdf),
        "pdf_sha256": common.sha256_file(pdf),
        "pdf_bytes": pdf.stat().st_size,
        "soffice_version": soffice_version(),
        "converted_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "duration_s": round(time.time() - started, 2),
        "consistency": {
            "src_tokens": src_total,
            "pdf_tokens": sum(pdf_tokens.values()),
            "matched_tokens": match_count,
            "coverage": coverage,
            "gate_pass": coverage >= 0.85,
        },
        "skipped": False,
    }
    common.write_json(sidecar_path, sidecar)
    return sidecar


def main() -> int:
    parser = argparse.ArgumentParser(description="Konversi PPTX -> PDF (provenance + token gate)")
    parser.add_argument("--only", default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    sources = [p for p in common.discover_sources(common.source_dir()) if p.suffix.lower() == ".pptx"]
    if args.only:
        sources = [p for p in sources if args.only.lower() in p.name.lower()]

    rows = []
    for source in sources:
        row = process(source, args.force)
        rows.append(row)
        if row.get("skipped"):
            print(f"SKIP {row['stem'][:48]} (sudah terkonversi)")
            continue
        if not row.get("success"):
            print(f"FAIL {row['stem'][:48]}: {row.get('error')}")
            continue
        cons = row["consistency"]
        flag = "ok" if cons["gate_pass"] else "⚠️ GATE TIDAK LULUS"
        print(f"OK   {row['stem'][:48]} token {cons['matched_tokens']}/{cons['src_tokens']} "
              f"(cakupan {cons['coverage']}) [{flag}]")

    good = sum(1 for r in rows if r.get("success") and r["consistency"]["gate_pass"])
    fail = sum(1 for r in rows if not r.get("success") or (r.get("success") and not r["consistency"]["gate_pass"]))
    print(f"\n✅ {good} berhasil+gated | FAIL {fail} | total {len(rows)}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())