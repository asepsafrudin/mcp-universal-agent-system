#!/usr/bin/env python3
"""Audit bukti: uji klaim eksternal (mis. insight model besar) terhadap L0 hasil ekstraksi.

Dua mode:
- --claims file.json : daftar klaim terstruktur [{page, text, note}]
- --insight file.md  : ekstraksi kandidat klaim heuristik (teks dalam `backtick`/bold +
                       rujukan "Hal. N" pada paragraf yang sama)

Keluaran: storage/reports/claims-audit.json + .md (status CONFIRMED / NOT_FOUND / PAGE_UNKNOWN).
Tidak mengubah data apa pun.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import common

PAGE_REF_RE = re.compile(r"(?:Hal(?:aman)?\.?|Halaman|p\.)\s*(?:PDF\s*)?(\d{1,3})", re.IGNORECASE)
BACKTICK_RE = re.compile(r"`([^`\n]{3,120})`")
BOLD_TERM_RE = re.compile(r"\*\*([^*\n]{3,120})\*\*")


def normalize(text: str) -> str:
    text = text.replace("`", "").replace("*", "")
    return re.sub(r"\s+", " ", text).strip().casefold()


def load_pages(slug: str, base: Path | None = None) -> dict[int, str]:
    path = (base or common.EXTRACT_DIR) / f"{slug}.md"
    _, body = common.strip_frontmatter(path.read_text(encoding="utf-8"))
    main, _, _ = common.split_appendices(body)
    return common.page_segments(main)


def claims_from_insight(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    paragraphs = re.split(r"\n\s*\n|\n(?=\s*\|)", text)
    claims: list[dict] = []
    seen: set[str] = set()
    for paragraph in paragraphs:
        pages = [int(p) for p in PAGE_REF_RE.findall(paragraph)]
        terms = BACKTICK_RE.findall(paragraph) + BOLD_TERM_RE.findall(paragraph)
        for term in terms:
            cleaned = term.strip()
            if not cleaned or cleaned.lower() in {"lapisan", "aturan", "contoh"}:
                continue
            if cleaned.endswith(":") or len(cleaned) < 3 or len(cleaned) > 90:
                continue
            if not re.search(r"\d", cleaned):
                continue
            if re.fullmatch(r"(?:Halaman|Hal\.?|p\.)\s*\d{1,3}(?:\s*[,–-]\s*\d{1,3})*", cleaned):
                continue
            if re.search(r"[A-Za-z]_[A-Za-z]|\.(md|json)\b|\(\)", cleaned):
                continue
            if not pages or cleaned in seen:
                continue
            seen.add(cleaned)
            claims.append({"page": pages[0], "text": cleaned, "pages_in_paragraph": pages,
                           "source": path.name})
    return claims


def verify_claim(claim: dict, pages: dict[int, str], structured: dict[int, str] | None = None) -> dict:
    needle = normalize(claim["text"])
    page = claim.get("page")
    found_pages = [p for p, text in pages.items() if needle in normalize(text)]

    if found_pages:
        if page in found_pages:
            status, scope = "CONFIRMED", f"hlm {page}"
        else:
            status = "FOUND_OTHER_PAGE"
            scope = "hlm " + ", ".join(map(str, found_pages[:6]))
    else:
        status = "NOT_FOUND"
        scope = f"tidak ada di hlm {page} maupun halaman lain" if page is not None else "tidak ada di dokumen"
        counted = re.match(r"^(\d{1,4})\s+\S", claim["text"].strip())
        structured = structured or pages
        if counted:
            from numeric_gate import chart_labels, list_runs

            number = int(counted.group(1))
            if page in structured and number in list_runs(structured[page]):
                status = "INFERRED_FROM_LIST"
                scope = f"hlm {page}: daftar berisi {number} item (angka tidak tertulis)"
            else:
                for p, text_page in structured.items():
                    numbers = [item["number"] for item in chart_labels(text_page)]
                    if number in numbers:
                        status = "INFERRED_FROM_CHART"
                        scope = f"hlm {p}: angka pada label grafik {sorted(set(numbers))}"
                        break
                    if numbers and number == sum(numbers):
                        status = "INFERRED_FROM_CHART"
                        scope = f"hlm {p}: total angka grafik {sorted(set(numbers))} = {number}"
                        break
    return {**claim, "status": status, "scope": scope}


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit klaim eksternal terhadap L0")
    parser.add_argument("--slug", default="bahan-sekretaris-29-april-2026")
    parser.add_argument("--insight", default=None)
    parser.add_argument("--claims", default=None)
    args = parser.parse_args()

    if not args.insight and not args.claims:
        print("❌ berikan --insight <file.md> atau --claims <file.json>")
        return 1

    source_path = Path(args.insight or args.claims)
    if not source_path.exists():
        print(f"❌ berkas tidak ditemukan: {source_path}")
        return 1

    pages = load_pages(args.slug)
    normalized_file = common.NORMALIZED_DIR / f"{args.slug}.md"
    structured = load_pages(args.slug, common.NORMALIZED_DIR) if normalized_file.exists() else pages
    if not pages:
        print(f"❌ tidak ada hasil ekstraksi/penanda halaman untuk {args.slug}")
        return 1

    claims = (
        json.loads(Path(args.claims).read_text(encoding="utf-8"))
        if args.claims
        else claims_from_insight(Path(args.insight))
    )
    results = [verify_claim(c, pages, structured) for c in claims]

    counts = {
        "CONFIRMED": 0,
        "INFERRED_FROM_LIST": 0,
        "INFERRED_FROM_CHART": 0,
        "FOUND_OTHER_PAGE": 0,
        "NOT_FOUND": 0,
    }
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "document": args.slug,
        "source_file": str(source_path),
        "source_sha256": common.sha256_file(source_path),
        "claims": results,
        "counts": {**counts, "total": len(results)},
    }
    common.write_json(common.REPORT_DIR / "claims-audit.json", payload)

    lines = [
        "# Audit Klaim Eksternal terhadap L0",
        "",
        f"- Dokumen: `{args.slug}`",
        f"- Sumber klaim: `{source_path.name}` (sha256 `{payload['source_sha256'][:16]}…`)",
        f"- Dibuat: {payload['generated_at']}",
        f"- Hasil: **{counts['CONFIRMED']} terkonfirmasi verbatim**, "
        f"**{counts['INFERRED_FROM_LIST']} terbukti dari hitungan daftar**, "
        f"**{counts['INFERRED_FROM_CHART']} terbukti dari label grafik**, "
        f"**{counts['FOUND_OTHER_PAGE']} ditemukan di halaman lain**, "
        f"**{counts['NOT_FOUND']} tidak ditemukan** dari {len(results)} klaim",
        "",
        "| # | Hlm | Klaim | Status | Cakupan |",
        "| ---: | ---: | :--- | :--- | :--- |",
    ]
    for i, item in enumerate(results, start=1):
        page = item.get("page") if item.get("page") is not None else "-"
        claim = item["text"].replace("|", "\\|")[:80]
        lines.append(f"| {i} | {page} | `{claim}` | {item['status']} | {item['scope']} |")
    lines.append("")

    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (common.REPORT_DIR / "claims-audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for item in results:
        page = item.get("page") if item.get("page") is not None else "-"
        print(f"{item['status']:10s} hlm {str(page):>3s} | {item['text'][:64]}")
    print(f"\n{counts.get('CONFIRMED',0)}/{len(results)} klaim terkonfirmasi -> storage/reports/claims-audit.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())