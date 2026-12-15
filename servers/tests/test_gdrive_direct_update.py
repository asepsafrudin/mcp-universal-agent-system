"""Eksekusi langsung update GDrive tree dan index via run_exec_guarded.

Skrip ini dipanggil oleh mcp-core-server__run_tests (pytest) sehingga
berjalan dalam lingkungan Python penuh tanpa keterbatasan shell whitelist.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from servers.security_primitives import run_exec_guarded

# Karantina eksplisit Fase 0 (FINDING-1, TASK-358): berkas ini mengeksekusi jaringan
# Google Drive API live dan memutasi README.md/tree_output.txt secara langsung.
# Unit test offline untuk tool terkait sudah tercakup di test_gdrive_tree_harness.py
# dan test_gdrive_index_tool.py. Set MCP_RUN_GDRIVE_LIVE_UPDATE=1 untuk eksekusi manual.
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.environ.get("MCP_RUN_GDRIVE_LIVE_UPDATE") != "1",
        reason=(
            "Karantina Fase 0 (FINDING-1): mutasi live Google Drive API + README; "
            "set MCP_RUN_GDRIVE_LIVE_UPDATE=1 untuk menjalankan secara eksplisit"
        ),
    ),
]

PROJECT = (
    Path(__file__).resolve().parents[2]
    / "workspace"
    / "Gdrive-sync"
    / "dokumentasi-produk-hukum-kebijakan"
).resolve()

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


@pytest.mark.asyncio
async def test_run_generate_tree():
    """Tahap 1: Segarkan tree_output.txt dari Google Drive."""
    result = await run_exec_guarded(
        [
            __import__("sys").executable,
            str(PROJECT / "generate_tree.py"),
        ],
        cwd=str(PROJECT),
        timeout=120.0,
        max_output_bytes=1_048_576,
    )
    assert result["returncode"] == 0, f"generate_tree gagal: {result.get('stderr')}"
    assert not result["timed_out"], "generate_tree timeout"


@pytest.mark.asyncio
async def test_run_update_readme_tree():
    """Tahap 2: Sinkronkan tree_output.txt ke blok pohon README.md."""
    result = await run_exec_guarded(
        [
            __import__("sys").executable,
            str(PROJECT / "update_readme_tree.py"),
        ],
        cwd=str(PROJECT),
        timeout=60.0,
        max_output_bytes=1_048_576,
    )
    assert result["returncode"] == 0, f"update_readme_tree gagal: {result.get('stderr')}"
    assert not result["timed_out"], "update_readme_tree timeout"


@pytest.mark.asyncio
async def test_run_gdrive_index_refresh():
    """Tahap 3: Rebuild blok indeks metadata di README.md (tahun 2026)."""
    result = await run_exec_guarded(
        [
            __import__("sys").executable,
            str(SCRIPTS_DIR / "run_gdrive_index.py"),
            "--year",
            "2026",
            "--timeout",
            "300",
        ],
        cwd=str(PROJECT),
        timeout=310.0,
        max_output_bytes=1_048_576,
    )
    assert result["returncode"] == 0, f"run_gdrive_index gagal: {result.get('stderr')}"
    assert not result["timed_out"], "run_gdrive_index timeout"
