"""
Unit Tests for Modular Vane MCP Tools (`servers.legal.tools.research_tools`)
and Dynamic Tool Bridge (`services.ai-orchestrator.mcp_bridge`).
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from servers.legal.tools.research_tools import (
    VaneSearchTool,
    VaneLegalSearchTool,
    VaneDeepResearchTool,
    VaneScrapeUrlTool,
    Vane7PillarsAnalyzeTool,
)


@pytest.mark.asyncio
async def test_vane_7pillars_analyze_success():
    """Menguji eksekusi sukses Vane7PillarsAnalyzeTool modular."""
    tool = Vane7PillarsAnalyzeTool()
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

    with patch("servers.legal.tools.research_tools._get_connector", return_value=mock_conn):
        res = await tool.execute({
            "title": "Ranperda Penyelenggaraan Kesehatan Daerah",
            "draft_content": "Pasal 1: Pemerintah Daerah menjamin pelayanan kesehatan dasar.",
            "context": "Uji keselarasan SPM",
            "save_to_kb": False,
            "namespace": "puu:regulasi:pencari",
        })

    assert res.success is True
    assert res.data["title"] == "Ranperda Penyelenggaraan Kesehatan Daerah"
    assert res.data["pillars_evaluated"] == 7
    assert res.data["analysis_version"] == "7Pillars-v2.0-DitjenPP-Bangda"
    assert "MATRIKS DISPOSISI DIM" in res.data["analysis_7pillars"]
    assert res.data["saved_to_kb"] is False


@pytest.mark.asyncio
async def test_vane_7pillars_analyze_with_save_to_kb():
    """Menguji penyimpanan hasil analisis 7 pilar ke MemForge saat save_to_kb=True."""
    tool = Vane7PillarsAnalyzeTool()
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

    with patch("servers.legal.tools.research_tools._get_connector", return_value=mock_conn):
        res = await tool.execute({
            "title": "Ranperda Pajak & Retribusi Daerah",
            "draft_content": "Materi muatan retribusi jasa umum.",
            "save_to_kb": True,
            "namespace": "puu:regulasi:pencari",
        })

    assert res.success is True
    assert res.data["saved_to_kb"] is True
    mock_conn.save_to_memforge_async.assert_called_once()


@pytest.mark.asyncio
async def test_vane_scrape_url_tool_lightpanda():
    """Menguji VaneScrapeUrlTool mengekstrak URL menjadi Markdown via Lightpanda."""
    tool = VaneScrapeUrlTool()
    mock_conn = MagicMock()
    mock_conn.scrape_url_async = AsyncMock(return_value={
        "success": True,
        "url": "https://peraturan.bpk.go.id/Details/38685/uu-no-23-tahun-2014",
        "markdown": "# UU No. 23 Tahun 2014 tentang Pemerintahan Daerah",
        "chars_count": 50,
        "engine": "lightpanda-v8-clutter",
    })

    with patch("servers.legal.tools.research_tools._get_connector", return_value=mock_conn):
        res = await tool.execute({"url": "https://peraturan.bpk.go.id/Details/38685/uu-no-23-tahun-2014"})

    assert res.success is True
    assert res.data["engine"] == "lightpanda-v8-clutter"
    assert "UU No. 23 Tahun 2014" in res.data["markdown"]


def test_dynamic_mcp_bridge_loads_vane_tools():
    """Memastikan get_dynamic_mcp_tools di ai-orchestrator memuat ke-5 tool Vane secara dinamis."""
    orch_dir = str(PROJECT_ROOT / "services" / "ai-orchestrator")
    if orch_dir not in sys.path:
        sys.path.insert(0, orch_dir)
    from mcp_bridge import get_dynamic_mcp_tools, invalidate_tool_cache

    invalidate_tool_cache()
    tools = get_dynamic_mcp_tools(user_segment="kantor")
    tool_names = {t.name for t in tools}
    assert {
        "vane_search",
        "vane_legal_search",
        "vane_deep_research",
        "vane_scrape_url",
        "vane_7pillars_analyze",
    }.issubset(tool_names)
