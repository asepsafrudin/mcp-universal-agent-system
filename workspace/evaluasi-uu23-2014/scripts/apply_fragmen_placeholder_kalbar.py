#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_fragmen_placeholder_kalbar.py — tandai penanda "tidak ada usulan" per BAB.

Dokumen 05_Prov_Kalimantan_Barat_Surat_Sekda... menghasilkan 24 record yang
hanya berisi penanda per BAB:

    pokok_masalah        : *[Tidak ada catatan permasalahan]*
    bunyi_rekomendasi    : *[Tidak ada usulan perubahan]*
    tipe_perubahan       : TETAP_DIPERTAHANKAN

Record semacam ini bukan usulan substantif, melainkan potongan sel tabel yang
menyatakan instansi tidak mengusulkan perubahan pada BAB tersebut. Karena itu
ditandai status FRAGMEN dengan `fragmen_dari` ke record substantif pertama pada
dokumen yang sama (SARM-DAERAH-06-007).

34 record TETAP_DIPERTAHANKAN lain yang punya isi nyata TIDAK disentuh.

Dampak: aktif 793 -> 769; FRAGMEN 15 -> 39; total tetap 814.
"""

import argparse
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCHES = sorted(JSON_DIR.glob("batch_*.jsonl"))
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP = BASE / "storage/backups" / f"fragmen-placeholder-kalbar-{datetime.now():%Y%m%d_%H%M%S}"

PLACEHOLDER = "*[Tidak ada catatan permasalahan]*"
PARENT = "SARM-DAERAH-06-007"
DOK = "05_Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan.md"
KET = ("Penanda per BAB: instansi menyatakan tidak ada catatan permasalahan dan tidak ada usulan "
       "perubahan (TETAP_DIPERTAHANKAN). Bukan usulan substantif, sehingga tidak dihitung sebagai "
       "usulan aktif.")


def target_ids(rows):
    return [r["id_usulan"] for r in rows
            if r.get("dokumen_sumber") == DOK
            and (r.get("pokok_masalah") or "").strip() == PLACEHOLDER]


def patch_rows(rows):
    ids = set(target_ids(rows))
    n = 0
    for r in rows:
        if r.get("id_usulan") in ids and r.get("status_record") != "FRAGMEN":
            r["status_record"] = "FRAGMEN"
            r["fragmen_dari"] = PARENT
            r["keterangan"] = KET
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
    ids = target_ids(rows)
    induk = next((r for r in rows if r.get("id_usulan") == PARENT), None)
    print(f"calon FRAGMEN: {len(ids)} record dari {DOK}")
    print(f"induk {PARENT}: {'ada' if induk else 'TIDAK ADA'} | status={induk.get('status_record') if induk else '-'}")
    print("agregat sebelum:", dict(Counter(r.get("status_record") or "AKTIF" for r in rows)))
    if not ids:
        print("SKIP: tidak ada calon.")
        return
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
    print("agregat sesudah:", dict(Counter(r.get("status_record") or "AKTIF" for r in rows)))
    print("hasil:", hasil)
    print("Backup:", BACKUP)


if __name__ == "__main__":
    main()
