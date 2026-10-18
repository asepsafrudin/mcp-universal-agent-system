#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""enrich_arah_pindah.py — terapkan dimensi "arah pindah" (TASK-215 Fase C).

Melabeli ulang record tier A (relokasi eksplisit) dan tier D (perubahan status
dasar <-> non-dasar) menjadi `tipe_perubahan = RELOKASI` + mengisi `pindah_ke`.
Tier B tidak disentuh (menunggu tinjauan manual); tier C tidak direlabel.

Default **dry-run**; `--apply` menulis master JSON+JSONL (dengan `.bak`).
Idempoten: eksekusi kedua menghasilkan 0 perubahan.

Pemakaian:
    .venv/bin/python scripts/enrich_arah_pindah.py            # dry-run
    .venv/bin/python scripts/enrich_arah_pindah.py --apply    # mutasi
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

JSON_DIR = Path("/home/aseps/MCP/storage/processed/saran_masukan_atomik/json")
MD_DIR = Path("/home/aseps/MCP/storage/processed/saran_masukan_atomik/markdown")
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"

# id_usulan -> pindah_ke (alamat ringkas dalam ruang UU 23/2014)
ARAH_PINDAH = {
    # Tier A — relokasi eksplisit (5)
    "SARM-KL-09-001": "Pasal 12 ayat (1) huruf g",
    "SARM-KL-09-003": "Sub Bidang 1 — Peningkatan Ketahanan Pangan huruf a-h",
    "SARM-KL-09-004": "Sub Bidang 1 — Peningkatan Ketahanan Pangan huruf c, d, e",
    "SARM-KL-09-005": "Sub Bidang 1 — Peningkatan Ketahanan Pangan huruf g",
    "SARM-KL-31-003": "Sub Urusan Makanan dan Minuman",
    # Tier D — status urusan wajib (dasar <-> non-dasar) (6)
    "SARM-DAERAH-06-054": "Pasal 12 ayat (1) — Lingkungan Hidup (persampahan)",
    "SARM-DAERAH-06-074": "Pasal 12 ayat (1) — Lingkungan Hidup (persampahan)",
    "SARM-DAERAH-06-112": "Pasal 12 ayat (1) — Lingkungan Hidup (persampahan)",
    "SARM-KL-06-003": "Pasal 12 ayat (1) — Keamanan Siber dan Persandian",
    "SARM-KL-15-001": "Pasal 12 ayat (1) — Perhubungan",
    "SARM-KL-23-002": "Pasal 12 ayat (1) huruf g — Komunikasi dan Informatika",
}


def _load():
    with open(MASTER_JSON, encoding="utf-8") as f:
        return json.load(f)


def _write(records):
    with open(MASTER_JSON, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    with open(MASTER_JSONL, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _patch_containers():
    """Selaraskan blok record di `clean.md` (label tipe + baris Arah Pindah)."""
    patched = []
    for path in sorted(MD_DIR.glob("*/*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        original = text
        for rid, pindah in ARAH_PINDAH.items():
            m = re.search(rf"^### (?:📌 )?\[{re.escape(rid)}\].*$", text, re.MULTILINE)
            if not m:
                continue
            end = text.find("\n### ", m.end())
            end = len(text) if end == -1 else end
            block = text[m.start():end]
            new = re.sub(r"^- \*\*Tipe Perubahan\*\*: `[^`]+`",
                         "- **Tipe Perubahan**: `RELOKASI`", block, count=1, flags=re.MULTILINE)
            if "- **Arah Pindah**:" not in new:
                new = re.sub(r"^(- \*\*Tipe Perubahan\*\*: `RELOKASI`)$",
                             lambda mm: f"{mm.group(1)}\n- **Arah Pindah**: {pindah}",
                             new, count=1, flags=re.MULTILINE)
            text = text[:m.start()] + new + text[end:]
        if text != original:
            path.write_text(text, encoding="utf-8")
            patched.append(path.name)
    return patched


def main():
    ap = argparse.ArgumentParser(description="Terapkan arah pindah (RELOKASI + pindah_ke).")
    ap.add_argument("--apply", action="store_true", help="Tulis perubahan (default dry-run).")
    args = ap.parse_args()

    records = _load()
    changed = []
    for rec in records:
        rid = rec.get("id_usulan")
        if rid not in ARAH_PINDAH:
            continue
        target = ARAH_PINDAH[rid]
        if rec.get("tipe_perubahan") != "RELOKASI" or rec.get("pindah_ke") != target:
            changed.append((rid, rec.get("tipe_perubahan"), rec.get("pindah_ke"), target))

    present = {r.get("id_usulan") for r in records}
    missing = sorted(set(ARAH_PINDAH) - present)

    print(f"Record master          : {len(records)}")
    print(f"Target relabel         : {len(ARAH_PINDAH)}")
    print(f"Berubah pada eksekusi  : {len(changed)}")
    for rid, old_tipe, old_ke, new_ke in changed:
        print(f"  • {rid}: {old_tipe} -> RELOKASI | pindah_ke={new_ke}")
    if missing:
        print(f"⚠️  ID tidak ditemukan ({len(missing)}): {missing}")

    if not args.apply:
        print("DRY-RUN: tidak ada perubahan ditulis. Gunakan --apply untuk menerapkan")
        print("         (master + penyelarasan blok record di clean.md).")
        return 0

    if changed:
        for src in (MASTER_JSON, MASTER_JSONL):
            shutil.copy2(src, src.with_name(src.name + ".pra-arahpindah.bak"))
        for rec in records:
            rid = rec.get("id_usulan")
            if rid in ARAH_PINDAH:
                rec["tipe_perubahan"] = "RELOKASI"
                rec["pindah_ke"] = ARAH_PINDAH[rid]
        _write(records)
        print(f"✅ Master: {len(changed)} record diterapkan · backup `.pra-arahpindah.bak`")
    else:
        print("Master: tidak ada perubahan (idempoten).")

    patched = _patch_containers()
    if patched:
        print(f"✅ Container diselaraskan: {', '.join(patched)}")
    else:
        print("Container: tidak ada perubahan (idempoten).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
