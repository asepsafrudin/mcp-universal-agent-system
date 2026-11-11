#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_kemendukbangga_kl35.py — pulihkan lokus dua record Kemendukbangga/BKKBN.

Baseline Lampiran kode N = "PENGENDALIAN PENDUDUK DAN KELUARGA BERENCANA"
dengan sub-urusan: Pengendalian Penduduk; Keluarga Berencana (KB);
Keluarga Sejahtera; Standardisasi dan Sertifikasi.

35-001 mengusulkan perubahan nama BIDANG menjadi "Kependudukan dan Pembangunan Keluarga".
35-002 mengusulkan restrukturisasi SUB-URUSAN (5 sub-urusan baru).
Keduanya berlokus pada bidang N (bukan sub-urusan tunggal); seksi tetap K4.
K4 103 baris dan total 778 tidak berubah.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_kl_squad2.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-252-kemendukbangga-{datetime.now():%Y%m%d_%H%M%S}"
IDS = {"SARM-KL-35-001", "SARM-KL-35-002"}
BIDANG = "Pengendalian Penduduk dan Keluarga Berencana"


def patch_records(records):
    n = 0
    for rec in records:
        if rec.get("id_usulan") in IDS:
            rec["bidang_urusan"] = BIDANG
            rec["sub_bidang_urusan"] = None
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
        if row.get("id_usulan") in IDS:
            row["lokus"] = BIDANG
            row["level"] = "LAMPIRAN"
            row["lokus_status"] = None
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
    report = BASE / "storage/reports/task-252-kemendukbangga-lokus.md"
    report.write_text(
        "# Lokus Kemendukbangga/BKKBN (35-001, 35-002)\n\n"
        "**Verifikasi baseline:** kode N = PENGENDALIAN PENDUDUK DAN KELUARGA BERENCANA; "
        "sub-urusan: Pengendalian Penduduk; Keluarga Berencana (KB); Keluarga Sejahtera; "
        "Standardisasi dan Sertifikasi.\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- 35-001: perubahan nama bidang → lokus bidang N.\n"
        "- 35-002: restrukturisasi sub-urusan → lokus bidang N.\n"
        "- Seksi tetap K4 (RESTRUKTURISASI_SUBBIDANG).\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
