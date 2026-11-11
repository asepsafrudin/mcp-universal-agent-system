#!/usr/bin/env python3
"""Koreksi kartu L3 `fgd-revisi-uu-23-2014-copy` hlm 19 & 20.

Dasar keputusan: `storage/reports/keputusan-angka-l3.md` — nilai diambil dari
tabel pada citra halaman (`storage/diff/<slug>/pNNN.png`), bukan dari sumbu grafik.

Bawaan: **dry-run** (hanya menampilkan perubahan). Tulis file hanya dengan `--apply`;
sebelum menulis, salinan `.bak-<timestamp>` dibuat di direktori yang sama.
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = "fgd-revisi-uu-23-2014-copy"
SIDECAR = ROOT / "storage" / "semantic" / f"{SLUG}.json"

NEW_DATA = {
    "19": [
        {"nilai": "Rp158,40", "konteks": "PDRB terendah — Tambrauw"},
        {"nilai": "Rp506.560,74", "konteks": "PDRB tertinggi — Kota Jakarta Pusat"},
        {"nilai": "50,19", "konteks": "IPM terendah — Intan Jaya"},
        {"nilai": "86,07", "konteks": "IPM tertinggi — Kota Jakarta Selatan"},
    ],
    "20": [
        {"nilai": "Rp173,48", "konteks": "PDRB terendah — Tambrauw"},
        {"nilai": "Rp532.606,87", "konteks": "PDRB tertinggi — Kota Jakarta Pusat"},
        {"nilai": "50,71", "konteks": "IPM terendah — Intan Jaya"},
        {"nilai": "86,94", "konteks": "IPM tertinggi — Kota Jakarta Selatan"},
    ],
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (default dry-run)")
    args = parser.parse_args()

    payload = json.loads(SIDECAR.read_text(encoding="utf-8"))
    cards = payload.get("model_cards") or {}
    changed = False
    for page, new_data in NEW_DATA.items():
        entry = cards.get(page)
        if not entry:
            print(f"GAGAL: kartu hlm {page} tidak ditemukan")
            return 1
        card = entry.get("card") or {}
        old_data = card.get("data") or []
        print(f"\n=== hlm {page} ===")
        print("SEBELUM:")
        for item in old_data:
            print(f"  - {item.get('nilai')} | {item.get('konteks')}")
        print("SESUDAH:")
        for item in new_data:
            print(f"  - {item.get('nilai')} | {item.get('konteks')}")
        if old_data != new_data:
            changed = True
            card["data"] = new_data

    if not changed:
        print("\nTidak ada perubahan; kartu sudah sesuai.")
        return 0
    if not args.apply:
        print("\nDRY-RUN: tidak ada berkas ditulis. Jalankan ulang dengan --apply.")
        return 0

    stamp = time.strftime("%Y%m%dT%H%M%S")
    backup = SIDECAR.with_suffix(SIDECAR.suffix + f".bak-{stamp}")
    shutil.copy2(SIDECAR, backup)
    SIDECAR.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    print(f"\nDITERAPKAN. Backup: {backup.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
