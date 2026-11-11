#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_pecah_kl_13_005.py — pecah usulan "Ekonomi Digital" Kemenko Perekonomian.

SARM-KL-13-005 memuat lima komponen transformasi digital yang tidak berada pada
satu bidang/sub-urusan:

    a. Pengembangan Infrastruktur Digital              -> Komunikasi dan Informatika
    b. Peningkatan Literasi dan Kapasitas Digital      -> Komunikasi dan Informatika
    c. Perlindungan dan Keamanan Siber Daerah          -> Persandian
    d. Digitalisasi Layanan Publik dan Keuangan Daerah -> Komunikasi dan Informatika
    e. Penguatan Iklim Investasi Digital               -> Penanaman Modal

Perbaikan:
  - 005 tetap ada: bidang Komunikasi dan Informatika, sub-urusan
    "Aplikasi Informatika", teks dipersempit ke komponen a, b, dan d.
    Teks verbatim utuh tetap tersimpan di `substansi_sumber`.
  - Tambah SARM-KL-13-008: bidang Persandian, sub-urusan
    "Persandian untuk Pengamanan Informasi" (komponen c).
  - Tambah SARM-KL-13-009: bidang Penanaman Modal, sub-urusan
    "Pengembangan Iklim Penanaman Modal" (komponen e).

Dampak: total record 791 -> 793; LAMPIRAN_URUSAN 313 -> 315.
Snapshot inputs/ TIDAK disentuh; jalankan stage_inputs.py --force sesudahnya.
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
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"pecah-kl-13-005-{datetime.now():%Y%m%d_%H%M%S}"

RID = "SARM-KL-13-005"
NEW_A, NEW_B = "SARM-KL-13-008", "SARM-KL-13-009"
DOK = "13_Kemenko_perekonomian_kementerian_koordinator_perek.md"
INSTANSI = "Kementerian Koordinator Bidang Perekonomian"

TEKS_005 = ("Perlunya penguatan peran/partisipasi inklusif Pemerintah Daerah dalam program "
            "transformasi digital yang meliputi:<br>a. Pengembangan Infrastruktur Digital."
            "<br>b. Peningkatan Literasi dan Kapasitas Digital."
            "<br>d. Digitalisasi Layanan Publik dan Keuangan Daerah.")
KET_005 = ("Pecahan dari butir Ekonomi Digital (Hal. 4). Komponen c (Perlindungan dan Keamanan "
           "Siber Daerah) dipisah ke SARM-KL-13-008; komponen e (Penguatan Iklim Investasi "
           "Digital) dipisah ke SARM-KL-13-009. Teks verbatim utuh tersimpan di substansi_sumber.")

NEW_RECORDS = [
    {"id_usulan": NEW_A, "bidang_urusan": "PERSANDIAN",
     "sub_bidang_urusan": "Persandian untuk Pengamanan Informasi",
     "substansi": "Perlindungan dan Keamanan Siber Daerah",
     "keterangan": "Pecahan dari SARM-KL-13-005 (komponen c).",
     "isu": ["Ekonomi Digital", "Keamanan Siber"]},
    {"id_usulan": NEW_B, "bidang_urusan": "PENANAMAN MODAL",
     "sub_bidang_urusan": "Pengembangan Iklim Penanaman Modal",
     "substansi": "Penguatan Iklim Investasi Digital",
     "keterangan": "Pecahan dari SARM-KL-13-005 (komponen e).",
     "isu": ["Ekonomi Digital", "Investasi Digital"]},
]


