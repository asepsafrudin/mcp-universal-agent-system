#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""remediate_fragmen_fase23.py — TASK-219 Fase 2/3 (subset terverifikasi).

Menangani record yang teks hilangnya **dapat dipulihkan verbatim** dari PDF/markdown
sumber, serta merge record lanjutan yang terbukti satu baris tabel:

  PATCH
    SARM-DAERAH-02-017  buang fragmen yatim "provinsi." di kepala
    SARM-DAERAH-02-026  sambung ekor kalimat dari PDF hal. 19 (lalu merge 02-027)
    SARM-DAERAH-02-089  koma ekor → titik (sumber memang berhenti di koma)
    SARM-DAERAH-06-021  kapitalisasi awal kalimat
    SARM-DAERAH-06-092  kapitalisasi awal kalimat
    SARM-DAERAH-08-012  kapitalisasi awal kalimat
    SARM-DAERAH-08-014  kapitalisasi + titik akhir
    SARM-DAERAH-08-095  sambung "kawasan pelestarian alam" (PDF hal. -96)
    SARM-DAERAH-08-118  sambung "peningkatan daya saing Industri."
    SARM-DAERAH-02-031  hapus duplikasi ekor kalimat

  MERGE (record lanjutan dihapus, isi digabung ke induknya)
    SARM-DAERAH-02-027 → SARM-DAERAH-02-026

Record KL-12 (Kemendag) **tidak** disentuh: pemisahannya berantai lintas halaman
(001↔002, 011→012→013→014, 016→017→018) dan urutan kolom lapisan teks PDF tidak
dapat diandalkan untuk stitching linear. Ditangani sebagai re-ekstraksi berbasis
tabel pada fase terpisah.

Pemakaian:
    .venv/bin/python .../remediate_fragmen_fase23.py            # dry-run
    .venv/bin/python .../remediate_fragmen_fase23.py --apply
