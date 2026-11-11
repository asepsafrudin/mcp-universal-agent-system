#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_bagian1_sarm_07.py — koreksi Bagian I SARM-DAERAH-07 dari verifikasi visual.

Dua koreksi terhadap hasil ekstraksi hulu (raw + clean):
  1. Nomor surat: `100.1.3/5255/Setda` -> `100.1-3/5255/SETDA-I`
     (cetak PDF hlm. 1; varian OCR: "(00.|-3/ 5295 /SETDAT", "100-113 / 5255 / SETOA-T").
  2. Lampiran: `1 (satu) Berkas Matriks` -> `-`
     (cetak PDF hlm. 1; OCR: "Lampiran : -").

Mode default DRY-RUN. `--apply` menulis setelah backup ke storage/backups/.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/apply_bagian1_sarm_07.py
    ... --apply
"""

import argparse
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
RAW = BASE / "storage/reports/saran_masukan_daerah_extracted/07_Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda.md"
CLEAN = BASE / "storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_07_Kaltara_clean.md"
BACKUP_ROOT = BASE / "storage/backups"
OUT_DIFF = PROJECT / "storage/reports/task-236-bagian1-diff.json"

REPLACEMENTS = (
    ("100.1.3/5255/Setda", "100.1-3/5255/SETDA-I"),
    ("**Lampiran:** 1 (satu) Berkas Matriks", "**Lampiran:** -"),
)
EXPECTED = {"nomor": 2, "lampiran": 1}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    args = ap.parse_args()

    files = {"raw": RAW, "clean": CLEAN}
    before = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
    after, counts, changes = {}, {}, []
    for key, text in before.items():
        new = text
        counts[key] = {
            "nomor": text.count(REPLACEMENTS[0][0]),
            "lampiran": text.count(REPLACEMENTS[1][0]),
        }
        for old, rep in REPLACEMENTS:
            if old not in new:
                continue
            for lineno, line in enumerate(new.splitlines(), 1):
                if old in line:
                    changes.append({
                        "berkas": files[key].name,
                        "baris": lineno,
                        "sebelum": line.strip(),
                        "sesudah": line.replace(old, rep).strip(),
                    })
            new = new.replace(old, rep)
        after[key] = new

    ok_counts = all(counts[k] == EXPECTED for k in counts)
    print(f"Mode: {'APPLY' if args.apply else 'DRY-RUN'}")
    print("Hitungan pola:", counts, "| sesuai harapan:", ok_counts)
    print(f"Baris berubah: {len(changes)}")
    for c in changes:
        print(f"  {c['berkas']}:{c['baris']}")
        print(f"    - {c['sebelum']}")
        print(f"    + {c['sesudah']}")
    if not ok_counts or changes == []:
        print("BATAL: hitungan pola tidak sesuai harapan.")
        return 1
    if not args.apply:
        print("DRY-RUN selesai; tidak ada berkas ditulis.")
        return 0

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-236-bagian1-{ts}"
    backup.mkdir(parents=True, exist_ok=True)
    for key, p in files.items():
        shutil.copy2(p, backup / p.name)
    old_hash = {k: sha256(p) for k, p in files.items()}
    for key, p in files.items():
        p.write_text(after[key], encoding="utf-8")
    print("Backup:", backup)

    payload = {
        "task": "TASK-236",
        "tanggal": ts,
        "backup": str(backup),
        "hitungan": counts,
        "sha256_sebelum": old_hash,
        "sha256_sesudah": {k: sha256(p) for k, p in files.items()},
        "changes": changes,
        "catatan": [
            "Nomor dan lampiran diverifikasi visual pada PDF scan hlm. 1 (tanpa layer teks).",
            "Klaim inkonsistensi lampiran model adalah false positive; hlm. 2 memuat nomor yang sama.",
        ],
    }
    OUT_DIFF.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIFF.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Diff:", OUT_DIFF)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
