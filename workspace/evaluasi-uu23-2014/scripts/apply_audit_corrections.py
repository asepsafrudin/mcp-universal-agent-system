#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-218 — koreksi pasca-audit fragmen.

1. Natuna 19-001..19-012: remap kolom tabel
   EKSISTING -> substansi_sumber
   USULAN    -> usulan_norma_baru + bunyi_rekomendasi_saran
   DASAR     -> pokok_masalah
   TUJUAN    -> keterangan
   rujukan_pasal: 19-001="Pasal 13A", 19-009="BAB XVIA", 19-010="Pasal 361"
2. Kemenko KL-13-005: gabungkan kolom Keterangan KL-13-006/007 ke usulan & saran.
3. 08-066: tidak diubah di master (hanya disposisi triage -> NO_OP).

Mode default DRY-RUN; --apply untuk menulis. Backup + diff per field.
"""

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BATCHES = [
    "batch_daerah_squad1.jsonl", "batch_daerah_squad5.jsonl", "batch_kl_squad2.jsonl",
    "batch_kl_squad3.jsonl", "batch_kl_squad4.jsonl", "batch_kl_infrastruktur_digital.jsonl",
    "batch_kl_pu_perumahan.jsonl", "batch_kl_pertahanan.jsonl", "pilot_sarmak_atomik.jsonl",
]
NATUNA_MD = BASE / "storage/reports/saran_masukan_daerah_extracted/19_Kabupaten_Natuna_Penyampaian_Usulan_dan_Masukan_UU_23.md"
OUT_DIFF = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-diff-audit.json"
BACKUP_ROOT = BASE / "storage/backups"


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dump_jsonl(path, records):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")


def parse_natuna():
    rows = {}
    for line in NATUNA_MD.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| **"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6:
            continue
        m = re.match(r"\*\*(\d+)\*\*", cells[0])
        if not m:
            continue
        n = int(m.group(1))
        rows[n] = {
            "ketentuan": cells[1],
            "eksisting": cells[2],
            "usulan": cells[3],
            "dasar": cells[4],
            "tujuan": cells[5],
        }
    assert sorted(rows) == list(range(1, 13)), f"baris Natuna tidak lengkap: {sorted(rows)}"
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    natuna = parse_natuna()
    master = json.loads(MASTER_JSON.read_text(encoding="utf-8"))
    by_id = {r["id_usulan"]: r for r in master}
    assert len(by_id) == len(master) == 802

    patches = {}
    for n, cols in natuna.items():
        rid = f"SARM-DAERAH-19-{n:03d}"
        assert rid in by_id, rid
        p = {
            "usulan_norma_baru": cols["usulan"],
            "bunyi_rekomendasi_saran": cols["usulan"],
            "pokok_masalah": cols["dasar"],
            "keterangan": cols["tujuan"],
            "substansi_sumber": cols["eksisting"],
        }
        if n == 1:
            p["rujukan_pasal"] = "Pasal 13A"
        elif n == 9:
            p["rujukan_pasal"] = "BAB XVIA"
        elif n == 10:
            p["rujukan_pasal"] = "Pasal 361"
        patches[rid] = p

    # Kemenko: gabungkan Keterangan lanjutan ke KL-13-005
    k5 = by_id["SARM-KL-13-005"]
    k6 = by_id["SARM-KL-13-006"]
    k7 = by_id["SARM-KL-13-007"]
    kont = "<br><br>".join(x for x in (k6.get("keterangan"), k7.get("keterangan")) if x)
    patches["SARM-KL-13-005"] = {
        "usulan_norma_baru": f"{k5.get('usulan_norma_baru')}<br><br>{kont}",
        "bunyi_rekomendasi_saran": f"{k5.get('bunyi_rekomendasi_saran')}<br><br>{kont}",
    }

    # diff
    changes, errors = [], []
    for rid, fields in patches.items():
        rec = by_id[rid]
        for f, new in fields.items():
            old = rec.get(f)
            if old == new:
                continue
            if f == "rujukan_pasal" and rec.get("target_uu23") != "BATANG_TUBUH":
                errors.append((rid, "target_uu23 bukan BATANG_TUBUH"))
            changes.append({"id_usulan": rid, "field": f,
                            "sebelum": (old if isinstance(old, str) else str(old))[:500],
                            "sesudah": (new if isinstance(new, str) else str(new))[:500]})

    print(f"Mode: {'APPLY' if args.apply else 'DRY-RUN'}")
    print(f"Record tersentuh: {len(patches)} | perubahan field: {len(changes)}")
    print("Field berubah:", sorted({c['field'] for c in changes}))
    for c in changes[:12]:
        print(f"  {c['id_usulan']} [{c['field']}]")
        print(f"    - {c['sebelum'][:110]}")
        print(f"    + {c['sesudah'][:110]}")
    if errors:
        print("BATAL:", errors)
        return 1
    if not args.apply:
        print("DRY-RUN selesai; tidak ada berkas ditulis.")
        return 0

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-218-audit-{ts}"
    backup.mkdir(parents=True, exist_ok=True)
    for p in (MASTER_JSON, MASTER_JSONL, *[JSON_DIR / b for b in BATCHES]):
        shutil.copy2(p, backup / p.name)
    print("Backup:", backup)

    # batch
    patched_batch = 0
    for b in BATCHES:
        path = JSON_DIR / b
        records = load_jsonl(path)
        touched = False
        for rec in records:
            p = patches.get(rec.get("id_usulan"))
            if p:
                rec.update(p)
                touched = True
                patched_batch += 1
        if touched:
            dump_jsonl(path, records)
    print("Batch dipatch:", patched_batch)

    # master
    for rec in master:
        p = patches.get(rec.get("id_usulan"))
        if p:
            rec.update(p)
    MASTER_JSON.write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    dump_jsonl(MASTER_JSONL, master)
    print("Master dipatch:", len(patches))

    payload = {
        "task": "TASK-218",
        "tanggal": ts,
        "sumber": "audit fragmen OCR/table",
        "backup": str(backup),
        "record": len(patches),
        "field": len(changes),
        "changes": changes,
    }
    OUT_DIFF.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Diff:", OUT_DIFF)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
