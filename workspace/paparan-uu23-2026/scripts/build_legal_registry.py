#!/usr/bin/env python3
"""Wrapper proyek -> CLI skill `legal-source-registry`.

Logika perakitan registry berada di skill. Skrip ini hanya menetapkan path proyek,
katalog BPK, dan teks yang belum diimpor, lalu meneruskan argumen ke CLI.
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
from legal_core import heading_number, parse_law_markdown, parse_revocations, parse_uu23
from legal_registry_build import verify_sources_payload

LEGAL_DIR = common.PROJECT / "storage" / "legal"
SOURCES_PATH = LEGAL_DIR / "sources.json"

BPK_STATE = common.ROOT / "storage" / "admin_data" / "peraturan_bpk_state.json"
BPK_PDF_DIR = common.ROOT / "storage" / "documents" / "peraturan_bpk"

MISSING_TEXTS: list[str] = []


def verify_sources(registry_sources: dict) -> list[str]:
    return verify_sources_payload(registry_sources, common.PROJECT)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun registry hukum deterministik")
    parser.add_argument("--out", default=str(LEGAL_DIR / "registry.json"))
    parser.add_argument("--specs-dir", default=None)
    parser.add_argument("--sources", default=None)
    args = parser.parse_args()

    argv = [
        "registry", "build",
        "--sources", str(Path(args.sources) if args.sources else SOURCES_PATH),
        "--out", str(Path(args.out)),
        "--project-root", str(common.PROJECT),
        "--repo-root", str(common.ROOT),
        "--catalog-state", str(BPK_STATE),
        "--catalog-pdf-dir", str(BPK_PDF_DIR),
    ]
    if args.specs_dir:
        argv += ["--specs-dir", str(Path(args.specs_dir))]
    for text in MISSING_TEXTS:
        argv += ["--missing-text", text]
    return legal_source.main(argv)


if __name__ == "__main__":
    sys.exit(main())
