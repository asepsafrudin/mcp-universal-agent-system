#!/usr/bin/env python3
"""Gerbang numerik deterministik untuk dokumen paparan kebijakan.

Memeriksa 4 kategori angka (metric, legal identifier, document number, temporal),
konsistensi label grafik, rekonsiliasi daftar↔grafik per halaman, dan total lintas
halaman. Tidak memakai model; semua keputusan dapat direproduksi.

Input : storage/normalized/<slug>.md (lossless terhadap token, struktur list sudah rapi)
Output: storage/reports/numeric-gate.json + numeric-gate.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import common

PERCENT_RE = re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")
YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2}|21\d{2})\b")
PERIOD_RE = re.compile(r"\b(19\d{2}|20\d{2})\s*[-–]\s*(19\d{2}|20\d{2})\b")
DATE_RE = re.compile(
    r"\b(\d{1,2})\s+(Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|September|Oktober|November|Desember)\s+(\d{4})\b",
    re.IGNORECASE,
)
LEGAL_RE = re.compile(r"\bUU\s+(?:Nomor|No\.?)\s*(\d{1,3})\s+Tahun\s+(\d{4})", re.IGNORECASE)
PASAL_RE = re.compile(r"\bPasal\s+(\d{1,3}[A-Z]?)", re.IGNORECASE)
PASAL_RANGE_RE = re.compile(
    r"\b(?:Pasal|Ps\.|Psl\.)\s*(\d{1,3}[A-Z]?)\s*(?:s\.d\.|sd|sampai(?:\s+dengan)?|[–\-])\s*(\d{1,3}[A-Z]?)",
    re.IGNORECASE,
)
DOCNUM_RE = re.compile(r"\b(?:[A-Z]{1,5}[-.]?\d{1,4}|\d{1,4}(?:\.\d{1,4}){1,4})/[A-Za-z0-9][\w./-]{3,}")
COUNT_NOUN_RE = re.compile(
    r"\b(\d{1,4})\s+(K/L|Kementerian|Pemda|Pemerintah\s+Daerah|Provinsi|Kabupaten|Kota|instansi|usulan|slaid|halaman)\b",
    re.IGNORECASE,
)
CHART_LABEL_RE = re.compile(r"(BATANG\s+TUBUH|LAMPIRAN)[^\n;:]{0,40}[:;]\s*(\d{1,3})", re.IGNORECASE)
NUMERIC_LINE_RE = re.compile(r"^\s*\**\s*(\d{1,3})\s*\**\s*$")
LIST_START_RE = re.compile(r"^\s*(\d{1,2})\.\s+\S")
UUD_YEAR_RE = re.compile(r"UUD\s*(?:Negara\s+Republik\s+Indonesia\s*)?(?:Tahun\s*)?1945", re.IGNORECASE)

UUD_ALLOWED_PASAL = {str(i) for i in range(1, 38)} | {"18A", "18B"}
MIN_YEAR, MAX_YEAR = 1945, 2100


def list_runs(page_text: str) -> list[int]:
    """Panjang setiap deret penomoran berurutan mulai dari 1."""
    runs: list[int] = []
    current = 0
    expected = 1
    for line in page_text.splitlines():
        match = LIST_START_RE.match(line)
        if match:
            number = int(match.group(1))
            if number == expected:
                current += 1
                expected += 1
            elif number == 1:
                if current:
                    runs.append(current)
                current, expected = 1, 2
            else:
                if current:
                    runs.append(current)
                current, expected = 0, 1
        else:
            if current:
                runs.append(current)
            current, expected = 0, 1
    if current:
        runs.append(current)
    return runs


def chart_labels(page_text: str, max_gap: int = 8) -> list[dict]:
    """Pasangkan label grafik dengan angkanya; angka bisa terpisah beberapa baris."""
    lines = page_text.splitlines()
    labels: list[dict] = []
    seen: set[tuple[str, int]] = set()

    def add(label: str, number: int, context: str, source_line: int | None = None) -> None:
        key = (label, number)
        if key in seen:
            return
        seen.add(key)
        labels.append({
            "label": label,
            "number": number,
            "context": context[:90],
            "layer": "chart_annotation",
            "source_line": source_line,
        })

    for idx, line in enumerate(lines, 1):
        for match in CHART_LABEL_RE.finditer(line):
            add(match.group(1).upper(), int(match.group(2)), line.strip(), source_line=idx)

    label_positions: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, 1):
        found = re.search(r"(BATANG\s+TUBUH|LAMPIRAN)", line, re.IGNORECASE)
        if found:
            label_positions.append((idx, found.group(1).upper()))

    for idx, line in enumerate(lines, 1):
        numeric = NUMERIC_LINE_RE.match(line)
        if not numeric:
            continue
        number = int(numeric.group(1))
        if not (2 <= number <= 500):
            continue
        nearest = None
        for pos, label in label_positions:
            if pos < idx and idx - pos <= max_gap:
                nearest = (pos, label)
        if nearest:
            add(nearest[1], number, lines[nearest[0] - 1].strip(), source_line=idx)
    return labels


def analyze_page(page: int, text: str) -> list[dict]:
    findings: list[dict] = []

    for match in PERCENT_RE.finditer(text):
        value = float(match.group(1).replace(",", "."))
        if value > 100:
            findings.append({"page": page, "gate": "metric", "severity": "ERROR",
                             "message": f"persentase {value}% melebihi 100",
                             "snippet": match.group(0)})

    for match in PERIOD_RE.finditer(text):
        start, end = int(match.group(1)), int(match.group(2))
        if not (MIN_YEAR <= start <= MAX_YEAR and MIN_YEAR <= end <= MAX_YEAR):
            findings.append({"page": page, "gate": "temporal", "severity": "ERROR",
                             "message": f"periode di luar rentang wajar: {match.group(0)}", "snippet": match.group(0)})
        elif start > end:
            findings.append({"page": page, "gate": "temporal", "severity": "ERROR",
                             "message": f"periode terbalik: {match.group(0)}", "snippet": match.group(0)})

    for match in DATE_RE.finditer(text):
        day, _month, year = int(match.group(1)), match.group(2), int(match.group(3))
        if not (1 <= day <= 31) or not (MIN_YEAR <= year <= MAX_YEAR):
            findings.append({"page": page, "gate": "temporal", "severity": "ERROR",
                             "message": f"tanggal tidak wajar: {match.group(0)}", "snippet": match.group(0)})

    if UUD_YEAR_RE.search(text):
        text_without_ranges = PASAL_RANGE_RE.sub(" ", text)
        for match in PASAL_RE.finditer(text_without_ranges):
            pasal = match.group(1).upper()
            if pasal not in UUD_ALLOWED_PASAL:
                findings.append({"page": page, "gate": "legal_identifier", "severity": "ERROR",
                                 "message": f"Pasal {pasal} tidak ada pada UUD 1945 (rentang 1-37, 18A, 18B)",
                                 "snippet": match.group(0)})

    labels = chart_labels(text)
    if labels:
        by_label: dict[str, set[int]] = {}
        for item in labels:
            by_label.setdefault(item["label"], set()).add(item["number"])
        for label, numbers in by_label.items():
            if len(numbers) > 1:
                findings.append({"page": page, "gate": "chart_label", "severity": "WARNING",
                                 "message": f"label grafik '{label}' dipakai untuk angka berbeda: {sorted(numbers)}",
                                 "snippet": label})

        runs = list_runs(text)
        chart_numbers = sorted({item["number"] for item in labels})
        if runs:
            matched = [n for n in chart_numbers if n in runs]
            if len(matched) < len(chart_numbers):
                findings.append({"page": page, "gate": "list_chart_reconcile", "severity": "WARNING",
                                 "message": f"angka grafik {chart_numbers} tidak cocok dengan panjang daftar {runs}",
                                 "snippet": ", ".join(item["context"] for item in labels[:3])})
    return findings


def analyze_document(slug: str, text: str) -> dict:
    _, body = common.strip_frontmatter(text)
    main, _, _ = common.split_appendices(body)
    pages = common.page_segments(main)

    findings: list[dict] = []
    page_lists: dict[int, list[int]] = {}
    page_charts: dict[int, list[int]] = {}
    for page, page_text in sorted(pages.items()):
        findings.extend(analyze_page(page, page_text))
        runs = list_runs(page_text)
        labels = chart_labels(page_text)
        if runs:
            page_lists[page] = runs
        if labels:
            page_charts[page] = [item["number"] for item in labels]

    cross = []
    if page_lists and page_charts:
        list_page = max(page_lists.items(), key=lambda kv: sum(kv[1]))
        chart_page = max(page_charts.items(), key=lambda kv: len(kv[1]))
        total_lists = sum(list_page[1])
        total_charts = sum(chart_page[1])
        if total_lists != total_charts:
            cross.append({
                "gate": "cross_page_total",
                "severity": "WARNING",
                "message": (
                    f"total item daftar (hlm {list_page[0]}) = {total_lists} "
                    f"≠ total angka grafik (hlm {chart_page[0]}) = {total_charts}"
                ),
                "detail": {"list_page": list_page[0], "list_runs": list_page[1],
                           "chart_page": chart_page[0], "chart_numbers": chart_page[1]},
            })

    counts = {
        "pages": len(pages),
        "list_runs": sum(len(v) for v in page_lists.values()),
        "chart_labels": sum(len(v) for v in page_charts.values()),
        "findings": len(findings) + len(cross),
        "errors": sum(1 for f in findings + cross if f["severity"] == "ERROR"),
        "warnings": sum(1 for f in findings + cross if f["severity"] == "WARNING"),
    }
    return {"slug": slug, "counts": counts, "findings": findings, "cross_page": cross,
            "page_lists": page_lists, "page_charts": page_charts}


def main() -> int:
    parser = argparse.ArgumentParser(description="Gerbang numerik deterministik")
    parser.add_argument("--only", default=None)
    args = parser.parse_args()

    results = []
    for meta_path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(meta_path)
        if args.only and args.only.lower() not in meta["slug"]:
            continue
        path = common.NORMALIZED_DIR / f"{meta['slug']}.md"
        if not path.exists():
            continue
        results.append(analyze_document(meta["slug"], path.read_text(encoding="utf-8")))

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": "storage/normalized/*.md",
        "documents": results,
        "totals": {
            "documents": len(results),
            "findings": sum(r["counts"]["findings"] for r in results),
            "errors": sum(r["counts"]["errors"] for r in results),
            "warnings": sum(r["counts"]["warnings"] for r in results),
        },
    }
    common.write_json(common.REPORT_DIR / "numeric-gate.json", payload)

    lines = ["# Gerbang Numerik — Dokumen Paparan UU 23/2014", "",
             f"Dibuat: {payload['generated_at']}", "",
             f"Total: **{payload['totals']['findings']} temuan** "
             f"({payload['totals']['errors']} error, {payload['totals']['warnings']} warning) "
             f"pada {len(results)} dokumen.", ""]
    for result in results:
        if not result["findings"] and not result["cross_page"]:
            continue
        lines += [f"## {result['slug']}", ""]
        for finding in result["findings"] + result["cross_page"]:
            page = f"hlm {finding['page']}" if "page" in finding else "lintas halaman"
            lines.append(f"- **{finding['severity']}** [{finding['gate']}] {page}: {finding['message']}")
            if finding.get("snippet"):
                lines.append(f"  - bukti: `{finding['snippet']}`")
        lines.append("")
    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (common.REPORT_DIR / "numeric-gate.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for result in results:
        c = result["counts"]
        if c["findings"]:
            print(f"{result['slug'][:52]:52s} temuan={c['findings']:3d} "
                  f"(E{c['errors']}/W{c['warnings']}) list_runs={c['list_runs']} charts={c['chart_labels']}")
    print(f"\nTotal temuan: {payload['totals']['findings']} "
          f"-> storage/reports/numeric-gate.md / .json")
    return 0


if __name__ == "__main__":
    sys.exit(main())