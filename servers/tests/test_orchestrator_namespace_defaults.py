"""Tes penyelarasan namespace pada penulis/penbaca memori & skill (TASK-324).

Sebelum perbaikan:
- `recall_skill` dan `search_knowledge` memakai default `"default"` (namespace terlarang).
- `recall_memory` dan `store_memory` memakai default `"antigravity"` (legacy), dan
  `recall_memory`/`search_knowledge` sama sekali tidak memfilter namespace di SQL.
- `namespace_map` memetakan agen satria ke `bot:satria:memory` (legacy).

Tes ini menjaga agar default kembali ke konvensi `puu:*`/`shared_*` dan filter
namespace benar-benar ada di query.
"""
from __future__ import annotations

import importlib.util
import inspect
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL_BINDINGS = ROOT / "servers" / "orchestrator" / "workflows" / "tool_bindings.py"
NAMESPACE_MAP = ROOT / "services" / "ai-orchestrator" / "memory" / "namespace_map.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def bindings():
    return _load(TOOL_BINDINGS, "tool_bindings_task324")


@pytest.fixture(scope="module")
def namespace_map():
    return _load(NAMESPACE_MAP, "namespace_map_task324")


def _default(func, param: str):
    # smolagents membungkus fungsi menjadi SimpleTool; parameter asli ada di `.forward`.
    target = getattr(func, "forward", func)
    return inspect.signature(target).parameters[param].default


def test_recall_skill_default_memakai_namespace_agen_skill(bindings):
    from servers.skills.tools import database as skills_db

    nilai = _default(bindings.recall_skill, "namespace")

    assert nilai == skills_db.AGENT_SKILL_NAMESPACE
    assert nilai != "default"


@pytest.mark.parametrize(
    "nama_fungsi,param",
    [
        ("search_knowledge", "namespace"),
        ("recall_memory", "namespace"),
        ("store_memory", "namespace"),
    ],
)
def test_default_namespace_memori_memakai_konvensi(bindings, nama_fungsi, param):
    fungsi = getattr(bindings, nama_fungsi)

    nilai = _default(fungsi, param)

    assert nilai not in {"default", "antigravity", "bot:satria:memory"}, (nama_fungsi, nilai)
    assert nilai.startswith(("puu:", "shared_", "ghs:")), (nama_fungsi, nilai)


def test_recall_memory_memfilter_namespace_di_sql():
    sumber = TOOL_BINDINGS.read_text(encoding="utf-8")

    assert "AND namespace = %s" in sumber


def test_search_knowledge_memfilter_namespace_di_sql():
    sumber = TOOL_BINDINGS.read_text(encoding="utf-8")

    assert sumber.count("AND namespace = %s") >= 2


def test_store_memory_menyimpan_namespace():
    sumber = TOOL_BINDINGS.read_text(encoding="utf-8")

    assert "INSERT INTO memories (namespace" in sumber


def test_namespace_map_satria_konvensi_resmi(namespace_map):
    assert namespace_map.get_namespace("satria") == "puu:satria:memory"
    assert namespace_map.get_namespace("satria_bot") == "puu:satria:memory"


def test_namespace_map_tidak_memuat_nilai_legacy(namespace_map):
    nilai = set(namespace_map.NAMESPACE_MAP.values())

    assert "bot:satria:memory" not in nilai
    for ns in nilai:
        assert ns.startswith(("puu:", "shared_", "ghs:")), ns
