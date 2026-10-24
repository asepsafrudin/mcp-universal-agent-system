#!/usr/bin/env python3
"""Pindai rujukan hukum pada dokumen L0 dan kartu L3, lalu tulis laporan.

Contoh:
    python validate_citations.py \
        --registry storage/legal/registry.json \
        --documents storage/normalized \
        --semantic storage/semantic \
        --out storage/reports/reference-validation.md \
        --json-out storage/reports/reference-validation.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from legal_citations import extract_law_refs, extract_pasal_refs, validate_text
from legal_core import strip_frontmatter
from legal_tables import structural_pasal_map

PAGE_RE = re.compile(r"^<!--\s*halaman\s+(\d+)\s*-->$")


def split_appendices(body: str) -> str:
    for marker in ("\n## Lampiran OCR", "\n## Lampiran Vision"):
        body = body.split(marker, 1)[0]
    return body


def page_segments(body: str) -> dict[int, str]:
    pages: dict[int, list[str]] = {}
    current: int | None = None
    for line in body.splitlines():
        match = PAGE_RE.match(line.strip())
        if match:
            current = int(match.group(1))
            pages.setdefault(current, [])
            continue
        if current is not None:
            pages[current].append(line)
    return {page: "\n".join(lines) for page, lines in pages.items()}


def card_text(card: dict) -> str:
    parts = [str(card.get("judul", "")), str(card.get("inti_pesan", ""))]
    parts += [str(item) for item in card.get("poin", []) or []]
    for item in card.get("data", []) or []:
        if isinstance(item, dict):
            parts.append(str(item.get("nilai", "")))
            parts.append(str(item.get("konteks", "")))
    for item in card.get("anomali", []) or []:
        if isinstance(item, dict):
            parts.append(str(item.get("deskripsi", "")))
    parts += [str(quote) for quote in card.get("kutipan", []) or []]
    parts += [str(quote) for quote in card.get("parafrase", []) or []]
    return "\n".join(parts)


def snippet(text: str, finding: dict, width: int = 90) -> str:
    span = (finding.get("citation") or {}).get("span") or [0, 0]
    start, end = max(0, span[0] - width), min(len(text), span[1] + width)
    return " ".join(text[start:end].split())


def apply_errata(text: str, source: str, page: int | None, entries: list[dict]) -> tuple[str, list[dict]]:
    corrected = text
    findings: list[dict] = []
    for entry in entries:
        documents = entry.get("documents") or []
        pages = entry.get("pages")
        if documents and source not in documents:
            continue
        if pages and page not in pages:
            continue
        wrong = entry.get("wrong")
        right = entry.get("correct")
        if not wrong or not right or wrong not in corrected:
            continue
        index = corrected.find(wrong)
        corrected = corrected.replace(wrong, right)
        findings.append({
            "gate": "legal_citation",
            "severity": "INFO",
            "code": "ERRATA_TERKOREKSI",
            "message": f"{entry.get('id', 'ERR')}: '{wrong}' dikoreksi menjadi '{right}'",
            "errata_id": entry.get("id"),
            "citation": {
                "raw": wrong,
                "span": [index, index + len(wrong)],
                "attribution": "errata",
            },
        })
    return corrected, findings


def context_for(source: str, page: int | None, rules: list[dict]) -> tuple[str | None, dict[str, str] | None]:
    """Aturan paling spesifik menang: aturan halaman mengalahkan default dokumen."""
    best: dict | None = None
    best_score = -1
    for rule in rules:
        documents = rule.get("documents") or []
        pages = rule.get("pages")
        if documents and source not in documents:
            continue
        if pages and page not in pages:
            continue
        score = 1 if pages else 0
        if score > best_score:
            best, best_score = rule, score
            if score == 1:
                break
    if best is None:
        return None, None
    return best.get("default_law"), best.get("pasal_map")


def scan_text(registry: dict, source: str, page: int | None, label: str, text: str,
              errata: list[dict], context_rules: list[dict] | None = None) -> tuple[int, list[dict]]:
    corrected, errata_findings = apply_errata(text, source, page, errata)
    default_law, pasal_map = context_for(source, page, context_rules or [])
    merged_map = structural_pasal_map(registry, corrected)
    merged_map.update(pasal_map or {})
    citations = len(extract_law_refs(corrected)) + len(extract_pasal_refs(corrected))
    findings = errata_findings + validate_text(registry, corrected, default_law, merged_map)
    for finding in findings:
        finding["source"] = label
        finding["snippet"] = snippet(corrected, finding)
    return citations, findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validasi rujukan hukum L0/L3")
    parser.add_argument("--registry", required=True)
    parser.add_argument("--documents", default=None, help="Direktori markdown L0/normalized")
    parser.add_argument("--semantic", default=None, help="Direktori sidecar kartu L3")
    parser.add_argument("--errata", default=None, help="File errata rujukan (JSON)")
    parser.add_argument("--context-rules", default=None, help="Aturan konteks tabel/kartu (JSON)")
    parser.add_argument("--out", required=True)
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--max-findings", type=int, default=200)
    parser.add_argument("--fail-on", choices=["none", "warning", "error"], default="none")
    args = parser.parse_args()

    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    errata_entries: list[dict] = []
    if args.errata and Path(args.errata).exists():
        errata_entries = json.loads(Path(args.errata).read_text(encoding="utf-8")).get("entries", [])
    context_rules: list[dict] = []
    if args.context_rules and Path(args.context_rules).exists():
        context_rules = json.loads(Path(args.context_rules).read_text(encoding="utf-8")).get("rules", [])
    findings: list[dict] = []
    per_source: dict[str, dict] = defaultdict(
        lambda: {"pages": 0, "citations": 0, "errors": 0, "warnings": 0, "infos": 0}
    )
    total_citations = 0

    if args.documents:
        for path in sorted(Path(args.documents).glob("*.md")):
            text = path.read_text(encoding="utf-8")
            _, body = strip_frontmatter(text)
            pages = page_segments(split_appendices(body))
            for page, page_text in pages.items():
                label = f"{path.stem} hlm {page}"
                citations, page_findings = scan_text(
                    registry, path.stem, page, label, page_text, errata_entries, context_rules
                )
                total_citations += citations
                stats = per_source[path.stem]
                stats["pages"] += 1
                stats["citations"] += citations
                for finding in page_findings:
                    key = {"ERROR": "errors", "WARNING": "warnings", "INFO": "infos"}.get(finding["severity"], "warnings")
                    stats[key] += 1
                findings.extend(page_findings)

    if args.semantic:
        for path in sorted(Path(args.semantic).glob("*.json")):
            sidecar = json.loads(path.read_text(encoding="utf-8"))
            slug = sidecar.get("slug") or path.stem
            for key, entry in (sidecar.get("model_cards") or {}).items():
                card = entry.get("card")
                if not isinstance(card, dict):
                    continue
                label = f"{slug} kartu hlm {key}"
                citations, card_findings = scan_text(
                    registry, slug, int(key), label, card_text(card), errata_entries, context_rules
                )
                total_citations += citations
                stats = per_source[slug]
                stats["cards"] = stats.get("cards", 0) + 1
                stats["citations"] += citations
                for finding in card_findings:
                    key = {"ERROR": "errors", "WARNING": "warnings", "INFO": "infos"}.get(finding["severity"], "warnings")
                    stats[key] += 1
                findings.extend(card_findings)

    by_code = Counter(finding["code"] for finding in findings)
    by_severity = Counter(finding["severity"] for finding in findings)

    lines = [
        "# Validasi Rujukan Hukum",
        "",
        f"Dibuat: {time.strftime('%Y-%m-%dT%H:%M:%S')}",
        "",
        "Mesin: `legal_citations` (parser sitasi → atribusi → resolver).",
        "ERROR = pasal tidak ada pada hukum yang pasti; WARNING = hukum belum terdaftar,",
        "pasal belum dapat divalidasi, konteks ambigu, atau pasal dicabut; INFO = errata diterapkan.",
        "",
        "## Ringkasan",
        "",
        f"- Sumber dipindai: **{len(per_source)}**",
        f"- Sitasi ditemukan: **{total_citations}**",
        f"- Temuan: **{len(findings)}** ({by_severity.get('ERROR', 0)} ERROR, "
        f"{by_severity.get('WARNING', 0)} WARNING, {by_severity.get('INFO', 0)} INFO)",
        "",
        "| Kode | Jumlah |",
        "| :--- | ---: |",
    ]
    for code, count in by_code.most_common():
        lines.append(f"| {code} | {count} |")

    lines += ["", "## Per Sumber", "", "| Sumber | Halaman/Kartu | Sitasi | ERROR | WARNING | INFO |",
              "| :--- | ---: | ---: | ---: | ---: | ---: |"]
    for slug, stats in sorted(per_source.items(), key=lambda item: -(item[1]["errors"] + item[1]["warnings"])):
        units = stats["pages"] + stats.get("cards", 0)
        lines.append(f"| {slug} | {units} | {stats['citations']} | {stats['errors']} | "
                     f"{stats['warnings']} | {stats.get('infos', 0)} |")

    lines += ["", "## Temuan", ""]
    if not findings:
        lines.append("Tidak ada temuan.")
    for finding in findings[: args.max_findings]:
        citation = finding.get("citation") or {}
        lines.append(
            f"- **{finding['severity']}** `{finding['code']}` — {finding['message']} "
            f"[{finding['source']}]"
        )
        if citation.get("raw"):
            lines.append(f"  - sitasi: `{citation['raw']}` (atribusi: {citation.get('attribution', '-')})")
        if finding.get("snippet"):
            lines.append(f"  - konteks: …{finding['snippet']}…")
    if len(findings) > args.max_findings:
        lines.append(f"- … {len(findings) - args.max_findings} temuan lain (lihat JSON).")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if args.json_out:
        payload = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "summary": {
                "sources": len(per_source),
                "citations": total_citations,
                "findings": len(findings),
                "by_severity": dict(by_severity),
                "by_code": dict(by_code),
            },
            "per_source": per_source,
            "findings": findings,
        }
        json_out = Path(args.json_out)
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"✅ validasi rujukan: {total_citations} sitasi, {len(findings)} temuan "
          f"({by_severity.get('ERROR', 0)} ERROR, {by_severity.get('WARNING', 0)} WARNING, "
          f"{by_severity.get('INFO', 0)} INFO)")
    print(f"   laporan -> {out}")
    if args.fail_on == "error" and by_severity.get("ERROR"):
        return 1
    if args.fail_on == "warning" and (by_severity.get("ERROR") or by_severity.get("WARNING")):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
