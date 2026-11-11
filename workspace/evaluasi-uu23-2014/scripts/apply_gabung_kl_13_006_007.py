#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_gabung_kl_13_006_007.py — gabungkan dua lanjutan "Ekonomi Digital".

SARM-KL-13-006 dan SARM-KL-13-007 bukan record kosong: substansinya tersimpan
di field `keterangan`, sementara `bunyi_rekomendasi_saran` berisi placeholder
"(Saran/Masukan substansi nomor 4 telah selesai pada Halaman 4)".

  - 006 memuat butir 3: penguatan kelembagaan daerah untuk literasi digital
    (kelanjutan komponen b pada SARM-KL-13-005).
  - 007 memuat butir 6: potensi investasi digital lintas sektor
    (kelanjutan komponen e pada SARM-KL-13-009).

Perbaikan:
  - teks 006 dipindahkan ke `keterangan` SARM-KL-13-005;
  - teks 007 dipindahkan ke `keterangan` SARM-KL-13-009, dan bidang 007
    diselaraskan ke Penanaman Modal;
  - kedua record ditandai `status_record = "DIGABUNG"` dengan keterangan
    tujuan penggabungan (konvensi DIGABUNG yang sudah ada tidak mencatat tujuan).

Dampak: total tetap 793; aktif 780 -> 778; DIGABUNG 4 -> 6.
"""

import argparse
import json
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_kl_squad3.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP = BASE / "storage/backups" / f"gabung-kl-13-006-007-{datetime.now():%Y%m%d_%H%M%S}"

SRC_A, SRC_B = "SARM-KL-13-006", "SARM-KL-13-007"
DST_A, DST_B = "SARM-KL-13-005", "SARM-KL-13-009"


def patch_rows(rows):
    idx = {r.get("id_usulan"): r for r in rows}
    src_a, src_b = idx.get(SRC_A), idx.get(SRC_B)
    dst_a, dst_b = idx.get(DST_A), idx.get(DST_B)
    if not all((src_a, src_b, dst_a, dst_b)):
        raise SystemExit("record sumber/tujuan tidak lengkap")
    if src_a.get("status_record") == "DIGABUNG":
        return 0

    teks_a = (src_a.get("keterangan") or "").strip()
    teks_b = (src_b.get("keterangan") or "").strip()

    dst_a["keterangan"] = ((dst_a.get("keterangan") or "").strip() +
                           f" Gabungan dari {SRC_A} (butir 3, komponen b — literasi digital): {teks_a}")
    dst_b["keterangan"] = ((dst_b.get("keterangan") or "").strip() +
                           f" Gabungan dari {SRC_B} (butir 6, komponen e — iklim investasi digital): {teks_b}")

    src_a["status_record"] = "DIGABUNG"
    src_a["keterangan"] = (f"Digabung ke {DST_A} (butir 3, komponen b — literasi digital). "
                           f"Teks asli dipindahkan ke keterangan {DST_A}.")
    src_b["status_record"] = "DIGABUNG"
    src_b["bidang_urusan"] = dst_b.get("bidang_urusan")
    src_b["sub_bidang_urusan"] = dst_b.get("sub_bidang_urusan")
    src_b["keterangan"] = (f"Digabung ke {DST_B} (butir 6, komponen e — iklim investasi digital). "
                           f"Teks asli dipindahkan ke keterangan {DST_B}.")
    return 2


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_rows(rows)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_rows(rows)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    idx = {r.get("id_usulan"): r for r in rows}
    if idx.get(SRC_A, {}).get("status_record") == "DIGABUNG":
        print("SKIP: penggabungan sudah diterapkan.")
        return

    for rid in (SRC_A, SRC_B):
        r = idx[rid]
        print(f"{rid}: status={r.get('status_record')} bidang={r.get('bidang_urusan')!r}")
        print(f"   keterangan: {str(r.get('keterangan'))[:110]}")
    print(f"\ntotal {len(rows)} | status sebelum: "
          f"{dict(Counter(r.get('status_record') or 'AKTIF' for r in rows))}")

    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH, MASTER_JSON, MASTER_JSONL):
        shutil.copy2(path, BACKUP / path.name)

    result = {"batch": patch_jsonl(BATCH), "master_json": patch_master_json(MASTER_JSON),
              "master_jsonl": patch_jsonl(MASTER_JSONL)}
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"hasil: {result}")
    print(f"total {len(rows)} | status sesudah: "
          f"{dict(Counter(r.get('status_record') or 'AKTIF' for r in rows))}")
    print(f"Backup: {BACKUP}")


if __name__ == "__main__":
    main()
