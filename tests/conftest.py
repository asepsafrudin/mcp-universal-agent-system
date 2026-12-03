"""Karantina eksplisit koleksi pytest untuk tests/ (TASK-345 Fase 5a).

Daftar berkas berada di ``legacy_quarantine.json`` (bukan ``--ignore`` global di CLI)
sehingga setiap pengecualian punya alasan tertulis dan dijaga oleh
``servers/tests/test_legacy_quarantine.py``. Menjalankan berkas secara eksplisit
(``pytest tests/<berkas>``) tetap berfungsi.
"""
from __future__ import annotations

import json
from pathlib import Path

_MANIFEST = Path(__file__).with_name("legacy_quarantine.json")


def _quarantined() -> list[str]:
    data = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    return sorted(f for group in data["groups"].values() for f in group["files"])


collect_ignore = _quarantined()
