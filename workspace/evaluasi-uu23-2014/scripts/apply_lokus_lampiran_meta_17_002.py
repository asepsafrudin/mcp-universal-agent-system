#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_lampiran_meta_17_002.py — lokus Lampiran lintas bidang untuk 17-002.

SARM-KL-17-002 (Bappenas) memuat usulan perubahan Lampiran UU 23/2014 yang
menyentuh 20 urusan (16 bidang baseline disebut eksplisit). Tidak ada satu bidang
yang bisa mewakili, sehingga lokus ditetapkan di tingkat Lampiran (meta).
Karena isinya kumpulan rekomendasi, record dipindahkan dari K4 ke K2 dengan
reason REKOMENDASI_LAMPIRAN.

K2 121→122, K4 101→100; total tetap 778.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_kl_squad4.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-254-lampiran-meta-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-KL-17-002"
LOKUS = "Lampiran UU 23/2014 — Pembagian Urusan Pemerintahan (Lintas Bidang)"


def patch_records(records):
    n = 0
    for rec in records:
        if rec.get("id_usulan") == RID:
            rec["target_uu23"] = "LAMPIRAN_URUSAN"
            n += 1
    return n


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_records(rows)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_records(rows)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for row in rows:
        if row.get("id_usulan") == RID:
            row.update({"section": "K2_KAJIAN_PERMASALAHAN",
                        "presentasi": "K2_KAJIAN_PERMASALAHAN",
                        "reason": "REKOMENDASI_LAMPIRAN", "alasan": "REKOMENDASI_LAMPIRAN",
                        "badge": None, "lokus": LOKUS, "level": "LAMPIRAN",
                        "lokus_status": "LOKUS_META"})
            n += 1
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH, MASTER_JSON, MASTER_JSONL, STRICT):
        shutil.copy2(path, BACKUP / path.name)
    result = {
        "batch": patch_jsonl(BATCH),
        "master_json": patch_master_json(MASTER_JSON),
        "master_jsonl": patch_jsonl(MASTER_JSONL),
        "strict": patch_strict(STRICT),
    }
    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    from collections import Counter
    counts = Counter(r["section"] for r in rows)
    print("Backup:", BACKUP)
    print("Perubahan:", json.dumps(result))
    print("Seksi:", dict(counts), "| total:", len(rows))
    report = BASE / "storage/reports/task-254-lampiran-meta-17-002.md"
    report.write_text(
        "# Lokus Lampiran Lintas Bidang — SARM-KL-17-002\n\n"
        "**Bukti:** teks 8.122 karakter; 20 urusan disebut; 16 bidang baseline eksplisit.\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        f"- Lokus: `{LOKUS}` (jenis `lampiran-meta`).\n"
        "- Pindah K4 → K2, reason REKOMENDASI_LAMPIRAN.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
