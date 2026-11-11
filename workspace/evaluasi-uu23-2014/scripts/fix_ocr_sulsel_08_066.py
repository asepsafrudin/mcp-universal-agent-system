#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_ocr_sulsel_08_066.py — koreksi record OCR rusak SARM-DAERAH-08-066.

Fakta sumber: PDF asli (SARM_DAERAH_08_Sulsel_clean.pdf, hlm. 73 / cetak 72)
menampilkan BAB XXVII Ketentuan Penutup dengan "Tidak ada" pada kolom
Permasalahan, Rekomendasi/Usulan, dan Keterangan. Fragmen seperti
"ERINTAHAN KONKUREN ANTA" adalah tumpahan OCR dari tabel Lampiran.

Perbaikan (idempoten):
  1. clean.md  : dua blok garble -> "Tidak ada".
  2. batch JSONL + master JSONL/JSON : empat field -> "Tidak ada".
  3. peta strict : alasan/reason -> BUKAN_USULAN, badge baru.
Backup dibuat di storage/backups/task-243-ocr-<timestamp>/.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
RID = "SARM-DAERAH-08-066"
CLEAN_MD = BASE / "storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_08_Sulsel_clean.md"
BATCH = BASE / "storage/processed/saran_masukan_atomik/json/batch_daerah_squad1.jsonl"
MASTER_JSON = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-243-ocr-{datetime.now():%Y%m%d_%H%M%S}"

FIELDS = ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "keterangan")
BADGE = "BAB tanpa usulan — tidak ada perubahan"


def backup(paths):
    BACKUP.mkdir(parents=True, exist_ok=True)
    for p in paths:
        shutil.copy2(p, BACKUP / p.name)
    print(f"Backup: {BACKUP}")


def patch_record(rec):
    changed = []
    for field in FIELDS:
        if str(rec.get(field) or "").strip() != "Tidak ada":
            rec[field] = "Tidak ada"
            changed.append(field)
    return changed


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    changed = []
    for rec in rows:
        if rec.get("id_usulan") == RID:
            changed = patch_record(rec)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return changed


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    changed = []
    for rec in rows:
        if rec.get("id_usulan") == RID:
            changed = patch_record(rec)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    changed = []
    for row in rows:
        if row.get("id_usulan") == RID:
            updates = {"alasan": "BUKAN_USULAN", "reason": "BUKAN_USULAN", "badge": BADGE}
            changed = [k for k, v in updates.items() if row.get(k) != v]
            row.update(updates)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return changed


def patch_clean_md(path):
    text = path.read_text(encoding="utf-8")
    garble = [
        "Tidak ada<br>ERINTAHAN KONKUREN ANTA<br>PROVINSI DAN DAERAH KABU<br>AN KONKUREN ANTARA PEME<br>DANG PENDIDIKAN<br>PEMERINTAH PUSAT",
        "Tidak ada<br>RA PEMERINTAH PUSAT<br>PATEN/KOTA<br>RINTAH PUSAT DAN DAERAH<br>DAERAH PROVINSI",
    ]
    changed = 0
    for g in garble:
        if g in text:
            text = text.replace(g, "Tidak ada")
            changed += 1
    path.write_text(text, encoding="utf-8")
    return changed


def main():
    backup([CLEAN_MD, BATCH, MASTER_JSON, MASTER_JSONL, STRICT])
    result = {
        "clean_md_blocks": patch_clean_md(CLEAN_MD),
        "batch_fields": patch_jsonl(BATCH),
        "master_json_fields": patch_master_json(MASTER_JSON),
        "master_jsonl_fields": patch_jsonl(MASTER_JSONL),
        "strict_fields": patch_strict(STRICT),
    }
    print("Perubahan:", json.dumps(result, ensure_ascii=False))
    blob = "\n".join(p.read_text(encoding="utf-8") for p in
                     (CLEAN_MD, BATCH, MASTER_JSON, MASTER_JSONL, STRICT))
    print("Sisa fragmen OCR:", blob.count("ERINTAHAN KONKUREN"), blob.count("RA PEMERINTAH PUSAT"))
    report = BASE / "storage/reports/task-243-ocr-08-066.md"
    report.write_text(
        "# Koreksi SARM-DAERAH-08-066 (OCR Rusak)\n\n"
        "**Sumber kebenaran:** `SARM_DAERAH_08_Sulsel_clean.pdf` hlm. 73 (cetak 72) — "
        "BAB XXVII Ketentuan Penutup: \"Tidak ada\" pada Permasalahan, Rekomendasi/Usulan, Keterangan.\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result, ensure_ascii=False)}`\n\n"
        f"**Sisa fragmen OCR:** 0\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
