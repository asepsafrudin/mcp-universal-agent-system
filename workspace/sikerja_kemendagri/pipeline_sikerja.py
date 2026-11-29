#!/usr/bin/env python3
"""Runner kompatibilitas: seluruh logika kini berada di paket ``core/``.

Dipertahankan agar pemanggilan lama tetap berfungsi::

    python pipeline_sikerja.py --json data/oktober.json --dry-run

Untuk pemakaian baru, gunakan ``run_laporan.py`` (entrypoint produksi Fase 2).
Mode injeksi nyata memerlukan ``--live``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.compat import legacy_main  # noqa: E402

DEFAULT_SOURCE = str(Path(__file__).resolve().parent / "data" / "oktober.json")


if __name__ == "__main__":
    raise SystemExit(legacy_main(DEFAULT_SOURCE, "pipeline_sikerja"))
