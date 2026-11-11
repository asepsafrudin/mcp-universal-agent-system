#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_frontmatter_kalbar_06.py — tandai dua record Kalbar sebagai bagian pembuka UU.

SARM-DAERAH-06-001 (kepala UU) dan 06-002 ("Menetapkan:") bukan usulan perubahan;
keduanya selama ini tampil sebagai TETAP_DIPERTAHANKAN / TANPA LOKUS dengan
placeholder "[Tidak ada usulan perubahan]".

Perbaikan (idempoten):
  - master/batch: pokok_masalah, bunyi_rekomendasi_saran, usulan_norma_baru,
    keterangan -> null (placeholder dibuang; substansi/rujukan tetap sebagai bukti).
  - peta strict: lokus "Preamble", level PREAMBLE, lokus_status FRONTMATTER,
    alasan/reason BUKAN_USULAN, badge "Bagian pembuka UU — bukan usulan".
  - seksi tetap K4; total 778 dan jumlah K4 tidak berubah.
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
BACKUP = BASE / "storage/backups" / f"task-246-frontmatter-{datetime.now():%Y%m%d_%H%M%S}"
IDS = {"SARM-DAERAH-06-001", "SARM-DAERAH-06-002"}
BADGE = "Bagian pembuka UU — bukan usulan"
FIELDS = ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "keterangan")


def patch_records(records):
    n = 0
    for rec in records:
        if rec.get("id_usulan") in IDS:
            for field in FIELDS:
                rec[field] = None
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
        if row.get("id_usulan") in IDS:
            row.update({"lokus": "Preamble", "level": "PREAMBLE",
                        "lokus_status": "FRONTMATTER", "alasan": "BUKAN_USULAN",
                        "reason": "BUKAN_USULAN", "badge": BADGE})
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
    report = BASE / "storage/reports/task-246-frontmatter-kalbar.md"
    report.write_text(
        "# Front Matter Kalbar (06-001, 06-002)\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- Kedua record ditandai `Preamble` + `FRONTMATTER`, badge `Bagian pembuka UU — bukan usulan`.\n"
        "- Placeholder `[Tidak ada usulan perubahan]`/`[Tidak ada catatan permasalahan]` dibuang.\n"
        "- Seksi tetap K4; jumlah baris tidak berubah.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
