#!/usr/bin/env python3
"""Wrapper kompatibilitas transisi untuk `apps/gdrive-index/run_gdrive_index.py`.

Dipertahankan di `scripts/run_gdrive_index.py` selama masa transisi PRD v3.1 Fase 4.1
(`TASK-358`) agar pemanggil CLI atau otomasi lama tetap berfungsi tanpa perubahan.
Lokasi kanonik baru berada di `apps/gdrive-index/run_gdrive_index.py`.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

MCP_ROOT = Path(__file__).resolve().parents[1]
APP_RUNNER = MCP_ROOT / "apps" / "gdrive-index" / "run_gdrive_index.py"


def _load_app_runner():
    spec = importlib.util.spec_from_file_location("gdrive_index_app_runner", APP_RUNNER)
    if spec is None or spec.loader is None or not APP_RUNNER.is_file():
        raise FileNotFoundError(f"Runner kanonik tidak ditemukan: {APP_RUNNER}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    mod = _load_app_runner()
    return int(mod.main(argv))


if __name__ == "__main__":
    sys.exit(main())
