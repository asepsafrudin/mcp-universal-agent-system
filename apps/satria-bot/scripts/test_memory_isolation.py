#!/usr/bin/env python3
"""Regresi isolasi LTM Satria (TASK-333 S2-3).

Membuktikan filter kepemilikan memakai kesetaraan eksak, bukan substring:
pengirim ``6281111`` tidak boleh menerima memori ``62811112222``.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from memory_manager import SatriaMemoryManager  # noqa: E402


def _memory(mem_id: str, sender: str | None, content: str) -> dict:
    metadata = {"sender_id": sender} if sender is not None else {}
    return {"id": mem_id, "content": content, "metadata": metadata}


def _manager(results_by_query: dict[str, list[dict]], captured: list[str]) -> SatriaMemoryManager:
    manager = SatriaMemoryManager()
    manager._initialized = True

    def _search(**kwargs):
        captured.append(kwargs["query"])
        return {"results": list(results_by_query.get(kwargs["query"], []))}

    manager._search_fn = _search
    manager._save_fn = lambda **_kwargs: {"id": "x", "action": "created"}
    return manager


@pytest.mark.unit
def test_prefix_nomor_tidak_bocor():
    """6281111 tidak boleh menerima memori milik 62811112222 (substring)."""
    own = _memory("m2", "6281111", "[User:6281111] Pesan: rahasia B")
    other = _memory("m1", "62811112222", "[User:62811112222] Pesan: rahasia A")
    captured: list[str] = []
    manager = _manager(
        {"[User:6281111]": [own, other], "6281111": []},
        captured,
    )

    res = asyncio.run(manager.recall_context("6281111", "rahasia saya"))

    assert [m["id"] for m in res["memories"]] == ["m2"]
    assert res["memories"][0]["content"].startswith("[User:6281111]")
    assert "[User:6281111]" in captured[0], "kueri harus memakai token kepemilikan eksak"


@pytest.mark.unit
def test_metadata_beda_tetap_ditolak():
    """Baris dengan marker mirip tetapi metadata milik orang lain tetap ditolak."""
    impostor = _memory("m9", "6289999", "[User:6281111] Pesan: palsu")
    captured: list[str] = []
    manager = _manager({"[User:6281111]": [impostor], "6281111": []}, captured)

    res = asyncio.run(manager.recall_context("6281111", "halo"))

    assert res["memories"] == []


@pytest.mark.unit
def test_baris_legacy_tanpa_marker_diterima_bila_metadata_cocok():
    legacy = _memory("m3", "6281111", "Pesan lama tanpa penanda")
    captured: list[str] = []
    manager = _manager({"[User:6281111]": [], "6281111": [legacy]}, captured)

    res = asyncio.run(manager.recall_context("6281111", "halo"))

    assert [m["id"] for m in res["memories"]] == ["m3"]


@pytest.mark.unit
def test_tanpa_duplikasi_saat_dua_kueri_mengembalikan_baris_sama():
    row = _memory("m4", "6281111", "[User:6281111] Pesan: sama")
    captured: list[str] = []
    manager = _manager({"[User:6281111]": [row], "6281111": [row]}, captured)

    res = asyncio.run(manager.recall_context("6281111", "halo"))

    assert [m["id"] for m in res["memories"]] == ["m4"]
