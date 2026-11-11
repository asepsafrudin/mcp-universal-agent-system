"""
TASK-120: Unit & integration tests untuk IDE Hybrid Router.

Run:
    cd /home/aseps/MCP
    PYTHONPATH=core/mcp-unified .venv/bin/python -m pytest tests/test_ide_router.py -v

Untuk integration test dengan live services:
    .venv/bin/python -m pytest tests/test_ide_router.py -v -m integration
"""

import sys
from pathlib import Path

# Add project roots to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

import pytest
from unittest.mock import AsyncMock, patch

from intelligence.ide_agent_state import IDEMode
from intelligence.ide_router import _detect_mode, run_ide_agent


class TestModeDetection:
    """Unit tests untuk keyword-based mode classification."""

    @pytest.mark.parametrize(
        "task,expected_mode",
        [
            ("halo, apa kabar?", IDEMode.GENERAL_CHAT),
            ("terima kasih atas bantuannya", IDEMode.GENERAL_CHAT),
            ("baca file README.md di root", IDEMode.LOCAL_TOOLS),
            ("cari semua penggunaan REDIS_URL di kode", IDEMode.LOCAL_TOOLS),
            ("jalankan pytest untuk tests/test_config.py", IDEMode.LOCAL_TOOLS),
            ("cari aturan tentang BUMD di UU 23", IDEMode.ORCHESTRATOR),
            ("apa isi Pasal 343 UU 23?", IDEMode.ORCHESTRATOR),
            ("ingatkan saya meeting besok pagi", IDEMode.ORCHESTRATOR),
            ("cari kontak Pak Budi", IDEMode.ORCHESTRATOR),
            ("jam berapa sekarang", IDEMode.ORCHESTRATOR),
            ("ringkas halaman web ini", IDEMode.ORCHESTRATOR),
        ],
    )
    def test_detect_mode(self, task, expected_mode):
        assert _detect_mode(task) == expected_mode


class TestRunIDEAgent:
    """Unit tests untuk entry point run_ide_agent dengan mocked dependencies."""

    @pytest.mark.asyncio
    async def test_general_chat_path(self):
        with patch("intelligence.ide_router._get_llm") as mock_get_llm:
            mock_llm = AsyncMock()
            mock_llm.ainvoke.return_value.content = "Halo! Saya baik, terima kasih."
            mock_get_llm.return_value = mock_llm

            result = await run_ide_agent("halo, apa kabar?", user_id="test-user")

            assert result.status == "ok"
            assert result.mode == IDEMode.GENERAL_CHAT
            assert "baik" in result.answer.lower()
            assert result.tool_calls == []

    @pytest.mark.asyncio
    async def test_orchestrator_path(self):
        with patch(
            "intelligence.ide_router.call_ai_orchestrator_sync", new_callable=AsyncMock
        ) as mock_bridge:
            mock_bridge.return_value = {
                "status": "ok",
                "response": "Saat ini pukul 10:00.",
                "request_id": "req-123",
                "error": "",
            }

            result = await run_ide_agent("jam berapa sekarang", user_id="test-user")

            assert result.status == "ok"
            assert result.mode == IDEMode.ORCHESTRATOR
            assert result.answer == "Saat ini pukul 10:00."
            assert any(tc.tool == "call_ai_orchestrator_sync" for tc in result.tool_calls)

    @pytest.mark.asyncio
    async def test_local_tools_path(self):
        with patch("intelligence.ide_router._get_llm") as mock_get_llm, \
             patch("intelligence.ide_router._get_local_tools") as mock_get_tools:
            mock_llm = AsyncMock()
            mock_agent = AsyncMock()

            class FakeMsg:
                content = "File ditemukan di path x"

            mock_agent.ainvoke.return_value = {"messages": [FakeMsg()]}
            # create_react_agent returns mock_agent directly
            with patch("intelligence.ide_router.create_react_agent", return_value=mock_agent):
                mock_get_llm.return_value = mock_llm
                mock_get_tools.return_value = []

                result = await run_ide_agent("baca file README.md", user_id="test-user")

                assert result.mode == IDEMode.LOCAL_TOOLS


@pytest.mark.integration
@pytest.mark.asyncio
async def test_agent_endpoint_live():
    """
    Integration test memanggil endpoint /api/v1/agent yang berjalan di port 8000.
    Membutuhkan services mcp-unified dan ai-orchestrator aktif.
    """
    import httpx

    async with httpx.AsyncClient(timeout=60.0) as client:
        queries = [
            ("halo, apa kabar?", "general_chat"),
            ("jam berapa sekarang", "orchestrator"),
            ("cari aturan tentang BUMD di UU 23", "orchestrator"),
            ("baca file README.md di root", "local_tools"),
        ]
        for task, expected_mode in queries:
            response = await client.post(
                "http://localhost:8000/api/v1/agent",
                json={"task": task, "user_id": "test-kimi"},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            assert data["mode"] == expected_mode
            assert data["request_id"]
