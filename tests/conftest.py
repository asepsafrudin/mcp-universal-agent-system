"""Karantina eksplisit koleksi pytest untuk tests/ (TASK-345 Fase 5a).

Daftar berkas berada di ``legacy_quarantine.json`` (bukan ``--ignore`` global di CLI)
sehingga setiap pengecualian punya alasan tertulis dan dijaga oleh
``servers/tests/test_legacy_quarantine.py``. Menjalankan berkas secara eksplisit
(``pytest tests/<berkas>``) tetap berfungsi.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_MANIFEST = Path(__file__).with_name("legacy_quarantine.json")

# Bootstrap sys.path: `pytest tests/` dijalankan sendirian tidak menambahkan repo root,
# sehingga `import core.agent_framework` / `core.shared` gagal (TASK-346 Fase E).
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _quarantined() -> list[str]:
    data = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    return sorted(f for group in data["groups"].values() for f in group["files"])


collect_ignore = _quarantined()


def pytest_configure(config):
    """Daftarkan marker `live` (dikecualikan dari gate default via '-m not live')."""
    config.addinivalue_line(
        "markers",
        "live: tes yang membutuhkan LLM/DB/servis live"
        " (dikecualikan dari gate default via '-m not live')",
    )
