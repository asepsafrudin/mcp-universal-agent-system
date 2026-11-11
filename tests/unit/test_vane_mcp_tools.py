import sys
from pathlib import Path

# Add project root and core/mcp-unified to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

MCP_UNIFIED_PATH = PROJECT_ROOT / "core" / "mcp-unified"
if str(MCP_UNIFIED_PATH) not in sys.path:
    sys.path.insert(0, str(MCP_UNIFIED_PATH))

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, Any

from tools.research_tools import (
    vane_search,
    vane_legal_search,
    vane_deep_research,
    vane_gap_fill,
    vane_7pillars_analyze,
    register_research_tools,
)
from skills.research.vane_research import VaneResearchSkill, vane_ai_research
from core.task import Task


@pytest.mark.asyncio
async def test_vane_7pillars_analyze_success():
    """Menguji eksekusi sukses vane_7pillars_analyze MCP Tool."""
    mock_conn = MagicMock()
    mock_conn.synthesize_7_pillars_async = AsyncMock(return_value={
        "success": True,
        "title": "Ranperda Penyelenggaraan Kesehatan Daerah",
        "analysis_7pillars": "### 1. PILAR KEWENANGAN\nSesuai UU 23/2014...\n### MATRIKS DISPOSISI DIM\n| APPROVED |",
        "model_used": "groq:qwen/qwen3-32b",
        "timestamp": "2026-10-01T12:00:00",
        "analysis_version": "7Pillars-v2.0-DitjenPP-Bangda",
        "pillars_evaluated": 7,
    })

    with patch("tools.research_tools._get_connector", return_value=mock_conn):
        res = await vane_7pillars_analyze(
            title="Ranperda Penyelenggaraan Kesehatan Daerah",
            draft_content="Pasal 1: Pemerintah Daerah menjamin pelayanan kesehatan dasar.",
            context="Uji keselarasan SPM",
            save_to_kb=False,
            namespace="puu:regulasi:pencari",
        )

    assert res["success"] is True
    assert res["title"] == "Ranperda Penyelenggaraan Kesehatan Daerah"
    assert "Penyelenggaraan Kesehatan" in res["title"]
    assert res["pillars_evaluated"] == 7
    assert res["analysis_version"] == "7Pillars-v2.0-DitjenPP-Bangda"
    assert "MATRIKS DISPOSISI DIM" in res["analysis_7pillars"]
    assert res["saved_to_kb"] is False


@pytest.mark.asyncio
async def test_vane_7pillars_analyze_with_save_to_kb():
    """Menguji penyimpanan hasil analisis 7 pilar ke MemForge saat save_to_kb=True."""
    mock_conn = MagicMock()
    mock_conn.synthesize_7_pillars_async = AsyncMock(return_value={
        "success": True,
        "title": "Ranperda Pajak & Retribusi Daerah",
        "analysis_7pillars": "### 5. PILAR FINANSIAL\nKepatuhan UU HKPD 1/2022 terpenuhi.",
        "model_used": "groq:qwen/qwen3-32b",
        "timestamp": "2026-10-01T12:00:00",
        "analysis_version": "7Pillars-v2.0-DitjenPP-Bangda",
        "pillars_evaluated": 7,
    })
    mock_conn.save_to_memforge_async = AsyncMock(return_value={
        "success": True,
        "memory_id": "mem_7pillars_999",
        "namespace": "puu:regulasi:pencari",
    })

    with patch("tools.research_tools._get_connector", return_value=mock_conn):
        res = await vane_7pillars_analyze(
            title="Ranperda Pajak & Retribusi Daerah",
            draft_content="Materi muatan retribusi jasa umum.",
            save_to_kb=True,
            namespace="puu:regulasi:pencari",
        )

    assert res["success"] is True
    assert res["saved_to_kb"] is True
    mock_conn.save_to_memforge_async.assert_called_once()
    call_kwargs = mock_conn.save_to_memforge_async.call_args.kwargs
    assert call_kwargs["namespace"] == "puu:regulasi:pencari"


@pytest.mark.asyncio
async def test_vane_7pillars_analyze_error_handling():
    """Menguji penanganan error saat sintesis 7 pilar mengalami kegagalan."""
    mock_conn = MagicMock()
    mock_conn.synthesize_7_pillars_async = AsyncMock(side_effect=RuntimeError("Koneksi timeout ke AI Engine"))

    with patch("tools.research_tools._get_connector", return_value=mock_conn):
        res = await vane_7pillars_analyze(
            title="Ranperda Gagal",
            draft_content="Teks draft",
        )

    assert res["success"] is False
    assert "Koneksi timeout" in res["error"]
    assert res["title"] == "Ranperda Gagal"


@pytest.mark.asyncio
async def test_vane_research_skill_7pillars_action():
    """Menguji Layer 3 VaneResearchSkill dengan action '7pillars'."""
    skill = VaneResearchSkill()

    fake_result = {
        "success": True,
        "title": "Ranperda Trantibum",
        "analysis_7pillars": "### 1. PILAR KEWENANGAN\nUrusan Wajib Pelayanan Dasar",
        "pillars_evaluated": 7,
    }

    with patch("tools.research_tools.vane_7pillars_analyze", AsyncMock(return_value=fake_result)):
        task = Task(
            type="vane_ai_research",
            payload={
                "query": "Ranperda Trantibum",
                "action": "7pillars",
                "title": "Ranperda Trantibum",
                "draft_content": "Pasal 1 Ketertiban Umum",
                "namespace": "puu:regulasi:pencari",
            }
        )
        task_res = await skill.execute(task)

    assert task_res.success is True
    assert task_res.data["success"] is True
    assert task_res.data["title"] == "Ranperda Trantibum"
    assert task_res.data["pillars_evaluated"] == 7


@pytest.mark.asyncio
async def test_vane_research_skill_search_and_legal_actions():
    """Menguji Layer 3 VaneResearchSkill routing ke 'search' dan 'legal'."""
    skill = VaneResearchSkill()

    with patch("tools.research_tools.vane_search", AsyncMock(return_value={"success": True, "answer": "Hasil search"})):
        res1 = await vane_ai_research("Dasar hukum SPM", action="search")
        assert res1["success"] is True
        assert res1["data"]["answer"] == "Hasil search"

    with patch("tools.research_tools.vane_legal_search", AsyncMock(return_value={"success": True, "answer": "Hasil legal"})):
        res2 = await vane_ai_research("Kewenangan kesehatan", action="legal", regulation="UU 23/2014")
        assert res2["success"] is True
        assert res2["data"]["answer"] == "Hasil legal"


def test_register_research_tools():
    """Menguji fungsi register_research_tools mendaftarkan seluruh tools termasuk vane_7pillars_analyze."""
    class DummyRegistry:
        def __init__(self):
            self.tools = {}

        def get_tool(self, name):
            return self.tools.get(name)

        def register(self, fn, name=None, category=None):
            self.tools[name] = {"fn": fn, "category": category}

    reg = DummyRegistry()
    registered_count = register_research_tools(reg)

    assert registered_count >= 5
    assert "vane_search" in reg.tools
    assert "vane_deep_research" in reg.tools
    assert "vane_legal_search" in reg.tools
    assert "vane_gap_fill" in reg.tools
    assert "vane_7pillars_analyze" in reg.tools
    assert reg.tools["vane_7pillars_analyze"]["category"] == "research"
