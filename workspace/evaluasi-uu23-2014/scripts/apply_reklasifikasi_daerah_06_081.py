#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_reklasifikasi_daerah_06_081.py — pindahkan 06-081 dari Batang Tubuh ke Lampiran.

SARM-DAERAH-06-081 (Provinsi Kalimantan Barat, Hal. 20–44) memuat kewenangan
pusat/provinsi/kabupaten-kota pada sub-urusan pangan, bukan amendemen pasal.
Karena itu lokusnya Lampiran Urusan bidang Pangan, bukan Pasal 12.

Perbaikan:
  - target_uu23     : BATANG_TUBUH -> LAMPIRAN_URUSAN
  - bidang_urusan   : null -> PANGAN
  - sub_bidang_urusan: null -> Penyelenggaraan Ketahanan Pangan
  - rujukan_pasal   : dikosongkan (isinya header tabel Pasal 12; provenance
                      tetap tersimpan di substansi_sumber dan halaman_sumber)
  - strict-presentasi: K4/PASAL -> II_REDLINE_LAMPIRAN/LAMPIRAN

Dampak: BATANG_TUBUH 404->403, LAMPIRAN_URUSAN 312->313, total tetap 791.
Snapshot inputs/ TIDAK disentuh; jalankan scripts/stage_inputs.py --force
setelah ini bila ingin dashboard membaca perubahan.
"""

import argparse
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_daerah_squad5.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"reklasifikasi-06-081-{datetime.now():%Y%m%d_%H%M%S}"

RID = "SARM-DAERAH-06-081"
BIDANG = "PANGAN"
SUB_BIDANG = "Penyelenggaraan Ketahanan Pangan"
LOKUS = ("LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PANGAN — "
         "Sub Urusan Penyelenggaraan Ketahanan Pangan")


def patch_record(rec):
    if rec.get("id_usulan") != RID:
        return False
    rec["target_uu23"] = "LAMPIRAN_URUSAN"
    rec["bidang_urusan"] = BIDANG
    rec["sub_bidang_urusan"] = SUB_BIDANG
    rec["rujukan_pasal"] = None
    return True


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = sum(1 for r in rows if patch_record(r))
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = sum(1 for r in rows if patch_record(r))
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for row in rows:
        if row.get("id_usulan") == RID:
            row.update({"section": "II_REDLINE_LAMPIRAN",
                        "presentasi": "II_REDLINE_LAMPIRAN",
                        "reason": "REDLINE_LAMPIRAN",
                        "alasan": "REDLINE_LAMPIRAN",
                        "lokus": LOKUS,
                        "level": "LAMPIRAN",
                        "lokus_status": None})
            n += 1
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    before = Counter(r.get("target_uu23") for r in rows)
    target = [r for r in rows if r.get("id_usulan") == RID]
    if not target:
        raise SystemExit(f"{RID} tidak ditemukan di master")
    t = target[0]
    if (t.get("target_uu23") == "LAMPIRAN_URUSAN"
            and t.get("bidang_urusan") == BIDANG
            and t.get("sub_bidang_urusan") == SUB_BIDANG):
        print(f"SKIP: {RID} sudah berstatus Lampiran/{BIDANG}/{SUB_BIDANG}")
        return

    print(f"SEBELUM: target={t.get('target_uu23')} bidang={t.get('bidang_urusan')!r} sub={t.get('sub_bidang_urusan')!r}")
    print(f"SESUDAH: target=LAMPIRAN_URUSAN bidang={BIDANG!r} sub={SUB_BIDANG!r} rujukan_pasal=None")
    print(f"Agregat target sebelum: {dict(before)}")

    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH, MASTER_JSON, MASTER_JSONL, STRICT):
        shutil.copy2(path, BACKUP / path.name)

    result = {
        "batch": patch_jsonl(BATCH),
        "master_json": patch_master_json(MASTER_JSON),
        "master_jsonl": patch_jsonl(MASTER_JSONL),
        "strict": patch_strict(STRICT),
    }
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    after = Counter(r.get("target_uu23") for r in rows)
    print(f"Ditambal: {result}")
    print(f"Agregat target sesudah: {dict(after)} | total={len(rows)}")
    print(f"Backup: {BACKUP}")


if __name__ == "__main__":
    main()
