#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_atrbpn_kl10_007.py — pulihkan lokus SARM-KL-10-007.

Sumber: Kementerian ATR/BPN, Lampiran Huruf J = Pembagian Urusan Pemerintahan
Bidang Pertanahan; usulan menambah sub-urusan Gugus Tugas Reforma Agraria (GTRA).
Sebelumnya lokus tersimpan sebagai "LAMPIRAN HURUF J. — LAMPIRAN HURUF J."
sehingga kolom naskah menampilkan "lokus lampiran — tidak ada teks eksisting tunggal".

Perbaikan: bidang=Pertanahan, sub=Gugus Tugas Reforma Agraria (GTRA),
target=LAMPIRAN_URUSAN, lokus peta strict = "Pertanahan / Gugus Tugas Reforma Agraria (GTRA)".
Seksi tetap K4 (RESTRUKTURISASI_SUBBIDANG). pokok_masalah dikosongkan karena
isinya hanya mengulang header lokus, bukan permasalahan.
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
BACKUP = BASE / "storage/backups" / f"task-245-atrbpn-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-KL-10-007"
BIDANG = "Pertanahan"
SUB = "Gugus Tugas Reforma Agraria (GTRA)"
LOKUS = f"{BIDANG} / {SUB}"


def patch_record(rec):
    rec["bidang_urusan"] = BIDANG
    rec["sub_bidang_urusan"] = SUB
    rec["target_uu23"] = "LAMPIRAN_URUSAN"
    rec["pokok_masalah"] = None
    return rec


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for rec in rows:
        if rec.get("id_usulan") == RID:
            patch_record(rec)
            n += 1
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for rec in rows:
        if rec.get("id_usulan") == RID:
            patch_record(rec)
            n += 1
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for row in rows:
        if row.get("id_usulan") == RID:
            row["lokus"] = LOKUS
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
    print("Backup:", BACKUP)
    print("Perubahan:", json.dumps(result))
    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    row = next(r for r in rows if r.get("id_usulan") == RID)
    print("Peta strict:", {k: row.get(k) for k in ("section", "reason", "lokus", "level")})
    print("Total:", len(rows))


if __name__ == "__main__":
    main()