def make_record(tpl, base_rec):
    return {
        "id_usulan": tpl["id_usulan"],
        "kategori_sumber": base_rec.get("kategori_sumber"),
        "asal_instansi": base_rec.get("asal_instansi"),
        "dokumen_sumber": base_rec.get("dokumen_sumber"),
        "halaman_sumber": base_rec.get("halaman_sumber"),
        "target_uu23": "LAMPIRAN_URUSAN",
        "rujukan_pasal": None,
        "bidang_urusan": tpl["bidang_urusan"],
        "sub_bidang_urusan": tpl["sub_bidang_urusan"],
        "substansi_sumber": tpl["substansi"],
        "pokok_masalah": tpl["substansi"] + " — bagian dari usulan transformasi digital (Ekonomi Digital).",
        "bunyi_rekomendasi_saran": tpl["substansi"] + ".",
        "usulan_norma_baru": tpl["substansi"] + ".",
        "kewenangan_pusat": None,
        "kewenangan_provinsi": None,
        "kewenangan_kab_kota": None,
        "keterangan": tpl["keterangan"],
        "tipe_perubahan": base_rec.get("tipe_perubahan") or "MODIFIKASI",
        "isu_strategis": tpl["isu"],
        "kolom_tambahan": None,
    }


def patch_rows(rows):
    src = next((r for r in rows if r.get("id_usulan") == RID), None)
    if src is None:
        raise SystemExit(f"{RID} tidak ditemukan")
    if any(r.get("id_usulan") == NEW_A for r in rows):
        return rows, 0, "SKIP"

    src["sub_bidang_urusan"] = "Aplikasi Informatika"
    src["bunyi_rekomendasi_saran"] = TEKS_005
    src["usulan_norma_baru"] = TEKS_005
    src["keterangan"] = KET_005

    insert_at = max(i for i, r in enumerate(rows) if str(r.get("id_usulan", "")).startswith("SARM-KL-13-"))
    baru = [make_record(t, src) for t in NEW_RECORDS]
    rows[insert_at + 1:insert_at + 1] = baru
    return rows, len(baru), "OK"


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows, n, status = patch_rows(rows)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n, status


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows, n, status = patch_rows(rows)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n, status


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if any(r.get("id_usulan") == NEW_A for r in rows):
        return 0
    idx = max((i for i, r in enumerate(rows) if r.get("id_usulan") == RID), default=None)
    if idx is None:
        return 0
    base = rows[idx]
    baru = []
    for tpl in NEW_RECORDS:
        row = dict(base)
        row.update({"id_usulan": tpl["id_usulan"], "lokus": tpl["bidang_urusan"].title(),
                    "level": "LAMPIRAN", "lokus_status": "LOKUS_INFERENSI"})
        baru.append(row)
    rows[idx + 1:idx + 1] = baru
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return len(baru)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    target = next((r for r in rows if r.get("id_usulan") == RID), None)
    if target is None:
        raise SystemExit(f"{RID} tidak ditemukan di master")
    if any(r.get("id_usulan") == NEW_A for r in rows):
        print(f"SKIP: {NEW_A} sudah ada; pemecahan sudah diterapkan.")
        return

    print(f"{RID}: bidang {target.get('bidang_urusan')!r} sub {target.get('sub_bidang_urusan')!r}")
    print(f"  -> sub-urusan menjadi 'Aplikasi Informatika'; teks dipersempit ke komponen a, b, d")
    for t in NEW_RECORDS:
        print(f"  + {t['id_usulan']}: {t['bidang_urusan']} / {t['sub_bidang_urusan']}")
    print(f"total sebelum: {len(rows)} | target: {dict(Counter(r.get('target_uu23') for r in rows))}")

    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH, MASTER_JSON, MASTER_JSONL, STRICT):
        shutil.copy2(path, BACKUP / path.name)

    result = {"batch": patch_jsonl(BATCH), "master_json": patch_master_json(MASTER_JSON),
              "master_jsonl": patch_jsonl(MASTER_JSONL), "strict": patch_strict(STRICT)}
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"hasil: {result}")
    print(f"total sesudah: {len(rows)} | target: {dict(Counter(r.get('target_uu23') for r in rows))}")
    print(f"Backup: {BACKUP}")


if __name__ == "__main__":
    main()
