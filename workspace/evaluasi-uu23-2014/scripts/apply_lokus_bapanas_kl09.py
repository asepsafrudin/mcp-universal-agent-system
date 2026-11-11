#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_bapanas_kl09.py — pulihkan lokus empat record Badan Pangan Nasional.

Verifikasi baseline Lampiran: bidang PANGAN (kode I) memiliki 4 sub-urusan:
  1. Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian
  2. Penyelenggaraan Ketahanan Pangan
  3. Penanganan Kerawanan Pangan
  4. Keamanan Pangan

Record 09-002..005 masing-masing menyebut "SUB URUSAN: ..." pada pokok_masalah,
lalu mengusulkan penggabungan/peningkatan menjadi "Sub Bidang 1: Peningkatan
Ketahanan Pangan Berlandaskan Kedaulatan Dan Kemandirian Pangan".
Jadi lokus asalnya jelas; status K4 (restrukturisasi/relokasi) tetap.

K4 105 baris dan total 778 tidak berubah.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_kl_squad3.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-249-bapanas-{datetime.now():%Y%m%d_%H%M%S}"
BIDANG = "Pangan"
MAP = {
    "SARM-KL-09-002": "Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian",
    "SARM-KL-09-003": "Penyelenggaraan Ketahanan Pangan",
    "SARM-KL-09-004": "Penanganan Kerawanan Pangan",
    "SARM-KL-09-005": "Keamanan Pangan",
}


def patch_records(records):
    n = 0
    for rec in records:
        sub = MAP.get(rec.get("id_usulan"))
        if sub:
            rec["bidang_urusan"] = BIDANG
            rec["sub_bidang_urusan"] = sub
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
        sub = MAP.get(row.get("id_usulan"))
        if sub:
            row["lokus"] = f"{BIDANG} / {sub}"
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
    report = BASE / "storage/reports/task-249-bapanas-lokus.md"
    report.write_text(
        "# Lokus Badan Pangan Nasional (09-002..005)\n\n"
        "**Verifikasi baseline:** bidang PANGAN (kode I) memiliki 4 sub-urusan: "
        "Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian; Penyelenggaraan Ketahanan Pangan; "
        "Penanganan Kerawanan Pangan; Keamanan Pangan.\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- 09-002 → Pangan / Penyelenggaraan Pangan Berdasarkan Kedaulatan Dan Kemandirian\n"
        "- 09-003 → Pangan / Penyelenggaraan Ketahanan Pangan\n"
        "- 09-004 → Pangan / Penanganan Kerawanan Pangan\n"
        "- 09-005 → Pangan / Keamanan Pangan\n"
        "- Seksi tetap K4 (restrukturisasi/relokasi); C3 kini menampilkan baseline sub-urusan terkait.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
