#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_kemenko_ekonomi_digital.py — lokus klaster "Ekonomi Digital" Kemenko.

Record: SARM-KL-13-005 (induk, Hal. 4), 13-006 (Hal. 5), 13-007 (Hal. 6).

Analisis semantik (nomic-embed-text, seluruh teks kewenangan baseline):
  - Bidang terdekat: KOMUNIKASI DAN INFORMATIKA (0.767), disusul Perpustakaan (0.751),
    Kepemudaan (0.720), Perdagangan (0.715), Persandian (0.714).
  - Sub-urusan terdekat: Kominfo / Penyelenggaraan, Sumber Daya, dan Perangkat Pos,
    serta Informatika (0.755); Kominfo / Informasi dan Komunikasi Publik (0.726).
  - Tidak ada sub-urusan "Ekonomi Digital"; materi bersifat lintas sektor
    (literasi digital, keamanan siber, pembayaran digital, investasi, UMKM/pariwisata digital).
Karena itu lokus ditetapkan pada level BIDANG dengan status LOKUS_INFERENSI.

13-006/007 dipindahkan ke K2 (lanjutan kajian induk) dengan reason TELAAH.
K2 119→121, K4 103→101; total tetap 778.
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
BACKUP = BASE / "storage/backups" / f"task-253-ekodigital-{datetime.now():%Y%m%d_%H%M%S}"
PARENT = "SARM-KL-13-005"
CONT = {"SARM-KL-13-006", "SARM-KL-13-007"}
ALL = {PARENT} | CONT
BIDANG = "Komunikasi dan Informatika"


def patch_records(records):
    n = 0
    for rec in records:
        if rec.get("id_usulan") in ALL:
            rec["bidang_urusan"] = BIDANG
            rec["sub_bidang_urusan"] = None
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
        rid = row.get("id_usulan")
        if rid not in ALL:
            continue
        row.update({"lokus": BIDANG, "level": "LAMPIRAN", "lokus_status": "LOKUS_INFERENSI"})
        if rid in CONT:
            row.update({"section": "K2_KAJIAN_PERMASALAHAN",
                        "presentasi": "K2_KAJIAN_PERMASALAHAN",
                        "reason": "TELAAH", "alasan": "TELAAH", "badge": None})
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
    report = BASE / "storage/reports/task-253-ekonomi-digital-lokus.md"
    report.write_text(
        "# Lokus Klaster Ekonomi Digital (Kemenko Perekonomian)\n\n"
        "**Analisis semantik (nomic-embed-text):** bidang KOMUNIKASI DAN INFORMATIKA 0.767 "
        "(Perpustakaan 0.751; Kepemudaan 0.720; Perdagangan 0.715; Persandian 0.714). "
        "Sub terdekat: Kominfo / Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta Informatika 0.755; "
        "Kominfo / Informasi dan Komunikasi Publik 0.726. Tidak ada sub-urusan \"Ekonomi Digital\".\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- 13-005 (induk) tetap K2 TELAAH + lokus bidang.\n"
        "- 13-006/007 (lanjutan) dipindah K4 → K2 TELAAH + lokus bidang.\n"
        "- Lokus level bidang dengan status LOKUS_INFERENSI (bukan sub-urusan).\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
