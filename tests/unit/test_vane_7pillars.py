"""
Unit Tests for Vane 7 Pilar DIM v2.0 Synthesis (Track A Ditjen PP)
TASK-155: EPIC 3 (Subtask 155-G)
==================================================================
Tests:
- Async synthesize_7_pillars_async execution
- Prompt engineering for 7 legislative drafting pillars & DIM Matrix
- 3-tier synthesis fallback for 7 pillars
- Synchronous wrapper synthesize_7_pillars
"""

import sys
import pytest
import httpx
from pathlib import Path
from unittest.mock import AsyncMock, patch

# Add project root and core/mcp-unified to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

MCP_UNIFIED_PATH = PROJECT_ROOT / "core" / "mcp-unified"
if str(MCP_UNIFIED_PATH) not in sys.path:
    sys.path.insert(0, str(MCP_UNIFIED_PATH))

from integrations.vane_connector import VaneConnector


class TestVane7PillarsSynthesis:
    """Tests for 7 Pilar DIM v2.0 Synthesis."""

    @pytest.mark.asyncio
    async def test_synthesize_7_pillars_async_success(self):
        connector = VaneConnector(groq_key="test-groq-key")

        mock_answer = (
            "### 1. 🏛️ Pilar 1: Kewenangan & Yurisdiksi\n"
            "Sesuai UU 23/2014, urusan ketenteraman adalah urusan wajib pelayanan dasar.\n\n"
            "### 2. 🏢 Pilar 2: Kelembagaan & Tata Kelola\n"
            "Satpol PP sebagai perangkat daerah pelaksana penegakan perda.\n\n"
            "### 3. ⚖️ Pilar 3: Hierarki Peraturan & Landasan Hukum\n"
            "Mengacu pada Pasal 14 UU 12/2011 materi muatan perda.\n\n"
            "### 4. 👥 Pilar 4: Personil & SDM Aparatur\n"
            "Kebutuhan PPNS dan pejabat fungsional Satpol PP.\n\n"
            "### 5. 💰 Pilar 5: Finansial & Beban Fiskal APBD\n"
            "Alokasi anggaran melalui APBD belanja rutin operasional.\n\n"
            "### 6. 🏗️ Pilar 6: Sarana Prasarana & Standar Fasilitas\n"
            "Standar sarpras pos ketenteraman umum.\n\n"
            "### 7. 📋 Pilar 7: Prosedur, Standar SPM & Penegakan\n"
            "Penerapan sanksi administratif bertahap.\n\n"
            "### 📊 MATRIKS DISPOSISI DIM\n"
            "| No | Pasal | Isu Yuridis | Disposisi | Rekomendasi |\n"
            "| 1 | Pasal 5 | Batasan razia | APPROVED | Pertahankan |\n"
        )

        def handler(request: httpx.Request):
            if "api.groq.com" in str(request.url):
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": mock_answer}}]
                })
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            res = await connector.synthesize_7_pillars_async(
                title="Raperda Penyelenggaraan Ketertiban Umum",
                draft_text="Pasal 1: Ketertiban umum adalah...",
                metadata={"daerah": "Provinsi Jawa Barat", "tahun": 2026},
                client=client
            )

            assert res["success"] is True
            assert res["title"] == "Raperda Penyelenggaraan Ketertiban Umum"
            assert "Pilar 1: Kewenangan" in res["analysis_7pillars"]
            assert "MATRIKS DISPOSISI DIM" in res["analysis_7pillars"]
            assert res["analysis_version"] == "7Pillars-v2.0-DitjenPP-Bangda"
            assert res["pillars_evaluated"] == 7
            assert "groq:" in res["model_used"]

    @pytest.mark.asyncio
    async def test_synthesize_7_pillars_fallback_to_runpod(self):
        connector = VaneConnector(
            groq_key="test-key",
            runpod_endpoint_id="mock-endpoint",
            runpod_api_key="mock-key"
        )

        def handler(request: httpx.Request):
            if "api.groq.com" in str(request.url):
                return httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})
            elif "api.runpod.ai" in str(request.url):
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "Analisis 7 pilar via RunPod vLLM."}}]
                })
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            res = await connector.synthesize_7_pillars_async(
                title="RUU Pembagian Urusan",
                client=client
            )

            assert res["success"] is True
            assert "RunPod vLLM" in res["analysis_7pillars"]
            assert "runpod:" in res["model_used"]

    def test_synthesize_7_pillars_sync_wrapper(self, monkeypatch):
        connector = VaneConnector()

        async def mock_7p_async(*args, **kwargs):
            return {
                "success": True,
                "title": "Raperda Sync",
                "analysis_7pillars": "Hasil analisis 7 pilar sync.",
                "model_used": "groq:mock",
                "analysis_version": "7Pillars-v2.0-DitjenPP-Bangda",
                "pillars_evaluated": 7
            }

        monkeypatch.setattr(connector, "synthesize_7_pillars_async", mock_7p_async)
        res = connector.synthesize_7_pillars(title="Raperda Sync")
        assert res["success"] is True
        assert res["analysis_7pillars"] == "Hasil analisis 7 pilar sync."
        assert res["pillars_evaluated"] == 7
