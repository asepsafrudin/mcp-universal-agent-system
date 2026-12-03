#!/usr/bin/env python3
"""Jalankan tes yang dikarantina (tests/legacy_quarantine.json) satu per satu, non-blokir.

Setiap berkas dijalankan di proses terpisah karena sebagian rusak oleh tabrakan
namespace saat dikoleksi bersama. Keluaran: ringkasan per kelompok. Exit code selalu 0
kecuali ``--strict`` (dipakai untuk memantau kemajuan migrasi, bukan sebagai gate).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "tests" / "legacy_quarantine.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 bila ada berkas gagal")
    args = parser.parse_args(argv)

    groups = json.loads(MANIFEST.read_text(encoding="utf-8"))["groups"]
    failed: list[str] = []
    for name, group in groups.items():
        ok = 0
        for rel in group["files"]:
            res = subprocess.run(
                [sys.executable, "-m", "pytest", f"tests/{rel}", "-q", "-x", "-p", "no:cacheprovider"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=300,
            )
            if res.returncode == 0:
                ok += 1
            else:
                failed.append(f"{name}: {rel}")
        print(f"[{name}] lulus {ok}/{len(group['files'])}")
    if failed:
        print("Gagal (diharapkan untuk kelompok monolit):")
        for item in failed:
            print(f"  - {item}")
    return 1 if (args.strict and failed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
