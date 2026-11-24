"""
Unit Tests for Vane MemForge Ingestion & Zero-Leakage Policy
TASK-155: EPIC 2 (Subtask 155-D)
============================================================
Tests:
- Namespace normalization (legacy 'legal_research_deep' -> 'puu:regulasi:pencari' / 'shared_legal')
- Zero-leakage namespace enforcement
- Format for MemForge / Knowledge Base
- Async & Sync save_to_memforge integration with agent_remember
"""

import sys
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from shared.legal.research.vane_connector import (
    VaneConnector,
    normalize_research_namespace,
)


class TestMemForgeNamespaceNormalization:
    """Tests for Zero-Leakage Namespace Normalization (AGENTS.md §5)."""

    def test_legacy_namespace_remapped_to_puu_regulasi(self):
        assert normalize_research_namespace("legal_research_deep") == "puu:regulasi:pencari"
        assert normalize_research_namespace("default") == "puu:regulasi:pencari"
        assert normalize_research_namespace("legal") == "puu:regulasi:pencari"
        assert normalize_research_namespace(None) == "puu:regulasi:pencari"
        assert normalize_research_namespace("") == "puu:regulasi:pencari"

    def test_official_puu_and_shared_namespaces_preserved(self):
        assert normalize_research_namespace("puu:regulasi:pencari") == "puu:regulasi:pencari"
        assert normalize_research_namespace("puu:legal:analyst") == "puu:legal:analyst"
        assert normalize_research_namespace("puu:naskah:penyusun") == "puu:naskah:penyusun"
        assert normalize_research_namespace("shared_legal") == "shared_legal"
        assert normalize_research_namespace("shared_admin") == "shared_admin"

    def test_unregistered_namespace_routed_to_shared_legal(self):
        assert normalize_research_namespace("unknown_topic") == "shared_legal"
        assert normalize_research_namespace("general_research") == "shared_legal"


class TestMemForgeFormatAndIngestion:
    """Tests for format_for_knowledge_base and save_to_memforge."""

    def test_format_for_knowledge_base_defaults(self):
        connector = VaneConnector()
        sample_result = {
            "query": "SPM Kesehatan UU 23 2014",
            "answer": "Standar pelayanan minimal bidang kesehatan meliputi 12 indikator prioritas.",
            "model_used": "groq:qwen3.6-27b",
            "sources": [{"title": "PP 2/2018", "url": "https://peraturan.bpk.go.id"}],
            "timestamp": "2026-10-01T12:00:00"
        }

        # Default namespace must NOT be legacy legal_research_deep
        formatted = connector.format_for_knowledge_base(sample_result)
        assert formatted["namespace"] == "puu:regulasi:pencari"
        assert formatted["title"] == "Research: SPM Kesehatan UU 23 2014"
        assert "Standar pelayanan minimal" in formatted["content"]
        assert formatted["metadata"]["source"] == "vane_smart_connector"
        assert formatted["metadata"]["sources_urls"] == ["https://peraturan.bpk.go.id"]

    @pytest.mark.asyncio
    async def test_save_to_memforge_async_success(self):
        connector = VaneConnector()
        sample_result = {
            "query": "Kewenangan Konkuren",
            "answer": "Kewenangan konkuren dibagi antara Pemerintah Pusat, Provinsi, dan Kab/Kota.",
            "model_used": "groq:openai/gpt-oss-120b",
            "sources": [{"title": "UU 23/2014", "url": "https://jdih.go.id"}]
        }

        mock_remember_response = {
            "memory_id": "11111111-2222-3333-4444-555555555555",
            "status": "stored",
            "namespace": "puu:regulasi:pencari",
            "importance": 0.85,
            "quantized_content": {
                "dense_content": "Kewenangan konkuren dibagi antara Pemerintah Pusat, Provinsi, dan Kab/Kota.",
                "entities": ["Pemerintah Pusat", "Provinsi", "Kab/Kota"],
                "facts": ["Kewenangan konkuren dibagi"],
                "outcome": "success"
            }
        }

        with patch("shared.legal.research.vane_connector.VaneConnector.save_to_memforge_async", wraps=connector.save_to_memforge_async):
            import sys
            from types import ModuleType
            mock_mod = ModuleType("tools.agent_memory_tools")
            mock_agent_remember = AsyncMock(return_value=mock_remember_response)
            mock_mod.agent_remember = mock_agent_remember
            with patch.dict(sys.modules, {"tools": ModuleType("tools"), "tools.agent_memory_tools": mock_mod}):
                res = await connector.save_to_memforge_async(
                    result=sample_result,
                    namespace="puu:regulasi:pencari",
                    importance=0.85,
                    agent_id="puu:regulasi:pencari"
                )

                assert res["success"] is True
                assert res["memory_id"] == "11111111-2222-3333-4444-555555555555"
                assert res["namespace"] == "puu:regulasi:pencari"
                mock_agent_remember.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_save_to_memforge_async_auto_normalizes_legacy_namespace(self):
        connector = VaneConnector()
        sample_result = {
            "query": "Analisis BPHN",
            "answer": "Evaluasi 6 dimensi menunjukkan konsistensi regulasi.",
            "sources": []
        }

        mock_remember_response = {
            "memory_id": "22222222-3333-4444-5555-666666666666",
            "status": "stored",
            "namespace": "puu:regulasi:pencari"
        }

        from types import ModuleType
        mock_mod = ModuleType("tools.agent_memory_tools")
        mock_agent_remember = AsyncMock(return_value=mock_remember_response)
        mock_mod.agent_remember = mock_agent_remember
        with patch.dict(sys.modules, {"tools": ModuleType("tools"), "tools.agent_memory_tools": mock_mod}):
            res = await connector.save_to_memforge_async(
                result=sample_result,
                namespace="legal_research_deep",  # Legacy namespace
            )

            assert res["success"] is True
            # Verify call was made with normalized namespace
            call_args = mock_agent_remember.call_args[1]
            assert call_args["namespace"] == "puu:regulasi:pencari"

    def test_save_to_memforge_sync_wrapper(self):
        connector = VaneConnector()
        sample_result = {
            "query": "Sync test",
            "answer": "Sync content",
            "sources": []
        }

        with patch.object(connector, "save_to_memforge_async", new_callable=AsyncMock) as mock_async:
            mock_async.return_value = {
                "success": True,
                "memory_id": "33333333-4444-5555-6666-777777777777",
                "namespace": "puu:regulasi:pencari"
            }

            res = connector.save_to_memforge(sample_result, namespace="puu:regulasi:pencari")
            assert res["success"] is True
            assert res["memory_id"] == "33333333-4444-5555-6666-777777777777"
