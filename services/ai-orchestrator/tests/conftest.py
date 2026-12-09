"""Pytest configuration untuk tes ai-orchestrator (TASK-355 Fase E)."""
from __future__ import annotations

import pytest


def pytest_configure(config):
    """Daftarkan marker `live` agar `-m "not live"` bermakna & tanpa warning."""
    config.addinivalue_line(
        "markers",
        "live: tes yang membutuhkan LLM/DB/servis live"
        " (dikecualikan dari gate default via '-m not live')",
    )