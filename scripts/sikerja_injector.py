#!/usr/bin/env python3
"""Runner kompatibilitas: delegasi ke ``core.runner`` (Fase 2).

Seluruh aturan (Strict Ingestion, Future-Date Guard, pemetaan SKP fail-closed,
state atomik) berada di ``workspace/sikerja_kemendagri/core``. Tanpa ``--live``
skrip ini hanya dry-run.
"""

from __future__ import annotations

import os
import sys

PROJECT_DIR = "/home/aseps/MCP/workspace/sikerja_kemendagri"
sys.path.insert(0, PROJECT_DIR)

from core.compat import legacy_main  # noqa: E402

DEFAULT_SOURCE = os.environ.get(
    "SIKERJA_DATA_PATH",
    f"{PROJECT_DIR}/data/september.json",
)


if __name__ == "__main__":
    raise SystemExit(legacy_main(DEFAULT_SOURCE, "scripts/sikerja_injector"))
