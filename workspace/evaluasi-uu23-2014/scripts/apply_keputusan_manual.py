#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_keputusan_manual.py — terapkan ledger keputusan manual ke overlay presentasi.

Membaca `storage/attestations/keputusan-manual.jsonl`, memetakan tiap keputusan ke
bagian/alasan/badge, lalu (dengan `--apply`) menulis
`storage/reports/keputusan-overlay.json` dan meregenerasi peta presentasi.

Default DRY-RUN: hanya menampilkan efek dan menulis pratinjau.
"""

import argparse
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
LEDGER = ROOT / "storage/attestations/keputusan-manual.jsonl"
FINAL = PROJECT / "storage/reports/strict-final-preview.json"
OVERLAY = PROJECT / "storage/reports/keputusan-overlay.json"
PREVIEW = PROJECT / "storage/reports/keputusan-overlay-preview.json"
BUILD = PROJECT / "scripts/build_strict_final.py"

# keputusan -> (section, reason, badge, lokus_status)
EFFECTS = {
    "PENJELASAN": ("K2_KAJIAN_PERMASALAHAN", "PENJELASAN_TANPA_DRAFT",
                   "Usulan perubahan Penjelasan — tanpa draft", "PENJELASAN"),
    "PASAL": ("K2_KAJIAN_PERMASALAHAN", "HITL", "Perlu norma/draft", None),
    "TANPA_LOKUS": ("K4_STATUS_TINDAK_LANJUT", "TANPA_LOKUS", None, None),
    "SIDECAR_MULTI_PASAL": ("K2_KAJIAN_PERMASALAHAN", "SIDECAR_MULTI_PASAL",
                            "Usulan payung multi-pasal", None),
    "SPLIT_PER_PASAL": ("K2_KAJIAN_PERMASALAHAN", "SPLIT_PER_PASAL",
                        "Perlu split per pasal", None),
    "K2_CATATAN": ("K2_KAJIAN_PERMASALAHAN", "CATATAN", None, None),
    "K2_REKOMENDASI": ("K2_KAJIAN_PERMASALAHAN", "REKOMENDASI", None, None),
    "SPLIT_NORMA": ("K2_KAJIAN_PERMASALAHAN", "SPLIT_NORMA", "Perlu split norma", None),
    "K1_KAJIAN": ("K1_KAJIAN_EKSPLISIT", "NARATIF_EKSPLISIT", None, None),
    "BATANG": ("K2_KAJIAN_PERMASALAHAN", "HITL", "Target Batang perlu telaah", None),
    "HAPUS_AYAT": ("K2_KAJIAN_PERMASALAHAN", "HAPUS_PERLU_DRAFT",
                   "Penghapusan ayat — perlu draft", None),
    "HAPUS_FRASA": ("K2_KAJIAN_PERMASALAHAN", "HAPUS_PERLU_DRAFT",
                    "Penghapusan frasa — perlu draft", None),
    "I_NORMA": ("K2_KAJIAN_PERMASALAHAN", "NORMA_TANPA_DRAFT", "Perlu draft norma", None),
    "K3_HARMONISASI": ("K3_HARMONISASI_KLARIFIKASI", "CATATAN_TRANSISI",
                       "Catatan harmonisasi", None),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", default=str(LEDGER), help="Path ledger JSONL.")
    ap.add_argument("--apply", action="store_true", help="Tulis overlay dan regenerasi peta.")
    args = ap.parse_args()

    ledger_path = Path(args.ledger)
    if not ledger_path.exists():
        raise SystemExit(f"Ledger tidak ada: {ledger_path}\nEkspor dulu dari decision sheet.")
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    current = {r["id_usulan"]: r for r in final["butir"]}

    ledger = {}
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            ledger[row["id_usulan"]] = row

    overlay, unknown = {}, []
    for rid, row in sorted(ledger.items()):
        decision = row["keputusan"]
        if decision == "LAMPIRAN":
            kew = (current.get(rid) or {}).get("kewenangan", 0)
            if kew == 3:
                section, reason, badge, lokus_status = (
                    "II_REDLINE_LAMPIRAN", "SALVAGE_STRUKTUR", None, None)
            else:
                section, reason, badge, lokus_status = (
                    "K2_KAJIAN_PERMASALAHAN", "KEWENANGAN_PARSIAL",
                    "Lampiran — kewenangan belum lengkap", None)
        elif decision in EFFECTS:
            section, reason, badge, lokus_status = EFFECTS[decision]
        else:
            unknown.append((rid, decision))
            continue
        lokus = None
        extra = row.get("extra") or {}
        if decision == "PENJELASAN":
            lokus = f"Penjelasan {extra.get('pasal_terkait') or 'Pasal 27'}"
        elif decision == "TANPA_LOKUS":
            lokus = "—"
        elif decision == "LAMPIRAN":
            lokus = extra.get("pasal_target") or "Lampiran Urusan"
        overlay[rid] = {
            "section": section,
            "reason": reason,
            "badge": badge,
            "lokus_status": lokus_status,
            "lokus": lokus,
            "keputusan": decision,
            "dasar": row.get("dasar"),
            "extra": extra,
            "verifikator": row.get("verifikator"),
            "validator": row.get("validator"),
            "ts": row.get("ts"),
        }

    print(f"Ledger: {len(ledger)} baris · overlay: {len(overlay)} · tidak dikenal: {len(unknown)}")
    for rid, item in overlay.items():
        before = current.get(rid, {})
        print(f"  {rid}: {before.get('presentasi','?')}/{before.get('alasan','?')} "
              f"→ {item['section']}/{item['reason']}")
    for rid, decision in unknown:
        print(f"  ⚠️  {rid}: keputusan tidak dikenal: {decision}")

    PREVIEW.write_text(json.dumps(overlay, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Pratinjau:", PREVIEW)

    if not args.apply:
        print("DRY-RUN: tidak menulis overlay. Gunakan --apply.")
        return 0 if not unknown else 1

    if OVERLAY.exists():
        backup = OVERLAY.with_suffix(f".{datetime.now():%Y%m%d-%H%M%S}.bak.json")
        shutil.copy2(OVERLAY, backup)
        print("Backup overlay:", backup)
    OVERLAY.write_text(json.dumps(overlay, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅ Overlay ditulis:", OVERLAY)
    subprocess.run([str(ROOT / ".venv/bin/python"), str(BUILD)], check=True)
    return 0 if not unknown else 1


if __name__ == "__main__":
    raise SystemExit(main())
