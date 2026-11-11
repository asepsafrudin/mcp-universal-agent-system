#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_hitl_bagian_i.py — terapkan ledger HITL Bagian I ke peta strict (aman).

Berbeda dari `apply_keputusan_manual.py`, skrip ini TIDAK memanggil
build_strict_final. Ia hanya mengubah baris yang ID-nya ada di ledger,
sehingga kurasi lokus/OCR/Bagian I lainnya tidak tertimpa.

Keputusan yang didukung:
  - PERTAHANKAN_I / I : tidak ada perubahan (tetap Bagian I)
  - PINDAH_K2 / K2    : section -> K2_KAJIAN_PERMASALAHAN, reason REKOMENDASI
  - BERSIHKAN         : tetap I, isi `teks_bersih` dengan label dibersihkan
  - PINDAH_K4 / K4    : section -> K4_STATUS_TINDAK_LANJUT, reason BUKAN_USULAN

Default DRY-RUN. `--apply` membuat backup strict-presentasi.jsonl lebih dulu.
Hanya baris berstatus DIPUTUSKAN yang diproses.
"""

import argparse
import hashlib
import importlib.util
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
STRICT = PROJECT / "storage/reports/strict-presentasi.jsonl"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
DEFAULT_LEDGER = ROOT / "storage/attestations/task-256-bagian-i-hitl.jsonl"
CLEAN_SCRIPT = PROJECT / "scripts/clean_bagian_i.py"

SUPPORTED = {"PERTAHANKAN_I", "I", "PINDAH_K2", "K2", "PINDAH_K4", "K4", "BERSIHKAN"}


def _load_cleaner():
    spec = importlib.util.spec_from_file_location("clean_i", CLEAN_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.clean_label, mod.plain


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    ledger_path = Path(args.ledger)
    if not ledger_path.exists():
        raise SystemExit(f"Ledger tidak ada: {ledger_path}")
    rows = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    strict = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]

    if _sha256(MASTER) != rows[0].get("sha256_master"):
        print("⚠️  sha256_master ledger berbeda dari master aktif; validator perlu dijalankan ulang.")

    clean_label, plain = _load_cleaner()
    by_id = {r["id_usulan"]: r for r in strict}
    changes = []
    for entry in rows:
        if entry.get("status") != "DIPUTUSKAN":
            continue
        decision = str(entry.get("keputusan") or "").upper()
        if decision not in SUPPORTED:
            print(f"⚠️  {entry['id_usulan']}: keputusan tidak didukung: {decision}")
            continue
        row = by_id.get(entry["id_usulan"])
        if not row:
            print(f"⚠️  {entry['id_usulan']}: tidak ada di peta strict")
            continue
        before = (row["section"], row.get("reason"))
        if decision in ("PINDAH_K2", "K2"):
            row.update({"section": "K2_KAJIAN_PERMASALAHAN",
                        "presentasi": "K2_KAJIAN_PERMASALAHAN",
                        "reason": "REKOMENDASI", "alasan": "REKOMENDASI"})
        elif decision in ("PINDAH_K4", "K4"):
            row.update({"section": "K4_STATUS_TINDAK_LANJUT",
                        "presentasi": "K4_STATUS_TINDAK_LANJUT",
                        "reason": "BUKAN_USULAN", "alasan": "BUKAN_USULAN"})
        elif decision == "BERSIHKAN":
            text = plain(master[entry["id_usulan"]].get("usulan_norma_baru"))
            cleaned = clean_label(text)
            if cleaned:
                row["teks_bersih"] = cleaned
        changes.append((entry["id_usulan"], before, (row["section"], row.get("reason"))))

    print(f"Ledger: {len(rows)} baris · diproses: {len(changes)}")
    for rid, before, after in changes:
        print(f"  {rid}: {before[0]}/{before[1]} → {after[0]}/{after[1]}")

    if not args.apply:
        print("DRY-RUN: tidak menulis peta strict. Gunakan --apply.")
        return

    backup = STRICT.with_name(f"{STRICT.name}.bak-{datetime.now():%Y%m%d_%H%M%S}")
    shutil.copy2(STRICT, backup)
    STRICT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in strict), encoding="utf-8")
    from collections import Counter
    print("Backup:", backup)
    print("Seksi:", dict(Counter(r["section"] for r in strict)))


if __name__ == "__main__":
    main()
