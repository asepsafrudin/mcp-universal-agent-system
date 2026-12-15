#!/usr/bin/env python3
"""Runner kanonik generator indeks GDrive (`apps/gdrive-index/`, PRD v3.1 Fase 4.1).

Dipanggil oleh tool MCP `gdrive_index_refresh` (`servers/core/tools/gdrive_index.py`)
maupun oleh wrapper kompatibilitas transisi `scripts/run_gdrive_index.py`.

Contoh:
    python3 apps/gdrive-index/run_gdrive_index.py --year 2026 --dry-run
    python3 apps/gdrive-index/run_gdrive_index.py --year 2026
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

APP_DIR = Path(__file__).resolve().parent
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    APP_DIR.parents[1],
)
PROJECT_DIR = Path(
    os.getenv(
        "GDRIVE_INDEX_PROJECT_DIR",
        MCP_ROOT / "workspace" / "Gdrive-sync" / "dokumentasi-produk-hukum-kebijakan",
    )
)
GENERATOR = APP_DIR / "build_index_readme.py"
VENV_PYTHON = MCP_ROOT / ".venv" / "bin" / "python"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Jalankan generator indeks peraturan/kebijakan GDrive."
    )
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pratinjau tanpa menulis README.",
    )
    parser.add_argument(
        "--credentials",
        type=Path,
        default=None,
        help="Path service account JSON (opsional).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="Batas waktu eksekusi generator dalam detik.",
    )
    args = parser.parse_args(argv)

    if not GENERATOR.is_file():
        print(f"[wrapper] generator tidak ditemukan: {GENERATOR}", file=sys.stderr)
        return 1

    python_bin = VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable)
    command = [str(python_bin), str(GENERATOR), "--year", str(args.year)]
    if args.dry_run:
        command.append("--dry-run")
    if args.credentials:
        command.extend(["--credentials", str(args.credentials)])

    environment = os.environ.copy()
    environment.setdefault("PYTHONUNBUFFERED", "1")

    cwd_target = PROJECT_DIR if PROJECT_DIR.is_dir() else MCP_ROOT
    print(f"[wrapper] {' '.join(command)}", flush=True)
    try:
        process = subprocess.run(
            command,
            cwd=str(cwd_target),
            env=environment,
            timeout=args.timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(
            f"[wrapper] timeout setelah {args.timeout} detik",
            file=sys.stderr,
        )
        return 124

    print(f"[wrapper] exit_code={process.returncode}", flush=True)
    return process.returncode


if __name__ == "__main__":
    sys.exit(main())
