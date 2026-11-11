#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_netralisasi_tautan_publik.py — TASK-272.

Menetralkan tautan keluar pada HTML publik kanal baca Evaluasi UU 23/2014 dan
melengkapi redaksi fragmen NIP, tanpa mengubah bagian lain berkas.

Bawaan adalah DRY-RUN (tidak menulis apa pun). Gunakan --apply untuk menulis.
Setiap berkas yang berubah dicadangkan ke
storage/backups/netralisasi-<timestamp>/ beserta manifest sha256.

Logika inti (pola, klasifikasi, netralisasi, pemindaian) berada di modul
bersama `scripts/netralisasi_tautan.py`, yang juga dipakai renderer matriks dan
builder arsip.

Pemakaian:
    python3 scripts/apply_netralisasi_tautan_publik.py            # dry-run
    python3 scripts/apply_netralisasi_tautan_publik.py --apply    # terapkan
    python3 scripts/apply_netralisasi_tautan_publik.py --verify   # gerbang pindai
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

MCP_ROOT = Path("/home/aseps/MCP")
REPORTS_ROOT = MCP_ROOT / "storage/reports"
TARGET_DIRS = (
    REPORTS_ROOT / "saran_masukan_html_publik",
    REPORTS_ROOT / "arsip_html_publik",
)
BACKUP_ROOT = MCP_ROOT / "storage/backups"
SHARED = MCP_ROOT / "scripts/netralisasi_tautan.py"

_spec = importlib.util.spec_from_file_location("netralisasi_tautan", SHARED)
netral = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(netral)

KINDS = netral.KINDS


def read_text(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def write_text_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-272")
    with open(tmp, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    os.chmod(tmp, path.stat().st_mode)
    os.replace(tmp, path)


def target_files() -> list[Path]:
    files: list[Path] = []
    for directory in TARGET_DIRS:
        files.extend(sorted(directory.glob("*.html")))
    return files


def scan() -> tuple[dict[str, dict[str, int]], int]:
    results: dict[str, dict[str, int]] = {}
    total = 0
    for path in target_files():
        counts = netral.scan(read_text(path))
        if any(counts.values()):
            results[str(path.relative_to(MCP_ROOT))] = counts
            total += sum(counts.values())
    return results, total


def format_row(name: str, counts: dict[str, int]) -> str:
    cells = "".join(f"{counts[kind]:>9}" for kind in (*KINDS, "nip"))
    return f"{name:<58}{cells}"


def print_header() -> None:
    header = f"{'berkas':<58}" + "".join(f"{kind:>9}" for kind in (*KINDS, "nip"))
    print(header)
    print("-" * len(header))


def run_verify() -> int:
    results, total = scan()
    print_header()
    for name, counts in results.items():
        print(format_row(name, counts))
    print()
    if total:
        print(f"GAGAL: {total} temuan pada {len(results)} berkas.")
        return 1
    print("LOLOS: 0 tautan Drive, 0 eksternal, 0 /review, 0 .md, 0 file://, 0 NIP.")
    return 0


def run_apply(apply: bool) -> int:
    plans: list[tuple[Path, str, str, dict[str, int]]] = []
    for path in target_files():
        before = read_text(path)
        try:
            after, counts = netral.neutralize(before)
        except ValueError as exc:
            print(f"GAGAL {path}: {exc}", file=sys.stderr)
            return 2
        if after != before:
            plans.append((path, before, after, counts))

    totals = dict.fromkeys((*KINDS, "nip"), 0)
    for _, _, _, counts in plans:
        for kind, value in counts.items():
            totals[kind] += value

    mode = "TERAPKAN" if apply else "DRY-RUN"
    print(f"mode: {mode} | berkas target: {len(target_files())} | berubah: {len(plans)}\n")
    print_header()
    for path, _, _, counts in plans:
        print(format_row(str(path.relative_to(MCP_ROOT)), counts))
    print("-" * 110)
    print(format_row("TOTAL", totals))

    if not apply:
        print("\nTidak ada berkas ditulis. Jalankan dengan --apply untuk menerapkan.")
        return 0
    if not plans:
        print("\nTidak ada perubahan; tidak ada backup dibuat.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = BACKUP_ROOT / f"netralisasi-{stamp}"
    entries = []
    for path, before, after, counts in plans:
        rel = path.relative_to(REPORTS_ROOT)
        backup_path = backup_dir / rel
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup_path)
        write_text_atomic(path, after)
        entries.append(
            {
                "path": str(path.relative_to(MCP_ROOT)),
                "backup": str(backup_path.relative_to(MCP_ROOT)),
                "sha256_before": hashlib.sha256(before.encode("utf-8")).hexdigest(),
                "sha256_after": hashlib.sha256(after.encode("utf-8")).hexdigest(),
                "perubahan": {k: v for k, v in counts.items() if v},
            }
        )

    manifest = {
        "task": "TASK-272",
        "waktu_lokal": datetime.now().isoformat(timespec="seconds"),
        "backup_dir": str(backup_dir.relative_to(MCP_ROOT)),
        "total": totals,
        "berkas": entries,
    }
    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"\nDiterapkan pada {len(plans)} berkas.")
    print(f"Backup + manifest: {backup_dir.relative_to(MCP_ROOT)}/")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="TASK-272 — netralisasi tautan HTML publik")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--apply", action="store_true", help="tulis perubahan (bawaan: dry-run)")
    group.add_argument("--verify", action="store_true", help="pindai saja; gagal bila ada temuan")
    args = parser.parse_args()

    if not TARGET_DIRS[0].is_dir():
        print(f"direktori target tidak ditemukan: {TARGET_DIRS[0]}", file=sys.stderr)
        return 2
    if args.verify:
        return run_verify()
    return run_apply(args.apply)


if __name__ == "__main__":
    raise SystemExit(main())
