#!/usr/bin/env python3
"""Bangun digest L3 deterministik dari seluruh kartu semantik.

Keluaran: storage/reports/l3-digest.md — bahan navigasi untuk sintesis tematik.
Tidak memanggil model dan tidak menilai kebenaran substansi.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import common

OUT = common.REPORT_DIR / "l3-digest.md"


def main() -> int:
    semantic_dir = common.PROJECT / "storage" / "semantic"
    sidecars = sorted(semantic_dir.glob("*.json"))
    if not sidecars:
        print("❌ belum ada sidecar semantik")
        return 1

    lines = [
        "# Digest L3 — Bahan Navigasi Sintesis",
        "",
        "Digest deterministik dari kartu L3. Temuan verifikasi dipertahankan apa adanya;",
        "kutipan yang tidak verbatim dipisahkan menjadi `parafrase` dan tidak boleh dipakai",
        "sebagai bukti. Kartu bukan kutipan resmi dan tidak otoritatif.",
        "",
    ]
    total_cards = 0
    total_findings = Counter()
    total_status = Counter()
    rows: list[tuple[str, int, int]] = []

    for path in sidecars:
        sidecar = common.read_json(path)
        slug = sidecar.get("slug") or path.stem
        cards = sidecar.get("model_cards") or {}
        entries = [(int(key), cards[key]) for key in sorted(cards, key=lambda value: int(value))]
        valid = [(page, entry) for page, entry in entries if isinstance(entry.get("card"), dict)]
        if not valid:
            continue
        findings_count = sum(len(entry.get("findings") or []) for _, entry in valid)
        total_cards += len(valid)
        for _, entry in valid:
            for finding in entry.get("findings") or []:
                total_findings[finding.get("severity", "?")] += 1
            total_status[entry.get("status_verifikasi") or "belum diverifikasi"] += 1
        rows.append((slug, len(valid), findings_count))

        lines += [f"## {slug}", ""]
        for page, entry in valid:
            card = entry["card"]
            findings = entry.get("findings") or []
            severity = Counter(finding.get("severity", "?") for finding in findings)
            lines.append(f"### hlm {page} — {str(card.get('judul', '')).strip()[:120]}")
            if card.get("inti_pesan"):
                lines.append(f"- Inti: {str(card['inti_pesan']).strip()}")
            points = [str(item).strip() for item in (card.get("poin") or []) if str(item).strip()]
            if points:
                lines.append("- Poin:")
                lines += [f"  - {point}" for point in points]
            data = card.get("data") or []
            if data:
                lines.append("- Data:")
                for item in data:
                    if isinstance(item, dict):
                        lines.append(f"  - {item.get('nilai', '')}: {item.get('konteks', '')}")
            anomalies = card.get("anomali") or []
            if anomalies:
                lines.append("- Anomali:")
                for item in anomalies:
                    if isinstance(item, dict):
                        lines.append(f"  - [{item.get('jenis', '?')}] {item.get('deskripsi', '')}")
            if findings:
                lines.append(
                    f"- Temuan: {severity.get('ERROR', 0)} ERROR, {severity.get('WARNING', 0)} WARNING"
                )
            parafrase = card.get("parafrase") or []
            if parafrase:
                lines.append(f"- Parafrase: {len(parafrase)} (bukan kutipan verbatim)")
            lines.append("")

    lines += [
        "## Ringkasan",
        "",
        f"- Kartu: **{total_cards}**",
        f"- Status: **{total_status.get('terverifikasi', 0)} terverifikasi**, "
        f"**{total_status.get('draft', 0)} draft**",
        f"- Temuan: **{total_findings.get('ERROR', 0)} ERROR**, "
        f"**{total_findings.get('WARNING', 0)} WARNING**, **{total_findings.get('INFO', 0)} INFO**",
        "",
        "| Dokumen | Kartu | Temuan |",
        "| :--- | ---: | ---: |",
    ]
    for slug, cards_count, findings_count in sorted(rows, key=lambda item: -item[2]):
        lines.append(f"| {slug} | {cards_count} | {findings_count} |")

    common.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"✅ digest -> {OUT.relative_to(common.PROJECT)} ({total_cards} kartu)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
