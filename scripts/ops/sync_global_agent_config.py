#!/usr/bin/env python3
"""Sinkronkan config global agent Antigravity dari sumber kanonik repo.

Pemetaan sumber (repo) -> tujuan (global, mesin):

    config/global/GEMINI.md    -> ~/.gemini/GEMINI.md
    config/global/skills.json  -> ~/.gemini/config/skills.json

File global memengaruhi **semua** proyek di mesin ini, jadi jangan mengeditnya
langsung. Ubah sumber di repo, deploy dengan skrip ini, dan andalkan drift-gate
`tests/test_global_agent_config.py` (dipanggil oleh `make global-rules-check`).

Tanpa `sudo`. Backup otomatis ke `~/.gemini/config/backup-<YYYYmmdd-HHMMSS>/`
sebelum menimpa berkas tujuan.

Pemakaian:
    python3 scripts/sync_global_agent_config.py            # terapkan (apply)
    python3 scripts/sync_global_agent_config.py --dry-run  # tinjau tanpa menulis
    python3 scripts/sync_global_agent_config.py --check    # deteksi drift (exit 1 bila beda)
    python3 scripts/sync_global_agent_config.py --no-backup
"""
from __future__ import annotations

import argparse
import difflib
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
HOME = Path.home()

# (sumber kanonik di repo, tujuan global)
PAIRS: tuple[tuple[Path, Path], ...] = (
    (BASE / "config" / "global" / "GEMINI.md", HOME / ".gemini" / "GEMINI.md"),
    (
        BASE / "config" / "global" / "skills.json",
        HOME / ".gemini" / "config" / "skills.json",
    ),
)


def _guard(dest: Path) -> None:
    """Tolak menulis di luar direktori home (jaring pengaman)."""
    if dest != HOME and HOME not in dest.parents:
        raise SystemExit(f"REFUSED: tujuan di luar home -> {dest}")


def _diff(src: Path, dst: Path) -> str:
    old = dst.read_text(encoding="utf-8").splitlines() if dst.is_file() else []
    new = src.read_text(encoding="utf-8").splitlines()
    return "\n".join(
        difflib.unified_diff(old, new, fromfile=str(dst), tofile=str(src), lineterm="")
    )


def _backup_dir() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    d = HOME / ".gemini" / "config" / f"backup-{stamp}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="deteksi drift saja (exit 1 bila beda)")
    ap.add_argument("--dry-run", action="store_true", help="tampilkan aksi tanpa menulis")
    ap.add_argument("--no-backup", action="store_true", help="jangan backup berkas tujuan")
    args = ap.parse_args(argv)

    drifted: list[Path] = []
    for src, dst in PAIRS:
        _guard(dst)
        if not src.is_file():
            print(f"[ERROR] sumber tidak ada: {src}")
            return 2

        if dst.is_file() and src.read_bytes() == dst.read_bytes():
            print(f"[ok]      {dst} (sudah sinkron)")
            continue

        drifted.append(dst)

        if args.check:
            print(f"[drift]   {dst} berbeda dari {src}")
            diff = _diff(src, dst)
            if diff:
                print(diff)
        elif args.dry_run:
            print(f"[dry]     akan menulis {dst}")
            diff = _diff(src, dst)
            if diff:
                print(diff)
        else:
            if dst.is_file() and not args.no_backup:
                backup = _backup_dir() / dst.name
                shutil.copy2(dst, backup)
                print(f"[backup]  {dst} -> {backup}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"[update]  {dst}")

    if args.check:
        if drifted:
            print(f"\nDRIFT: {len(drifted)} berkas. Jalankan tanpa --check untuk menyinkronkan.")
            return 1
        print("\nSinkron: tidak ada drift.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
