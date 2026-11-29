#!/usr/bin/env python3
"""Runner kompatibilitas (dulu: injektor subset indeks baris tetap).

Logika pindah ke ``core/`` pada Fase 2. Pemanggilan tanpa ``--live`` hanya
melakukan dry-run sehingga tidak ada data yang terkirim tanpa disengaja.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.compat import legacy_main  # noqa: E402

DEFAULT_SOURCE = os.environ.get(
    "SIKERJA_DATA_PATH",
    str(Path(__file__).resolve().parent / "data" / "oktober.json"),
)


if __name__ == "__main__":
    raise SystemExit(legacy_main(DEFAULT_SOURCE, "sikerja_injector"))
