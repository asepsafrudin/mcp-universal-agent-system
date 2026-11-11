#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_natuna_19_012.py — pulihkan lokus SARM-DAERAH-19-012.

Isi: menambah kewenangan Kabupaten/Kota Kepulauan untuk melaksanakan
pengawasan ketenagakerjaan dan membentuk JF Pengawas Ketenagakerjaan.
Baseline Lampiran bidang TENAGA KERJA (kode G) memiliki sub-urusan
"Pengawasan Ketenagakerjaan" — lokusnya jelas.

Simulasi pipeline: target LAMPIRAN_URUSAN + status BERSIH → II_REDLINE_LAMPIRAN.
II 223→224, K4 105→104; total tetap 778.
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_daerah_squad5.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-250-natuna-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-DAERAH-19-012"
BIDANG = "Tenaga Kerja"
SUB = "Pengawasan Ketenagakerjaan"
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


def clean_norma(text):
    s = str(text or "")
    s = re.sub(r"\s*<br>\s*", "<br>", s)
    return re.sub(r"^(?:<br>)+|(?:<br>)+$", "", s).strip()


def patch_strict(path):
    master = {r["id_usulan"]: r for r in json.loads(MASTER_JSON.read_text(encoding="utf-8"))}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for row in rows:
        if row.get("id_usulan") == RID:
            row.update({"section": "II_REDLINE_LAMPIRAN",
                        "presentasi": "II_REDLINE_LAMPIRAN",
                        "reason": "REDLINE_LAMPIRAN", "alasan": "REDLINE_LAMPIRAN",
                        "badge": None, "lokus_status": None,
                        "lokus": LOKUS, "level": "LAMPIRAN",
                        "teks_bersih": clean_norma(master[RID].get("usulan_norma_baru"))})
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
    report = BASE / "storage/reports/task-250-natuna-lokus.md"
    report.write_text(
        "# Lokus Natuna — SARM-DAERAH-19-012\n\n"
        "**Verifikasi baseline:** bidang TENAGA KERJA (kode G) memiliki sub-urusan "
        "\"Pengawasan Ketenagakerjaan\".\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- Lokus: Tenaga Kerja / Pengawasan Ketenagakerjaan.\n"
        "- Simulasi pipeline: BERSIH + Lampiran → II; teks normatif disimpan di `teks_bersih`.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
