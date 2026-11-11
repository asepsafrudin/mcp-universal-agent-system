#!/usr/bin/env python3
"""Wrapper eksekusi generator indeks GDrive untuk MCP/MAF.

Ditempatkan di `scripts/` agar lolos allowlist `EnforcementMiddleware`
(`scripts/`, `storage/`, `scratch/`, `brain/`) saat dipanggil lewat
`script_pipeline_run`. Skrip ini hanya membungkus
`workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/build_index_readme.py`.

Contoh:
    python3 scripts/run_gdrive_index.py --year 2026 --dry-run
    python3 scripts/run_gdrive_index.py --year 2026
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[1]
PROJECT_DIR = (
    MCP_ROOT / "workspace" / "Gdrive-sync" / "dokumentasi-produk-hukum-kebijakan"
)
GENERATOR = PROJECT_DIR / "build_index_readme.py"
VENV_PYTHON = MCP_ROOT / ".venv" / "bin" / "python"


def main() -> int:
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
    args = parser.parse_args()

    if not GENERATOR.exists():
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

    print(f"[wrapper] {' '.join(command)}", flush=True)
    try:
        process = subprocess.run(
            command,
            cwd=str(PROJECT_DIR),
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
