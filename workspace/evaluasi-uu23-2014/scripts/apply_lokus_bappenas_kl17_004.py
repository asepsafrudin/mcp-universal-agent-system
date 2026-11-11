#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_bappenas_kl17_004.py — lokus Kesehatan/SDM untuk SARM-KL-17-004.

Isi: rekomendasi kebijakan afirmasi penempatan tenaga kesehatan dan pengembalian
kewenangan rekrutmen/distribusi/penempatan ke Pemerintah Pusat. Baseline Lampiran
bidang KESEHATAN (kode B) memiliki sub-urusan "Sumber Daya Manusia (SDM) Kesehatan".

Karena isinya rekomendasi kebijakan (bukan rumusan pasal/ayat), record ditempatkan
di K2 dengan reason REKOMENDASI_LAMPIRAN, bukan II. K2 118→119, K4 104→103.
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
BACKUP = BASE / "storage/backups" / f"task-251-bappenas-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-KL-17-004"
BIDANG = "Kesehatan"
SUB = "Sumber Daya Manusia (SDM) Kesehatan"
LOKUS = f"{BIDANG} / {SUB}"


def patch_records(records):
    n = 0
    for rec in records:
        if rec.get("id_usulan") == RID:
            rec["bidang_urusan"] = BIDANG
            rec["sub_bidang_urusan"] = SUB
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
                        "lokus_status": None})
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
    report = BASE / "storage/reports/task-251-bappenas-lokus.md"
    report.write_text(
        "# Lokus Bappenas — SARM-KL-17-004\n\n"
        "**Verifikasi baseline:** bidang KESEHATAN (kode B) memiliki sub-urusan "
        "\"Sumber Daya Manusia (SDM) Kesehatan\"; baseline Pusat memuat standardisasi/registrasi "
        "tenaga kesehatan, sedangkan Kab/Kota kosong.\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- Lokus: Kesehatan / Sumber Daya Manusia (SDM) Kesehatan.\n"
        "- Isi berupa rekomendasi → K2, reason REKOMENDASI_LAMPIRAN (bukan II).\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
