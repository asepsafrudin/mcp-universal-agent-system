#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_lampiran_meta_14_034.py — beri lokus Lampiran (meta) pada 14-034.

SARM-DAERAH-14-034 (Gunungkidul) mengangkat inkonsistensi nomenklatur
"SUB URUSAN"/"SUB BIDANG" di seluruh Lampiran UU 23/2014. Karena berlaku
lintas bidang, lokusnya adalah Lampiran secara keseluruhan, bukan bidang tunggal.

Perbaikan: target=LAMPIRAN_URUSAN; peta strict pindah ke K2 dengan lokus
"Lampiran UU 23/2014 — Nomenklatur Sub-Urusan/Sub-Bidang" (jenis lampiran-meta).
K2 117→118, K4 106→105; total tetap 778.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_daerah_squad5.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-248-lampiran-meta-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-DAERAH-14-034"
LOKUS = "Lampiran UU 23/2014 — Nomenklatur Sub-Urusan/Sub-Bidang"
REASON = "PERLU_KOREKSI_LAMPIRAN"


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
                        "reason": REASON, "alasan": REASON, "badge": None,
                        "lokus": LOKUS, "level": "LAMPIRAN",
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
    report = BASE / "storage/reports/task-248-lampiran-meta-14-034.md"
    report.write_text(
        "# Lokus Lampiran Meta — SARM-DAERAH-14-034\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        f"- Lokus: `{LOKUS}` (jenis `lampiran-meta`).\n"
        "- Kolom naskah menampilkan 32 bidang · 164 sub-urusan + daftar bidang.\n"
        "- Section pindah K4 → K2; total 778 tetap.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
