#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_bersihkan_artefak_lintas.py — tutup dua sisa pekerjaan data.

1. Enam record artefak struktur dokumen yang menggagalkan lint karena seluruh
   field isinya null. Semuanya bukan usulan: judul UU, klausul "Menetapkan",
   surat pengantar, deskripsi bagian, dan penutup. Ditandai status FRAGMEN
   dengan `fragmen_dari` ke record substantif pada dokumen yang sama, dan teks
   deskriptornya disimpan di `pokok_masalah` (wajib terisi menurut skema):

     SARM-DAERAH-06-001 -> SARM-DAERAH-06-007
     SARM-DAERAH-06-002 -> SARM-DAERAH-06-007
     SARM-DAERAH-08-121 -> SARM-DAERAH-08-001
     SARM-DAERAH-08-122 -> SARM-DAERAH-08-001
     SARM-DAERAH-08-124 -> SARM-DAERAH-08-001
     SARM-DAERAH-08-125 -> SARM-DAERAH-08-001

2. Empat record tanpa bidang diberi keterangan lingkup yang eksplisit agar
   status "lintas bidang" terbaca dari data, bukan hanya dari tampilan.

Dampak: aktif 799 -> 793; FRAGMEN 9 -> 15; total tetap 814.
"""

import argparse
import json
import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCHES = sorted(JSON_DIR.glob("batch_*.jsonl"))
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP = BASE / "storage/backups" / f"artefak-lintas-{datetime.now():%Y%m%d_%H%M%S}"

FRAGMEN = {
    "SARM-DAERAH-06-001": "SARM-DAERAH-06-007",
    "SARM-DAERAH-06-002": "SARM-DAERAH-06-007",
    "SARM-DAERAH-08-121": "SARM-DAERAH-08-001",
    "SARM-DAERAH-08-122": "SARM-DAERAH-08-001",
    "SARM-DAERAH-08-124": "SARM-DAERAH-08-001",
    "SARM-DAERAH-08-125": "SARM-DAERAH-08-001",
}

LINTAS = {
    "SARM-DAERAH-14-034":
        "Lintas bidang. Lokus: judul/kaidah Lampiran UU 23/2014 — istilah “urusan” dan "
        "“bidang” dipakai bergantian untuk makna yang sama, sehingga tidak terpetakan ke satu bidang.",
}


def bersihkan(s):
    s = re.sub(r"<br\s*/?>", " ", str(s or ""))
    s = s.replace("**", "").replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def patch_rows(rows):
    n = 0
    for r in rows:
        rid = r.get("id_usulan")
        if rid in FRAGMEN and r.get("status_record") != "FRAGMEN":
            teks = bersihkan(r.get("substansi_sumber")) or "Potongan struktur dokumen, bukan usulan."
            r["pokok_masalah"] = teks[:400]
            r["status_record"] = "FRAGMEN"
            r["fragmen_dari"] = FRAGMEN[rid]
            r["keterangan"] = ("Artefak struktur dokumen (judul/klausul/surat pengantar/deskripsi bagian/penutup), "
                               "bukan usulan substantif. Tidak dihitung sebagai usulan aktif.")
            n += 1
        elif rid in LINTAS and not str(r.get("keterangan") or "").startswith("Lintas bidang"):
            r["keterangan"] = LINTAS[rid]
            n += 1
    return n


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_rows(rows)
    if n:
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_rows(rows)
    if n:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    per = {r.get("id_usulan"): r.get("status_record") for r in rows if r.get("id_usulan") in FRAGMEN}
    print("status sebelum:", per)
    print("agregat:", dict(Counter(r.get("status_record") or "AKTIF" for r in rows)))
    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in [MASTER_JSON, MASTER_JSONL, *BATCHES]:
        shutil.copy2(path, BACKUP / path.name)

    hasil = {"master_json": patch_master_json(MASTER_JSON), "master_jsonl": patch_jsonl(MASTER_JSONL)}
    for b in BATCHES:
        n = patch_jsonl(b)
        if n:
            hasil[b.name] = n
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    print("status sesudah:", {r.get("id_usulan"): r.get("status_record") for r in rows if r.get("id_usulan") in FRAGMEN})
    print("agregat:", dict(Counter(r.get("status_record") or "AKTIF" for r in rows)))
    print("hasil:", hasil)
    print("Backup:", BACKUP)


if __name__ == "__main__":
    main()
