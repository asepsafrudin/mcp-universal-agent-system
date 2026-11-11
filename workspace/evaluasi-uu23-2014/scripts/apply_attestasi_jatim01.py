#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_attestasi_jatim01.py — terapkan atestasi HITL SARM_DAERAH_01_Jatim.

Sumber: storage/attestations/SARM_DAERAH_01_Jatim_clean.jsonl (32 baris; 31 SETUJU,
1 KOSONGKAN pada SARM-DAERAH-01-004/usulan_norma_baru).

Tindakan:
  - KOSONGKAN/KOREKSI diterapkan ke master + batch pilot.
  - Karena 01-004 kehilangan teks normatif, ia dipindah dari I ke K2 dengan
    reason KOSONGKAN_HITL (bunyi_rekomendasi_saran tetap menjadi kajian).
I 135→134, K2 145→146; total tetap 778.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "pilot_sarmak_atomik.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = ROOT / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
ATT = ROOT / "storage/attestations/SARM_DAERAH_01_Jatim_clean.jsonl"
BACKUP = ROOT / "storage/backups" / f"task-257-jatim01-{datetime.now():%Y%m%d_%H%M%S}"
RID = "SARM-DAERAH-01-004"


def plan():
    changes = {}
    for line in ATT.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["verdict"] in ("KOSONGKAN", "KOREKSI"):
            changes.setdefault(row["id_usulan"], {})[row["field"]] = (
                "" if row["verdict"] == "KOSONGKAN" else row["nilai_koreksi"])
    return changes


def patch_records(records, changes):
    n = 0
    for rec in records:
        ch = changes.get(rec.get("id_usulan"))
        if ch:
            rec.update(ch)
            n += 1
    return n


def patch_jsonl(path, changes):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_records(rows, changes)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path, changes):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_records(rows, changes)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def patch_strict(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = 0
    for row in rows:
        if row.get("id_usulan") == RID and row["section"] == "I_REDLINE_BATANG":
            row.update({"section": "K2_KAJIAN_PERMASALAHAN",
                        "presentasi": "K2_KAJIAN_PERMASALAHAN",
                        "reason": "KOSONGKAN_HITL", "alasan": "KOSONGKAN_HITL",
                        "badge": "Field dikosongkan HITL — kajian"})
            n += 1
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for p in (BATCH, MASTER_JSON, MASTER_JSONL, STRICT):
        shutil.copy2(p, BACKUP / p.name)
    changes = plan()
    result = {
        "changes": {k: list(v) for k, v in changes.items()},
        "batch": patch_jsonl(BATCH, changes),
        "master_json": patch_master_json(MASTER_JSON, changes),
        "master_jsonl": patch_jsonl(MASTER_JSONL, changes),
        "strict": patch_strict(STRICT),
    }
    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    from collections import Counter
    counts = Counter(r["section"] for r in rows)
    print("Backup:", BACKUP)
    print("Perubahan:", json.dumps(result))
    print("Seksi:", dict(counts), "| total:", len(rows))
    (ROOT / "storage/reports/task-257-jatim01-attestasi.md").write_text(
        "# Atestasi Jatim 01 — Penerapan\n\n"
        f"**Sumber:** `{ATT}` (32 baris: 31 SETUJU, 1 KOSONGKAN)\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts))}` · total {len(rows)}\n\n"
        "- SETUJU tidak mengubah data.\n"
        "- `SARM-DAERAH-01-004/usulan_norma_baru` dikosongkan; record pindah I → K2\n"
        "  (reason KOSONGKAN_HITL); bunyi_rekomendasi_saran tetap menjadi kajian.\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
