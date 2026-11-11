#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""remediate_fragmen_fase1.py — TASK-219 Fase 1: higiene kontaminasi tabel & PII.

Menangani 3 record hasil audit `audit_fragmen_lanjutan.py`:
  - SARM-KL-26-003 : tabel daftar nama tim penyusun + NIP menempel di field
  - SARM-KL-30-005 : seluruh tabel markdown menjadi nilai field
  - SARM-KL-30-006 : idem

Transformasi bersifat deterministik (tanpa mengarang teks): hanya memotong bagian
lampiran administratif dan mengubah sel tabel menjadi teks berlabel.

Pemakaian:
    .venv/bin/python .../remediate_fragmen_fase1.py            # dry-run (default)
    .venv/bin/python .../remediate_fragmen_fase1.py --apply    # tulis + backup
"""

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
MASTER = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP_DIR = ROOT / "storage/backups"
FIELDS = ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru")
NIP_RE = re.compile(r"\b\d{18}\b")
TABLE_LINE = re.compile(r"^\s*\|")
SEPARATOR = re.compile(r"^\s*\|?[\s:\-|]+\|?\s*$")


def target_files():
    """Master (JSON+JSONL) dan seluruh batch — master dikompilasi dari batch."""
    files = [MASTER, MASTER_JSONL]
    files += sorted(JSON_DIR.glob("batch_*.jsonl"))
    return [p for p in files if p.exists()]


def load(path):
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8")), "list"
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()], "jsonl"


def dump(path, records, kind):
    if kind == "list":
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def cut_attachment(value: str) -> str:
    """Buang lampiran administratif (tabel nama tim) beserta penanda halamannya."""
    match = re.search(r"LAMPIRAN\s+SURAT", value or "", re.IGNORECASE)
    if not match:
        return value
    head = value[:match.start()]
    marker = re.search(
        r"(?:^|\n)(?:---\s*\n+)?#+[^\n]*Halaman\s+\d+[^\n]*\n", head, re.IGNORECASE)
    return head[:marker.start()].rstrip() if marker else head.rstrip()


def split_cells(line: str):
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [c.strip() for c in body.split("|")]


def table_to_text(value: str) -> str:
    """Ubah satu tabel markdown (header + baris data) menjadi teks berlabel."""
    lines = (value or "").replace("\r\n", "\n").split("\n")
    table_idx = [i for i, ln in enumerate(lines) if TABLE_LINE.match(ln)]
    if not table_idx:
        return value
    start, end = table_idx[0], table_idx[-1]
    header = split_cells(lines[start])
    data = [split_cells(ln) for ln in lines[start:end + 1]
            if TABLE_LINE.match(ln) and not SEPARATOR.match(ln)][1:]

    blocks = []
    for cells in data:
        parts = []
        label = cells[1] if len(cells) > 1 and cells[1] else (cells[0] if cells else "")
        if label:
            parts.append(label)
        for col in range(2, min(len(header), len(cells))):
            if cells[col]:
                parts.append(f"{header[col]}: {cells[col]}")
        blocks.append("\n".join(parts))

    remainder = "\n".join(lines[end + 1:]).strip()
    text = "\n\n".join(b for b in blocks if b)
    if remainder:
        text = f"{text}\n\n{remainder}" if text else remainder
    return text.strip()


TRANSFORMS = {
    "SARM-KL-26-003": {f: cut_attachment for f in FIELDS},
    "SARM-KL-30-005": {f: table_to_text for f in FIELDS},
    "SARM-KL-30-006": {f: table_to_text for f in FIELDS},
}


def main():
    parser = argparse.ArgumentParser(description="TASK-219 Fase 1 — higiene kontaminasi tabel & PII")
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (backup otomatis)")
    args = parser.parse_args()

    datasets = {}
    changes = []
    for path in target_files():
        records, kind = load(path)
        datasets[path] = (records, kind)
        for rec in records:
            per_field = TRANSFORMS.get(rec.get("id_usulan"))
            if not per_field:
                continue
            for field, fn in per_field.items():
                before = rec.get(field) or ""
                after = fn(before)
                if after != before:
                    changes.append((path.name, rec["id_usulan"], field, before, after))

    print(f"berkas diperiksa : {', '.join(p.name for p in datasets)}")
    print(f"perubahan        : {len(changes)} field\n")
    for fname, rid, field, before, after in changes:
        print(f"[{fname}] {rid} · {field}: {len(before)} → {len(after)} char "
              f"(pipe {before.count('|')} → {after.count('|')})")
    pii_before = sum(len(NIP_RE.findall(json.dumps(recs, ensure_ascii=False)))
                     for recs, _ in datasets.values())
    print(f"\nPII 18-digit di seluruh dataset (sebelum): {pii_before}")

    if not args.apply:
        print("\n[dry-run] tidak ada file yang ditulis. Jalankan ulang dengan --apply.")
        return 0

    if not changes:
        print("\nTidak ada perubahan; dataset sudah bersih.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_DIR / f"task-219-fase1-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    for path in datasets:
        shutil.copy2(path, backup / path.name)

    for path, (records, _) in datasets.items():
        for rec in records:
            per_field = TRANSFORMS.get(rec.get("id_usulan"))
            if not per_field:
                continue
            for field, fn in per_field.items():
                rec[field] = fn(rec.get(field) or "")

    leftover = []
    for records, kind in datasets.values():
        leftover += NIP_RE.findall(json.dumps(records, ensure_ascii=False))
    if leftover:
        print(f"!! masih ada NIP: {sorted(set(leftover))} — penulisan dibatalkan")
        return 1

    for path, (records, kind) in datasets.items():
        dump(path, records, kind)

    print(f"\n✅ diterapkan: {len(changes)} field pada {len(datasets)} berkas · backup {backup}")
    print(f"PII 18-digit di seluruh dataset (sesudah): {len(leftover)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
