#!/usr/bin/env python3
"""Parser tabel/kolom generik untuk atribusi hukum pada halaman paparan.

Dua pola yang dikenali tanpa peta manual:
- tabel markdown: kolom ber-header hukum (perbandingan) atau tabel amandemen
  dengan kolom "Perubahan" dan sel hukum "… Atas UU …";
- blok daftar paralel: beberapa header hukum diikuti run bernomor 1..N yang berulang.

Hasilnya berupa peta `pasal -> law_id` yang hanya memuat pasal dengan satu hukum
(yang ambigu dibuang). `context-rules.json` tetap menjadi override yang diaudit.
"""

from __future__ import annotations

import re

from legal_citations import extract_law_refs, extract_pasal_refs
from legal_lookup import law_status

TABLE_LINE = re.compile(r"^\s*\|.*\|\s*$")
SEPARATOR = re.compile(r"^\s*\|?\s*:?-{2,}")
ITEM = re.compile(r"(?:(?<=^)|(?<=\s))(\d{1,2})\.\s")
TARGET_HEADER = re.compile(r"perubahan|ketentuan|pasal|muatan", re.IGNORECASE)
LAW_HEADER = re.compile(r"ruu|usul|hukum|peraturan|undang", re.IGNORECASE)


def parse_tables(text: str) -> list[dict]:
    """Ambil tabel markdown (header + baris) dari satu halaman."""
    lines = (text or "").splitlines()
    found: list[dict] = []
    index = 0
    while index < len(lines):
        if not TABLE_LINE.match(lines[index]):
            index += 1
            continue
        block: list[str] = []
        while index < len(lines) and TABLE_LINE.match(lines[index]):
            block.append(lines[index])
            index += 1
        if len(block) < 3 or not SEPARATOR.match(block[1]):
            continue
        found.append({
            "headers": _cells(block[0]),
            "rows": [_cells(line) for line in block[2:]],
        })
    return found


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _known_law(registry: dict, ref) -> str | None:
    status = law_status(registry, ref.jenis, ref.nomor, ref.tahun)
    return status["law_id"] if status["status"] == "PASAL_LEVEL" else None


def _add_vote(votes: dict[str, dict[str, int]], pasal: str, law: str | None) -> None:
    if not law:
        return
    votes.setdefault(pasal, {}).setdefault(law, 0)
    votes[pasal][law] += 1


def _resolved(votes: dict[str, dict[str, int]]) -> dict[str, str]:
    return {pasal: next(iter(laws)) for pasal, laws in votes.items() if len(laws) == 1}


def table_pasal_map(registry: dict, text: str) -> dict[str, str]:
    votes: dict[str, dict[str, int]] = {}
    for table in parse_tables(text):
        headers = table["headers"]
        target_cols = [index for index, header in enumerate(headers) if TARGET_HEADER.search(header)]
        law_cols = [index for index, header in enumerate(headers) if LAW_HEADER.search(header)]
        column_laws: dict[int, str] = {}
        for index, header in enumerate(headers):
            laws = [law for law in (_known_law(registry, ref) for ref in extract_law_refs(header)) if law]
            if len(laws) == 1:
                column_laws[index] = laws[0]
        if len(column_laws) >= 2:
            for row in table["rows"]:
                for index, law in column_laws.items():
                    if index < len(row):
                        for pasal in extract_pasal_refs(row[index]):
                            _add_vote(votes, pasal.pasal, law)
            continue
        if not target_cols or not law_cols:
            continue
        row_targets: list[str | None] = []
        for row in table["rows"]:
            law_cell = " ".join(row[index] for index in law_cols if index < len(row))
            target_cell = " ".join(row[index] for index in target_cols if index < len(row))
            tail = law_cell.split("Atas")[-1] if "Atas" in law_cell else ""
            candidates = [_known_law(registry, ref) for ref in extract_law_refs(tail)]
            candidates += [_known_law(registry, ref) for ref in extract_law_refs(target_cell)]
            candidates = [law for law in candidates if law]
            row_targets.append(candidates[-1] if candidates else None)
        counts: dict[str, int] = {}
        for target in row_targets:
            if target:
                counts[target] = counts.get(target, 0) + 1
        if not counts:
            continue
        dominant = max(counts, key=counts.get)
        if list(counts.values()).count(counts[dominant]) > 1:
            continue
        for row, target in zip(table["rows"], row_targets):
            target = target or dominant
            for index in target_cols:
                if index < len(row):
                    for pasal in extract_pasal_refs(row[index]):
                        _add_vote(votes, pasal.pasal, target)
    return _resolved(votes)


def list_pasal_map(registry: dict, text: str) -> dict[str, str]:
    """Blok daftar paralel: header hukum diikuti run bernomor yang berulang."""
    items = list(ITEM.finditer(text or ""))
    if len(items) < 4:
        return {}
    laws = [
        law for law in (
            _known_law(registry, ref) for ref in extract_law_refs(text[: items[0].start()])
        ) if law
    ]
    if len(laws) < 2:
        return {}
    runs: list[tuple[int, int]] = []
    start = items[0].start()
    previous = int(items[0].group(1))
    for match in items[1:]:
        number = int(match.group(1))
        if number <= previous:
            runs.append((start, match.start()))
            start = match.start()
        previous = number
    runs.append((start, len(text or "")))
    if len(runs) != len(laws):
        return {}
    votes: dict[str, dict[str, int]] = {}
    for (begin, end), law in zip(runs, laws):
        for pasal in extract_pasal_refs(text[begin:end]):
            _add_vote(votes, pasal.pasal, law)
    return _resolved(votes)


def structural_pasal_map(registry: dict, text: str) -> dict[str, str]:
    """Gabungkan hasil tabel dan daftar; pasal yang bertentangan dibuang."""
    merged = table_pasal_map(registry, text)
    for pasal, law in list_pasal_map(registry, text).items():
        if pasal in merged and merged[pasal] != law:
            merged.pop(pasal)
        else:
            merged[pasal] = law
    return merged