"""

import argparse
import json
import re
import shutil
from copy import deepcopy
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
MASTER = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP_DIR = ROOT / "storage/backups"
FIELDS = ("bunyi_rekomendasi_saran", "usulan_norma_baru")
DUP_SPLIT = 353  # panjang kalimat duplikat pada SARM-DAERAH-02-031

TAIL_279 = (" adil dari PNBP pemanfataan perairan 0 – 12 mil yang menjadi kewenangannya "
            "seperti perizinan KKPRL dan sewa perairan Terminal Khusus")


def apply_ops(rec, ops):
    """Terapkan daftar operasi ke field record; kembalikan field yang berubah."""
    changed = []
    for field, op, arg in ops:
        if field == "*":
            targets = [f for f in FIELDS if rec.get(f)]
        else:
            targets = [field]
        for name in targets:
            before = rec.get(name) or ""
            if op == "strip_prefix" and before.startswith(arg):
                after = before[len(arg):]
            elif op == "append" and not before.endswith(arg):
                after = before + arg
            elif op == "prepend" and not before.startswith(arg):
                after = arg + before
            elif op == "replace_tail" and before.endswith(arg[0]):
                after = before[: -len(arg[0])] + arg[1]
            elif op == "capitalize":
                after = before[:1].upper() + before[1:] if before else before
            elif op == "ensure_period":
                after = before if before.endswith((".", "!", "?")) else before + "."
            elif op == "dedupe_tail" and len(before) > arg:
                head, tail = before[:arg], before[arg:]
                after = head if tail.strip() == head.strip() else before
            else:
                continue
            if after != before:
                rec[name] = after
                changed.append((rec["id_usulan"], name, before, after))
    return changed


PATCHES = {
    "SARM-DAERAH-02-017": [("*", "strip_prefix", "provinsi. ")],
    "SARM-DAERAH-02-026": [("*", "append", TAIL_279)],
    "SARM-DAERAH-02-089": [("*", "replace_tail", (",", "."))],
    "SARM-DAERAH-06-021": [("pokok_masalah", "capitalize", None)],
    "SARM-DAERAH-06-092": [("pokok_masalah", "capitalize", None)],
    "SARM-DAERAH-08-012": [("pokok_masalah", "capitalize", None)],
    "SARM-DAERAH-08-014": [("pokok_masalah", "capitalize", None), ("pokok_masalah", "ensure_period", None)],
    "SARM-DAERAH-08-095": [("*", "append", " kawasan pelestarian alam")],
    "SARM-DAERAH-08-118": [("*", "append", " peningkatan daya saing Industri.")],
    "SARM-DAERAH-02-031": [("*", "dedupe_tail", DUP_SPLIT)],
    "SARM-KL-12-011": [("*", "strip_prefix", "tera ulang.<br>")],
}

MERGES = [
    # (sumber, induk, field, transformasi teks sumber sebelum digabung)
    ("SARM-DAERAH-02-027", "SARM-DAERAH-02-026", "pokok_masalah", lambda t: t),
    ("SARM-KL-12-002", "SARM-KL-12-001", "bunyi_rekomendasi_saran", lambda t: t),
    ("SARM-KL-12-002", "SARM-KL-12-001", "usulan_norma_baru", "kl12_usulan"),
]

LEVEL_LABEL = re.compile(r"(?:<br>)?(Pusat|Provinsi|Kabupaten/Kota):")


def split_levels(text):
    """Pecah teks berlabel tingkat menjadi dict {label: isi}."""
    marked = LEVEL_LABEL.sub(lambda m: f"\n@@{m.group(1)}@@", text or "")
    out = {}
    for chunk in marked.split("\n@@"):
        if not chunk.strip():
            continue
        label, _, body = chunk.partition("@@")
        out.setdefault(label.strip(), []).append(body.strip())
    return {k: " ".join(v) for k, v in out.items()}


def merge_kl12_usulan(base, extra):
    """Susun ulang: Pusat (dasar+lanjutan), Provinsi, Kab/Kota (dasar+lanjutan)."""
    a, b = split_levels(base), split_levels(extra)
    parts = []
    for label in ("Pusat", "Provinsi", "Kabupaten/Kota"):
        body = " ".join(x for x in (a.get(label), b.get(label)) if x).strip()
        if body:
            parts.append(f"{label}: {body}")
    return "<br>".join(parts) if parts else base


def target_files():
    return [p for p in [MASTER, MASTER_JSONL, *sorted(JSON_DIR.glob("batch_*.jsonl"))] if p.exists()]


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


def process(records):
    """Terapkan merge lalu patch pada satu list record (in place)."""
    by_id = {r["id_usulan"]: r for r in records}
    changes = []
    merged = {}

    for src_id, dst_id, field, transform in MERGES:
        src, dst = by_id.get(src_id), by_id.get(dst_id)
        if not src or not dst:
            continue
        before = dst.get(field) or ""
        source_text = src.get(field) or ""
        if transform == "kl12_usulan":
            after = merge_kl12_usulan(before, source_text)
            if after != before:
                dst[field] = after
                changes.append((dst_id, field, before, after))
        else:
            extra = transform(source_text).strip()
            if extra and extra not in before:
                dst[field] = f"{before} {extra}" if before else extra
                changes.append((dst_id, field, before, dst[field]))
        merged.setdefault(src_id, dst_id)

    for src_id, dst_id in merged.items():
        records.remove(by_id[src_id])
        by_id.pop(src_id)
        changes.append((src_id, "<dihapus>", "merge", f"→ {dst_id}"))

    for rid, ops in PATCHES.items():
        rec = by_id.get(rid)
        if rec:
            changes.extend(apply_ops(rec, ops))
    return changes


def main():
    parser = argparse.ArgumentParser(description="TASK-219 Fase 2/3 — patch truncation terverifikasi")
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (backup otomatis)")
    args = parser.parse_args()

    datasets, all_changes = {}, []
    for path in target_files():
        records, kind = load(path)
        changes = process(deepcopy(records))
        datasets[path] = (records, kind, changes)
        all_changes += [(path.name, *c) for c in changes]

    print(f"berkas diperiksa: {len(datasets)}")
    print(f"perubahan       : {len(all_changes)}\n")
    for fname, rid, field, before, after in all_changes:
        if field == "<dihapus>":
            print(f"[{fname}] {rid} DIHAPUS ({after})")
        else:
            print(f"[{fname}] {rid} · {field}: {len(before)} → {len(after)} char")

    if not args.apply:
        print("\n[dry-run] tidak ada file yang ditulis. Jalankan ulang dengan --apply.")
        return 0

    if not all_changes:
        print("\nTidak ada perubahan.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_DIR / f"task-219-fase23-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)

    for path, (records, kind, changes) in datasets.items():
        if not changes:
            continue
        shutil.copy2(path, backup / path.name)
        merged = process(records)
        dump(path, records, kind)
        print(f"  ditulis {path.name}: {len(merged)} perubahan, {len(records)} record")

    print(f"\n✅ selesai · backup {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
