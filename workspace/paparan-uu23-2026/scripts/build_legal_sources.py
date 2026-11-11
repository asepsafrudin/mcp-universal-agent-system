#!/usr/bin/env python3
"""Wrapper proyek -> `legal_source.py add --all`.

Daftar sumber berasal dari spec di skill, bukan konstanta proyek. Skrip ini hanya
meneruskan path proyek dan flag `--download`/`--force`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import common

SKILL_SCRIPTS = common.ROOT / ".commandcode" / "skills" / "legal-source-registry" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import legal_source

LEGAL_DIR = common.PROJECT / "storage" / "legal"
SOURCES_PATH = LEGAL_DIR / "sources.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Impor sumber hukum resmi + sources.json")
    parser.add_argument("--download", action="store_true", help="Unduh PDF resmi bila belum ada")
    parser.add_argument("--force", action="store_true", help="Ekstrak ulang markdown")
    parser.add_argument("--specs-dir", default=None)
    args = parser.parse_args()

    argv = [
        "add", "--all",
        "--sources", str(SOURCES_PATH),
        "--project-root", str(common.PROJECT),
        "--repo-root", str(common.ROOT),
    ]
    if args.download:
        argv.append("--download")
    if args.force:
        argv.append("--force")
    if args.specs_dir:
        argv += ["--specs-dir", str(Path(args.specs_dir))]
    return legal_source.main(argv)


if __name__ == "__main__":
    sys.exit(main())
