#!/usr/bin/env python3
"""Bandingkan kartu L3 lama vs kartu sampel yang dibangun dari `structured`.

Tidak memanggil model. Menyimpan kartu sampel ke `storage/semantic-structured-sample/`
dan laporan ke `storage/reports/l3-structured-sample.{json,md}`.

Metrik: status verifikasi, temuan per severity, kelengkapan field, kecocokan kutipan
(bersambung dan cakupan karakter) terhadap halaman `structured`, serta kecocokan
nilai `data` terhadap teks halaman.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections import Counter
from pathlib import Path

import ab_structured
import common

SAMPLE_OUT = common.PROJECT / "storage" / "semantic-structured-sample"
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
DEFAULT_PAGES = (
    "bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026:5,"
    "bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026:8,"
    "bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026:10,"
    "bahan-sekretaris-29-april-2026:8,"
    "share-bappenas-paparan-rekomendasi-urusan-dan-kebijakan-fiskal-revisi:5,"
    "pengantar-diskusi-uu-23:2,"
    "20260714sdp-iipg-sinkronisasi-kemendagri-2026:5,"
    "rekomendasi-penataan-desentralisasi-dan-kewenangan:10,"
    "revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014:22,"
    "share-bahan-paparan-pkdtkd-rekomendasi-revisi-uu-23-tahun-2014:4"
)


def parse_pages(value: str) -> list[tuple[str, int]]:
    pages = []
    for item in value.split(","):
        slug, _, page = item.strip().rpartition(":")
        if slug and page.isdigit():
            pages.append((slug, int(page)))
    return pages


def load_entry(directory: Path, slug: str, page: int) -> dict:
    path = directory / f"{slug}.json"
    if not path.exists():
        return {}
    return ((common.read_json(path).get("model_cards") or {}).get(str(page)) or {})


def page_text(slug: str, page: int) -> str:
    path = common.context_path(slug)
    if not path.exists():
        return ""
    _, body = common.strip_frontmatter(path.read_text(encoding="utf-8"))
    main, _, _ = common.split_appendices(body)
    text = common.page_segments(main).get(page, "")
    return COMMENT_RE.sub(" ", text)


def archetype(slug: str, page: int) -> str:
    path = common.PROJECT / "storage" / "layout" / f"{slug}.json"
    if not path.exists():
        return ""
    layout = common.read_json(path)
    for item in layout.get("pages") or []:
        if item.get("page") == page:
            return item.get("archetype") or ""
    return ""


def finding_counts(entry: dict) -> dict:
    counts = Counter()
    for finding in entry.get("findings") or []:
        severity = str(finding.get("severity") or "warning").lower()
        counts[severity] += 1
    return {"error": counts["error"], "warning": counts["warning"], "info": counts["info"]}


def card_metrics(entry: dict, text: str) -> dict:
    card = entry.get("card") or {}
    quotes = [str(quote) for quote in card.get("kutipan") or []]
    contiguous = char_found = 0
    document = ab_structured.quote_stream(text)
    normalized = common.normalize_text(text)
    for quote in quotes:
        quote_stream = ab_structured.quote_stream(quote)
        if not quote_stream:
            continue
        contiguous += common.normalize_text(ab_structured.clean_markup(quote)) in normalized
        quote_chars = Counter(quote_stream)
        doc_chars = Counter(document)
        char_found += all(doc_chars[char] >= count for char, count in quote_chars.items())
    data_values = [str(item.get("nilai", "")) for item in card.get("data") or []
                   if isinstance(item, dict)]
    data_hit = sum(1 for value in data_values
                   if ab_structured.quote_stream(value)
                   and ab_structured.quote_stream(value) in document)
    quote_findings = sum(
        1 for finding in entry.get("findings") or []
        if "PARAFRASE" in str(finding.get("code") or "").upper()
        or str(finding.get("message") or "").lower().startswith("parafrase")
    )
    return {
        "status": entry.get("status_verifikasi") or "—",
        "confidence": card.get("confidence"),
        "findings": finding_counts(entry),
        "accepted_quotes": max(0, len(quotes) - quote_findings),
        "poin": len(card.get("poin") or []),
        "data": len(data_values),
        "kutipan": len(quotes),
        "parafrase": len(card.get("parafrase") or []),
        "anomali": len(card.get("anomali") or []),
        "quotes_contiguous": contiguous,
        "quotes_char": char_found,
        "data_hit": data_hit,
        "judul": str(card.get("judul") or "")[:160],
        "inti": str(card.get("inti_pesan") or "")[:220],
    }


def verdict(old: dict, new: dict) -> str:
    old_noninfo = old["findings"]["error"] + old["findings"]["warning"]
    new_noninfo = new["findings"]["error"] + new["findings"]["warning"]
    if new_noninfo <= old_noninfo and new["accepted_quotes"] > old["accepted_quotes"]:
        return "BARU_LEBIH_BAIK"
    if new_noninfo > old_noninfo or new["accepted_quotes"] < old["accepted_quotes"]:
        return "LEBIH_BURUK"
    return "SETARA/CAMPURAN"


def main() -> int:
    parser = argparse.ArgumentParser(description="Bandingkan kartu L3 lama vs sampel structured")
    parser.add_argument("--baseline", required=True, help="Direktori semantic lama")
    parser.add_argument("--new", default=str(SAMPLE_OUT),
                        help="Direktori kartu sampel")
    parser.add_argument("--sample-out", default=str(SAMPLE_OUT),
                        help="Direktori penyimpanan kartu sampel")
    parser.add_argument("--name", default="structured",
                        help="Label laporan (l3-<name>-sample)")
    parser.add_argument("--pages", default=DEFAULT_PAGES)
    args = parser.parse_args()

    baseline = Path(args.baseline)
    new_dir = Path(args.new)
    sample_out = Path(args.sample_out)
    pages = parse_pages(args.pages)
    sample_by_slug: dict[str, dict] = {}
    rows = []
    for slug, page in pages:
        text = page_text(slug, page)
        old_entry = load_entry(baseline, slug, page)
        new_entry = load_entry(new_dir, slug, page)
        old = card_metrics(old_entry, text)
        new = card_metrics(new_entry, text)
        row = {
            "slug": slug,
            "page": page,
            "archetype": archetype(slug, page),
            "old": old,
            "new": new,
            "verdict": verdict(old, new),
        }
        rows.append(row)
        sample_by_slug.setdefault(slug, {})[str(page)] = new_entry

    sample_out.mkdir(parents=True, exist_ok=True)
    for slug, cards in sample_by_slug.items():
        common.write_json(sample_out / f"{slug}.json", {
            "slug": slug,
            "source": args.name,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "model_cards": cards,
        })

    totals = {
        "pages": len(rows),
        "old_findings": sum(sum(row["old"]["findings"].values()) for row in rows),
        "new_findings": sum(sum(row["new"]["findings"].values()) for row in rows),
        "old_errors": sum(row["old"]["findings"]["error"] for row in rows),
        "new_errors": sum(row["new"]["findings"]["error"] for row in rows),
        "old_quotes": sum(row["old"]["kutipan"] for row in rows),
        "new_quotes": sum(row["new"]["kutipan"] for row in rows),
        "old_accepted": sum(row["old"]["accepted_quotes"] for row in rows),
        "new_accepted": sum(row["new"]["accepted_quotes"] for row in rows),
        "old_quote_char": sum(row["old"]["quotes_char"] for row in rows),
        "new_quote_char": sum(row["new"]["quotes_char"] for row in rows),
        "old_data": sum(row["old"]["data"] for row in rows),
        "new_data": sum(row["new"]["data"] for row in rows),
        "verdicts": dict(Counter(row["verdict"] for row in rows)),
    }
    payload = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "pages": rows, "totals": totals}
    common.write_json(common.REPORT_DIR / f"l3-{args.name}-sample.json", payload)

    lines = [
        f"# Sampel L3 — Lama vs {args.name}",
        "",
        f"Dibuat: {payload['generated_at']} · {totals['pages']} halaman",
        "",
        "| Dokumen | Hlm | Arketipe | Status lama→baru | Temuan lama→baru | "
        "Kutipan diterima/total lama→baru | Data | Verdict |",
        "| :--- | ---: | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        old, new = row["old"], row["new"]
        lines.append(
            f"| {row['slug'][:34]} | {row['page']} | {row['archetype']} "
            f"| {old['status']}→{new['status']} "
            f"| {sum(old['findings'].values())}→{sum(new['findings'].values())} "
            f"| {old['accepted_quotes']}/{old['kutipan']}→"
            f"{new['accepted_quotes']}/{new['kutipan']} "
            f"| {old['data_hit']}/{old['data']}→{new['data_hit']}/{new['data']} "
            f"| {row['verdict']} |"
        )
    lines.extend([
        "",
        f"Total temuan: {totals['old_findings']} → **{totals['new_findings']}** "
        f"(error {totals['old_errors']} → {totals['new_errors']}).",
        f"Kutipan diterima (bukan parafrase): {totals['old_accepted']} → "
        f"**{totals['new_accepted']}**; total kutipan {totals['old_quotes']} → "
        f"{totals['new_quotes']}.",
        f"Kutipan dengan cakupan karakter: {totals['old_quote_char']}/{totals['old_quotes']} → "
        f"**{totals['new_quote_char']}/{totals['new_quotes']}**.",
        f"Verdict: {totals['verdicts']}.",
        "",
        "## Cuplikan kartu",
        "",
    ])
    for row in rows:
        lines.extend([
            f"### {row['slug']} hlm {row['page']} ({row['archetype']}) — {row['verdict']}",
            "",
            f"- **Lama** — {row['old']['status']} · {row['old']['judul']}",
            f"  - inti: {row['old']['inti']}",
            f"- **Baru** — {row['new']['status']} · {row['new']['judul']}",
            f"  - inti: {row['new']['inti']}",
            "",
        ])
    report_path = common.REPORT_DIR / f"l3-{args.name}-sample.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"halaman: {totals['pages']}")
    print(f"temuan: {totals['old_findings']} -> {totals['new_findings']} "
          f"(error {totals['old_errors']} -> {totals['new_errors']})")
    print(f"kutipan diterima: {totals['old_accepted']} -> {totals['new_accepted']} "
          f"(total {totals['old_quotes']} -> {totals['new_quotes']})")
    print(f"kutipan char: {totals['old_quote_char']}/{totals['old_quotes']} -> "
          f"{totals['new_quote_char']}/{totals['new_quotes']}")
    print(f"verdict: {totals['verdicts']}")
    print(f"laporan: {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
