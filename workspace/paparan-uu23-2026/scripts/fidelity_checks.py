#!/usr/bin/env python3
"""Pemeriksaan fidelity independen atas hasil ekstraksi.

Pembanding diambil langsung dari berkas sumber (pdftotext / python-pptx), bukan dari
keluaran engine, sehingga skor tidak bisa "lolos sendiri" seperti gate internal engine
yang dipanggil tanpa original_raw_text.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import common

if str(common.ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(common.ENGINE_DIR))

from forensic_quality_gate import ForensicQualityGate  # noqa: E402

RETENTION_PASS = 0.80
RETENTION_WARN = 0.60
COVERAGE_PASS = 0.80
COVERAGE_WARN = 0.60
PAGE_TOKEN_FRACTION = 0.60

MOJIBAKE_PATTERNS = ("Ã", "â€", "Â ", "ï¿½")


def retention_ratio(body: str, baseline_text: str) -> float | None:
    baseline_chars = common.nonspace_len(baseline_text)
    if baseline_chars == 0:
        return None
    return round(common.nonspace_len(body) / baseline_chars, 3)


def page_coverage(body: str, pages: list[str]) -> dict:
    """Cakupan halaman. Halaman tanpa token baseline (mis. hanya angka/grafik, karena
    common.tokens membuang digit & stopwords) TETAP masuk pembagi: tidak dapat
    diverifikasi bukan berarti tercakup."""
    body_tokens = common.tokens(body, minlen=4)
    covered = 0
    counted = 0
    empty_indices: list[int] = []
    weak: list[dict] = []
    for index, page in enumerate(pages, start=1):
        page_tokens = common.tokens(page, minlen=4)
        if not page_tokens:
            empty_indices.append(index)
            continue
        counted += 1
        hit = len(page_tokens & body_tokens) / len(page_tokens)
        if hit >= PAGE_TOKEN_FRACTION:
            covered += 1
        else:
            weak.append({"page": index, "ratio": round(hit, 3)})
    denominator = counted + len(empty_indices)
    ratio = round(covered / denominator, 3) if denominator else None
    return {
        "covered": covered,
        "counted": counted,
        "denominator": denominator,
        "empty_pages": len(empty_indices),
        "empty_page_indices": empty_indices,
        "ratio": ratio,
        "weak_pages": weak[:10],
    }


def slide_markers(body: str) -> list[int]:
    return [int(m) for m in re.findall(r"^##\s+Slide\s+(\d+)", body, re.MULTILINE)]


def mojibake_hits(text: str) -> dict:
    return {
        "replacement_chars": text.count("\ufffd"),
        "suspicious_sequences": sum(text.count(p) for p in MOJIBAKE_PATTERNS),
    }


def placeholder_hits(text: str) -> list[str]:
    needles = ("Memerlukan Pemrosesan RunPod OCR", "Halaman Gambar Pindaian")
    return [n for n in needles if n in text]


def frontmatter_report(text: str) -> dict:
    raw, _ = common.strip_frontmatter(text)
    present = bool(raw)
    missing = [key for key in common.REQUIRED_FRONTMATTER if f"{key}:" not in raw]
    return {"present": present, "missing_keys": missing, "complete": present and not missing}


MIN_OCR_CHARS = 120
MIN_VISION_CHARS = 200
MAX_SINGLE_WORD_RATIO = 0.40


def ocr_quality(text: str) -> dict:
    """Nilai kelayakan teks OCR: terlalu pendek atau didominasi baris satu kata = lemah."""
    cleaned = (text or "").strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    if not lines:
        return {"chars": 0, "single_word_ratio": 1.0, "weak": True}
    single = sum(1 for line in lines if len(line.split()) == 1)
    ratio = round(single / len(lines), 2)
    return {
        "chars": len(cleaned),
        "single_word_ratio": ratio,
        "weak": len(cleaned) < MIN_OCR_CHARS or ratio > MAX_SINGLE_WORD_RATIO,
    }


def vision_quality(text: str) -> dict:
    """Teks vision dianggap layak bila cukup panjang dan bukan fragmen kata."""
    cleaned = (text or "").strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    if not lines:
        return {"chars": 0, "single_word_ratio": 1.0, "weak": True}
    single = sum(1 for line in lines if len(line.split()) == 1)
    ratio = round(single / len(lines), 2)
    return {
        "chars": len(cleaned),
        "single_word_ratio": ratio,
        "weak": len(cleaned) < MIN_VISION_CHARS or ratio > MAX_SINGLE_WORD_RATIO,
    }


def ocr_coverage(meta: dict, imagery: dict) -> dict:
    """Klasifikasi setiap celah: OCR layak, butuh vision, vision layak, atau masih kosong."""
    ocr_path = common.OCR_DIR / f"{meta['slug']}.json"
    ocr_sidecar = common.read_json(ocr_path) if ocr_path.exists() else {}
    vision_path = common.VISION_DIR / f"{meta['slug']}.json"
    vision_sidecar = common.read_json(vision_path) if vision_path.exists() else {}

    converted = bool(meta.get("converted"))

    def lookup(bucket: dict, other: dict, item: int, converted_doc: bool):
        entry = (bucket or {}).get(str(item))
        if entry is None and converted_doc:
            # Dokumen PPTX yang diekstraksi dari PDF turunan: slide N setara halaman N
            entry = (other or {}).get(str(item))
        return entry

    def classify(ocr_bucket: dict, ocr_other: dict, vision_bucket: dict, vision_other: dict, gap_items: list) -> dict:
        good, weak, vision_ok, missing = [], [], [], []
        for item in gap_items:
            entry = lookup(ocr_bucket, ocr_other, item, converted)
            if not entry or not entry.get("success"):
                missing.append(item)
                continue
            if not ocr_quality(entry.get("text", ""))["weak"]:
                good.append(item)
                continue
            vision_entry = lookup(vision_bucket, vision_other, item, converted)
            if vision_entry and vision_entry.get("success") and not vision_quality(vision_entry.get("text", ""))["weak"]:
                vision_ok.append(item)
            else:
                weak.append(item)
        return {"good": good, "weak": weak, "vision": vision_ok, "missing": missing}

    pages = classify(
        ocr_sidecar.get("pdf_pages"), ocr_sidecar.get("slides"),
        vision_sidecar.get("pdf_pages"), vision_sidecar.get("slides"),
        imagery.get("image_only_pages", []),
    )
    slides = classify(
        ocr_sidecar.get("slides"), ocr_sidecar.get("pdf_pages"),
        vision_sidecar.get("slides"), vision_sidecar.get("pdf_pages"),
        imagery.get("thin_slides", []),
    )
    return {
        "ocr_pages": pages["good"],
        "ocr_slides": slides["good"],
        "weak_pages": pages["weak"],
        "weak_slides": slides["weak"],
        "vision_pages": pages["vision"],
        "vision_slides": slides["vision"],
        "missing_pages": pages["missing"],
        "missing_slides": slides["missing"],
    }


def structural_profile(body: str) -> dict:
    """Ukur struktur: heading markdown dan baris tabel yang terfragmentasi."""
    table_rows = 0
    fragmented = 0
    for line in body.splitlines():
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        table_rows += 1
        if sum(1 for cell in cells[1:] if not cell) >= 2:
            fragmented += 1
    return {
        "headings": len(common.count_headings(body)),
        "table_rows": table_rows,
        "fragmented_rows": fragmented,
    }


def verdict_of(checks: dict, meta: dict) -> tuple[str, list[str]]:
    reasons: list[str] = []
    hard_fail = False

    if meta.get("error"):
        reasons.append("ekstraksi gagal")
        hard_fail = True
    if checks["placeholders"]:
        reasons.append("teks placeholder OCR terdeteksi")
        hard_fail = True
    if not checks["frontmatter"]["present"]:
        reasons.append("frontmatter tidak ada")
        hard_fail = True
    if checks["retention"] is not None and checks["retention"] < RETENTION_WARN:
        reasons.append(f"retensi karakter {checks['retention']} < {RETENTION_WARN}")
        hard_fail = True
    if checks["coverage"]["ratio"] is not None and checks["coverage"]["ratio"] < COVERAGE_WARN:
        reasons.append(f"cakupan halaman/slide {checks['coverage']['ratio']} < {COVERAGE_WARN}")
        hard_fail = True

    warn = False
    if checks["retention"] is not None and RETENTION_WARN <= checks["retention"] < RETENTION_PASS:
        reasons.append(f"retensi karakter {checks['retention']} di bawah {RETENTION_PASS}")
        warn = True
    if checks["coverage"]["ratio"] is not None and COVERAGE_WARN <= checks["coverage"]["ratio"] < COVERAGE_PASS:
        reasons.append(f"cakupan halaman/slide {checks['coverage']['ratio']} di bawah {COVERAGE_PASS}")
        warn = True
    coverage = checks["coverage"]
    if coverage.get("empty_pages"):
        reasons.append(
            f"{coverage['empty_pages']} halaman tanpa token baseline (tidak dapat diverifikasi): "
            f"{coverage.get('empty_page_indices', [])}"
        )
        warn = True
    if checks["mojibake"]["replacement_chars"] or checks["mojibake"]["suspicious_sequences"]:
        reasons.append("indikasi mojibake")
        warn = True
    if checks["slide_parity"]["mismatch"]:
        reasons.append(
            f"penanda slide {checks['slide_parity']['markers']} != slide sumber {checks['slide_parity']['expected']}"
        )
        warn = True
    if not checks["frontmatter"]["complete"]:
        reasons.append("kunci frontmatter tidak lengkap: " + ", ".join(checks["frontmatter"]["missing_keys"]))
        warn = True
    if not (meta.get("engine", {}).get("gate") or {}).get("is_pass", False):
        reasons.append("gate engine tidak PASS")
        warn = True
    imagery = checks.get("imagery") or {}
    if imagery.get("image_only_pages"):
        reasons.append(
            f"{len(imagery['image_only_pages'])} halaman hanya gambar tanpa layer teks: "
            + ", ".join(str(p) for p in imagery["image_only_pages"])
        )
        warn = True
    if imagery.get("thin_slides"):
        reasons.append(
            f"{len(imagery['thin_slides'])} slide bergambar dengan teks tipis: "
            + ", ".join(str(s) for s in imagery["thin_slides"])
        )
        warn = True
    if imagery.get("weak_pages") or imagery.get("weak_slides"):
        weak_total = len(imagery.get("weak_pages", [])) + len(imagery.get("weak_slides", []))
        detail = ", ".join(
            [f"hlm {p}" for p in imagery.get("weak_pages", [])]
            + [f"slide {s}" for s in imagery.get("weak_slides", [])]
        )
        reasons.append(f"OCR lemah pada {weak_total} halaman/slide ({detail}) — perlu tinjauan visual")
        warn = True

    if hard_fail:
        return "FAIL", reasons
    if warn:
        return "WARN", reasons
    return "PASS", reasons


def independent_score(checks: dict) -> int:
    retention = checks["retention"] if checks["retention"] is not None else 1.0
    coverage = checks["coverage"]["ratio"] if checks["coverage"]["ratio"] is not None else 1.0
    score = min(retention, 1.0) * 40 + min(coverage, 1.0) * 40
    if not checks["mojibake"]["replacement_chars"] and not checks["mojibake"]["suspicious_sequences"]:
        score += 10
    if not checks["placeholders"]:
        score += 10
    return round(score, 2)


def evaluate_document(md_path: Path, meta: dict) -> dict:
    text = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
    _, body = common.strip_frontmatter(text)
    main_body, ocr_appendix, vision_appendix = common.split_appendices(body)
    source = common.source_path(meta)
    converted_pdf = Path(meta["converted"]["pdf"]) if meta.get("converted") else None
    if converted_pdf and not converted_pdf.exists():
        converted_pdf = None
    struct_source = converted_pdf or source
    pages = common.baseline_pages(struct_source) if struct_source.exists() else []
    baseline_text = "\n".join(common.baseline_pages(source)) if source.exists() else ""

    imagery = (
        common.image_bearing_pages(struct_source)
        if struct_source.exists()
        else {"image_only_pages": [], "thin_slides": []}
    )
    ocr = ocr_coverage(meta, imagery)

    checks = {
        "retention": retention_ratio(main_body, baseline_text),
        "coverage": page_coverage(main_body, pages),
        "mojibake": mojibake_hits(main_body),
        "placeholders": placeholder_hits(main_body),
        "frontmatter": frontmatter_report(text),
        "slide_parity": {"markers": 0, "expected": 0, "mismatch": False},
        "imagery": {
            "image_only_pages": ocr["missing_pages"],
            "thin_slides": ocr["missing_slides"],
            "weak_pages": ocr["weak_pages"],
            "weak_slides": ocr["weak_slides"],
        },
        "structure": structural_profile(main_body),
    }

    if not converted_pdf and source.suffix.lower() == ".pptx" and pages:
        markers = slide_markers(main_body)
        checks["slide_parity"] = {
            "markers": len(markers),
            "expected": len(pages),
            "mismatch": len(markers) != len(pages),
        }

    gate_with_baseline = ForensicQualityGate.audit_markdown_content(
        text,
        original_raw_text=baseline_text or None,
        source_path=str(source) if source.exists() else None,
    )

    verdict, reasons = verdict_of(checks, meta)
    vision_total = len(ocr["vision_pages"]) + len(ocr["vision_slides"])
    if vision_total:
        reasons.append(
            f"{vision_total} halaman/slide dibaca via vision Qwen2.5-VL (deskripsi model, belum diverifikasi manusia)"
        )
    return {
        "slug": meta["slug"],
        "file": meta["file"],
        "format": meta.get("engine", {}).get("format"),
        "pages": meta.get("engine", {}).get("total_pages"),
        "chars": len(body),
        "retention": checks["retention"],
        "coverage": checks["coverage"],
        "mojibake": checks["mojibake"],
        "placeholders": checks["placeholders"],
        "frontmatter": checks["frontmatter"],
        "slide_parity": checks["slide_parity"],
        "image_only_pages": ocr["missing_pages"],
        "thin_slides": ocr["missing_slides"],
        "ocr_pages": ocr["ocr_pages"],
        "ocr_slides": ocr["ocr_slides"],
        "weak_pages": ocr["weak_pages"],
        "weak_slides": ocr["weak_slides"],
        "vision_pages": ocr["vision_pages"],
        "vision_slides": ocr["vision_slides"],
        "ocr_chars": len(ocr_appendix),
        "vision_chars": len(vision_appendix),
        "structure": checks["structure"],
        "gate_engine": {
            "is_pass": (meta.get("engine", {}).get("gate") or {}).get("is_pass"),
            "score": (meta.get("engine", {}).get("gate") or {}).get("quality_score"),
        },
        "gate_with_baseline": {
            "is_pass": gate_with_baseline["is_pass"],
            "score": gate_with_baseline["quality_score"],
            "scores_detail": gate_with_baseline["scores_detail"],
        },
        "independent_score": independent_score(checks),
        "verdict": verdict,
        "reasons": reasons,
        "adapter_override": meta.get("override", {}).get("applied", False),
        "error": bool(meta.get("error")),
    }


def aggregate(results: list[dict]) -> dict:
    by_format: dict[str, dict] = {}
    for item in results:
        key = item["format"] or "TIDAK DIKETAHUI"
        bucket = by_format.setdefault(
            key,
            {"total": 0, "PASS": 0, "WARN": 0, "FAIL": 0, "retention": [], "coverage": [], "imagery": 0, "ocr": 0, "ocr_weak": 0, "vision": 0},
        )
        bucket["total"] += 1
        bucket[item["verdict"]] += 1
        bucket["imagery"] += len(item.get("image_only_pages", [])) + len(item.get("thin_slides", []))
        bucket["ocr"] += len(item.get("ocr_pages", [])) + len(item.get("ocr_slides", []))
        bucket["ocr_weak"] += len(item.get("weak_pages", [])) + len(item.get("weak_slides", []))
        bucket["vision"] += len(item.get("vision_pages", [])) + len(item.get("vision_slides", []))
        if item["retention"] is not None:
            bucket["retention"].append(item["retention"])
        if item["coverage"]["ratio"] is not None:
            bucket["coverage"].append(item["coverage"]["ratio"])
    for bucket in by_format.values():
        bucket["retention_avg"] = round(sum(bucket["retention"]) / len(bucket["retention"]), 3) if bucket["retention"] else None
        bucket["coverage_avg"] = round(sum(bucket["coverage"]) / len(bucket["coverage"]), 3) if bucket["coverage"] else None
        bucket.pop("retention")
        bucket.pop("coverage")
    return by_format


def vision_status() -> dict:
    """Rekap percobaan vision dari sidecar, termasuk kegagalan infrastruktur."""
    attempts = ok = 0
    errors: dict[str, int] = {}
    for path in sorted(common.VISION_DIR.glob("*.json")):
        sidecar = common.read_json(path)
        for bucket in ("pdf_pages", "slides"):
            for entry in (sidecar.get(bucket) or {}).values():
                attempts += 1
                if entry.get("success"):
                    ok += 1
                else:
                    message = str(entry.get("error") or "tanpa keterangan")
                    key = message.split(":")[0][:60]
                    errors[key] = errors.get(key, 0) + 1
    return {"attempts": attempts, "layak": ok, "gagal": attempts - ok, "errors": errors}


def write_report(results: list[dict], aggregate_data: dict) -> Path:
    lines = [
        "# Laporan Maturitas Ekstraksi — Bahan Paparan UU 23/2014",
        "",
        f"Dibuat: {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        "",
        "## Ringkasan",
        "",
        "| Format | Dokumen | PASS | WARN | FAIL | Retensi rata-rata | Cakupan rata-rata | Sisa celah | OCR layak | OCR lemah | Vision |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, bucket in sorted(aggregate_data.items()):
        lines.append(
            f"| {name} | {bucket['total']} | {bucket['PASS']} | {bucket['WARN']} | {bucket['FAIL']} "
            f"| {bucket['retention_avg']} | {bucket['coverage_avg']} | {bucket['imagery']} "
            f"| {bucket['ocr']} | {bucket['ocr_weak']} | {bucket['vision']} |"
        )

    lines += [
        "",
        "## Matriks per Dokumen",
        "",
        "| Dokumen | Format | Hlm/Slide | Retensi | Cakupan | Sisa celah | OCR layak | OCR lemah | Vision | Heading | Baris tabel frag. | Gate engine | Gate + pembanding | Independen | Verdict |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]
    for item in sorted(results, key=lambda r: r["file"].lower()):
        coverage = item["coverage"]["ratio"]
        imagery = len(item.get("image_only_pages", [])) + len(item.get("thin_slides", []))
        ocr_count = len(item.get("ocr_pages", [])) + len(item.get("ocr_slides", []))
        ocr_weak = len(item.get("weak_pages", [])) + len(item.get("weak_slides", []))
        vision = len(item.get("vision_pages", [])) + len(item.get("vision_slides", []))
        structure = item.get("structure", {})
        lines.append(
            f"| {item['slug']} | {item['format']} | {item['pages']} | {item['retention']} | {coverage} "
            f"| {imagery} | {ocr_count} | {ocr_weak} | {vision} | {structure.get('headings', 0)} "
            f"| {structure.get('fragmented_rows', 0)}/{structure.get('table_rows', 0)} "
            f"| {item['gate_engine']['score']} | {item['gate_with_baseline']['score']} "
            f"| {item['independent_score']} | **{item['verdict']}** |"
        )

    flagged = [r for r in results if r["verdict"] != "PASS"]
    lines += ["", "## Temuan", ""]
    if flagged:
        for item in flagged:
            lines.append(f"- **{item['slug']}** ({item['verdict']}): " + "; ".join(item["reasons"]))
    else:
        lines.append("- Tidak ada dokumen yang ditandai.")

    overrides = [r for r in results if r["adapter_override"]]
    pdf_docs = [r for r in results if "PDF" in (r.get("format") or "")]
    zero_heading = sum(1 for r in pdf_docs if r.get("structure", {}).get("headings", 0) == 0)
    fragmented = sum(r.get("structure", {}).get("fragmented_rows", 0) for r in results)
    table_rows = sum(r.get("structure", {}).get("table_rows", 0) for r in results)
    fragmented_pct = round(fragmented / table_rows * 100, 1) if table_rows else 0.0

    lines += ["", "## Cacat Struktural", ""]
    lines.append(
        f"- {zero_heading} dari {len(pdf_docs)} PDF tidak menghasilkan satu pun heading markdown; "
        "adapter tidak menandai batas halaman, sehingga teks antar-halaman menyatu."
    )
    lines.append(
        f"- {fragmented} dari {table_rows} baris tabel ({fragmented_pct}%) memiliki ≥2 sel kosong — "
        "indikasi rekonstruksi tabel dari tata letak visual yang terfragmentasi, bukan tabel semantik."
    )

    vision = vision_status()
    if vision["attempts"]:
        lines += ["", "## Status Vision Qwen2.5-VL", ""]
        lines.append(
            f"- Percobaan: {vision['attempts']} | layak: {vision['layak']} | gagal: {vision['gagal']}"
        )
        if vision["errors"]:
            lines.append(
                "- Kendala: "
                + "; ".join(f"{name} ({count}x)" for name, count in sorted(vision["errors"].items()))
            )
            lines.append(
                "- Dampak: halaman dengan OCR lemah tetap berstatus WARN sampai endpoint vision "
                "RunPod sehat; jalankan `scripts/vision_gaps.py` lagi setelah worker tersedia."
            )

    lines += ["", "## Cacat Engine yang Terkonfirmasi", ""]
    if overrides:
        lines.append(
            f"- Triage pindaian salah pada {len(overrides)} dokumen: "
            + ", ".join(r["slug"] for r in overrides)
            + " (dipaksa ke adapter vektor karena layer teks tersedia)."
        )
    lines.append(
        "- Gate internal engine dipanggil tanpa `original_raw_text` dan `source_path` "
        "(`universal_extractor_engine.py:180`), sehingga `verbatim_retention`, "
        "`entity_completeness`, dan `column_inventory` bernilai 100 tanpa pengukuran. "
        "Kolom *Gate + pembanding* mengukur ulang dengan teks sumber."
    )
    lines.append(
        "- Jalur OCR engine tidak pernah berjalan: `ocr_scan_adapter.py:141` memanggil "
        "`RunPodClient.process_document()`, metode yang tidak ada di `integrations/runpod/client.py`, "
        "lalu ditelan `except Exception: pass` dan jatuh ke fallback layer teks. "
        "Celah OCR di proyek ini diisi oleh `scripts/ocr_gaps.py`, bukan oleh engine."
    )
    path = common.REPORT_DIR / "maturitas-ekstraksi.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Cek fidelity hasil ekstraksi")
    parser.add_argument("--only", default=None)
    args = parser.parse_args()

    metas = sorted(common.META_DIR.glob("*.meta.json"))
    if not metas:
        print("❌ Belum ada hasil ekstraksi; jalankan run_extraction.py dulu")
        return 1

    results = []
    for meta_path in metas:
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        md_path = common.EXTRACT_DIR / f"{meta['slug']}.md"
        results.append(evaluate_document(md_path, meta))

    aggregate_data = aggregate(results)
    common.write_json(
        common.REPORT_DIR / "fidelity.json",
        {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "thresholds": {
                "retention_pass": RETENTION_PASS,
                "retention_warn": RETENTION_WARN,
                "coverage_pass": COVERAGE_PASS,
                "coverage_warn": COVERAGE_WARN,
                "page_token_fraction": PAGE_TOKEN_FRACTION,
            },
            "aggregate": aggregate_data,
            "documents": results,
        },
    )
    report_path = write_report(results, aggregate_data)

    counts = {"PASS": 0, "WARN": 0, "FAIL": 0}
    for item in results:
        counts[item["verdict"]] += 1
        print(
            f"{item['verdict']:4s} {item['slug'][:52]:52s}"
            f" retensi={item['retention']} cakupan={item['coverage']['ratio']}"
            f" gate={item['gate_engine']['score']} gate+={item['gate_with_baseline']['score']}"
            f" indep={item['independent_score']}"
        )

    print(f"\nTotal {len(results)}: PASS {counts['PASS']} | WARN {counts['WARN']} | FAIL {counts['FAIL']}")
    print(f"Laporan: {report_path.relative_to(common.PROJECT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
