"""
Unit Tests for VaneConnector Async & Upstream Alignment
TASK-155: EPIC 1 (Subtask 155-A)
======================================================
Tests:
- AsyncClient initialization & configuration
- Blocked domain filtering
- Reasoning tag stripping (<think>)
- Native Vane API adapter with fallback
- SearxNG async search
- 3-tier synthesis async fallback (Groq -> RunPod -> Ollama)
- Full research_async pipeline
- Backward compatibility sync wrapper
"""

import shutil
import sys
import json
import pytest
import httpx
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from shared.legal.research.vane_connector import VaneConnector, BLOCKED_DOMAINS


class TestVaneConnectorBasics:
    """Basic initialization and helper function tests."""

    def test_initialization_defaults(self):
        connector = VaneConnector(
            vane_api_url="http://localhost:3002",
            searxng_url="http://localhost:8091",
            groq_key="test-groq-key",
            model="openai/gpt-oss-120b"
        )
        assert connector.vane_api_url == "http://localhost:3002"
        assert connector.searxng_url == "http://localhost:8091"
        assert connector.groq_key == "test-groq-key"
        assert connector.model == "openai/gpt-oss-120b"

    def test_domain_blocking(self):
        connector = VaneConnector()
        assert connector._is_blocked("https://www.zhihu.com/question/12345") is True
        assert connector._is_blocked("https://news.baidu.com/article/67890") is True
        assert connector._is_blocked("https://jdih.kemendagri.go.id/produk-hukum") is False
        assert connector._is_blocked("https://peraturan.go.id/id/uu-no-23-tahun-2014") is False

    def test_strip_think_tags(self):
        connector = VaneConnector()
        raw_text = (
            "<think>\nAnalisis awal menunjukkan UU 23/2014 mengatur urusan konkuren.\n</think>"
            "Berdasarkan UU 23/2014, urusan wajib pelayanan dasar mencakup 6 bidang."
        )
        cleaned = connector._strip_think_tags(raw_text)
        assert "<think>" not in cleaned
        assert "</think>" not in cleaned
        assert cleaned.startswith("Berdasarkan UU 23/2014")

        # Nested/multiple tags
        multi_tag = "<think>first thought</think>Middle text<think>second thought</think>Final text"
        assert connector._strip_think_tags(multi_tag) == "Middle textFinal text"


@pytest.mark.asyncio
class TestVaneConnectorAsyncSearch:
    """Async Search & Upstream Vane Adapter Tests."""

    async def test_search_web_async_searxng_success(self):
        mock_results = {
            "results": [
                {
                    "title": "JDIH UU 23/2014",
                    "url": "https://jdih.kemendagri.go.id/uu23",
                    "content": "Ketentuan pemerintahan daerah dan SPM dasar.",
                    "engine": "google"
                },
                {
                    "title": "Spam Zhihu",
                    "url": "https://zhidao.baidu.com/bad",
                    "content": "Spam result",
                    "engine": "bing"
                },
                {
                    "title": "BPHN Analisis",
                    "url": "https://bphn.go.id/analisis",
                    "content": "6 Dimensi analisis PUU nasional.",
                    "engine": "duckduckgo"
                }
            ]
        }

        def handler(request: httpx.Request):
            if "search" in str(request.url):
                return httpx.Response(200, json=mock_results)
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(searxng_url="http://mock-searxng:8080")
            results = await connector.search_web_async(
                query="pembagian urusan pemda",
                num_results=5,
                client=client
            )

            assert len(results) == 2  # 1 filtered out because blocked
            assert results[0]["title"] == "JDIH UU 23/2014"
            assert results[0]["url"] == "https://jdih.kemendagri.go.id/uu23"
            assert results[1]["title"] == "BPHN Analisis"

    async def test_search_vane_native_async_success(self):
        """Test upstream Vane native API response."""
        vane_response = {
            "message": "Hasil riset Vane: Standar Pelayanan Minimal diatur dalam PP 2/2018 [1].",
            "sources": [
                {
                    "title": "PP No. 2 Tahun 2018 tentang SPM",
                    "url": "https://peraturan.bpk.go.id/Details/73070",
                    "content": "Penerapan standar pelayanan minimal."
                }
            ]
        }

        def handler(request: httpx.Request):
            if "/api/search" in str(request.url):
                payload = json.loads(request.content.decode("utf-8"))
                assert payload.get("optimizationMode") == "speed"
                return httpx.Response(200, json=vane_response)
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(vane_api_url="http://mock-vane:3000")
            result = await connector.search_vane_native_async(
                query="Standar pelayanan minimal",
                mode="speed",
                client=client
            )

            assert result is not None
            assert result["success"] is True
            assert "Standar Pelayanan Minimal" in result["answer"]
            assert len(result["sources"]) == 1
            assert result["model_used"].startswith("vane-native")

    async def test_search_vane_native_fallback_when_offline(self):
        """If Vane Next.js API is offline, research_async falls back to SearxNG + LLM."""
        def handler(request: httpx.Request):
            url_str = str(request.url)
            if "/api/search" in url_str:
                # Vane offline
                raise httpx.ConnectError("Vane API offline")
            elif "search" in url_str:
                # SearxNG mock
                return httpx.Response(200, json={
                    "results": [
                        {"title": "SearxNG Fallback", "url": "https://jdih.go.id", "content": "Konten legal"}
                    ]
                })
            elif "chat/completions" in url_str:
                # Groq mock
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "Jawaban dari fallback Groq [1]."}}]
                })
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(
                vane_api_url="http://offline-vane:3000",
                searxng_url="http://online-searxng:8080",
                groq_key="mock-key"
            )
            res = await connector.research_async(
                query="Urusan konkuren",
                client=client,
                use_vane_native=True
            )

            assert res["success"] is True
            assert "Jawaban dari fallback Groq" in res["answer"]
            assert res["model_used"].startswith("groq:")


@pytest.mark.asyncio
class TestVaneConnector3TierSynthesis:
    """3-Tier Synthesis Tests (Groq -> RunPod -> Ollama)."""

    async def test_tier1_groq_success(self):
        def handler(request: httpx.Request):
            if "api.groq.com" in str(request.url):
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "Sintesis Groq berhasil."}}]
                })
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(groq_key="valid-key")
            messages = [{"role": "user", "content": "test"}]
            res = await connector._synthesize_groq_async(messages, "openai/gpt-oss-120b", client=client)
            assert res is not None
            assert res["answer"] == "Sintesis Groq berhasil."
            assert "groq:" in res["model_used"]

    async def test_tier2_runpod_fallback_when_groq_fails(self):
        def handler(request: httpx.Request):
            if "api.groq.com" in str(request.url):
                return httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})
            elif "api.runpod.ai" in str(request.url):
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "Sintesis RunPod vLLM fallback berhasil."}}]
                })
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(
                groq_key="valid-key",
                runpod_endpoint_id="mock-endpoint",
                runpod_api_key="mock-runpod-key"
            )
            messages = [{"role": "user", "content": "test"}]
            res = await connector.synthesize_async(
                query="test",
                search_results=[{"title": "T", "url": "U", "snippet": "S"}],
                client=client
            )
            assert res["success"] is True
            assert "RunPod vLLM" in res["answer"]
            assert "runpod:" in res["model_used"]

    async def test_tier3_ollama_fallback_when_groq_and_runpod_fail(self):
        def handler(request: httpx.Request):
            if "api.groq.com" in str(request.url) or "api.runpod.ai" in str(request.url):
                return httpx.Response(500)
            elif "11434" in str(request.url):
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "Sintesis Ollama lokal berhasil."}}]
                })
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            connector = VaneConnector(
                groq_key="valid-key",
                runpod_endpoint_id="mock-endpoint",
                runpod_api_key="mock-key",
                ollama_url="http://mock-ollama:11434"
            )
            res = await connector.synthesize_async(
                query="test",
                search_results=[{"title": "T", "url": "U", "snippet": "S"}],
                client=client
            )
            assert res["success"] is True
            assert "Ollama lokal" in res["answer"]
            assert "ollama:" in res["model_used"]


class TestBackwardCompatibilitySync:
    """Sync wrapper verification for legacy consumers."""

    def test_sync_research_wrapper(self, monkeypatch):
        connector = VaneConnector()

        async def mock_research_async(*args, **kwargs):
            return {
                "success": True,
                "answer": "Jawaban dari async research",
                "model_used": "groq:mock",
                "sources": []
            }

        monkeypatch.setattr(connector, "research_async", mock_research_async)
        res = connector.research("query test")
        assert res["success"] is True
        assert res["answer"] == "Jawaban dari async research"

    def test_sync_synthesize_6_dimensions_wrapper(self, monkeypatch):
        connector = VaneConnector()

        async def mock_6d_async(*args, **kwargs):
            return {
                "success": True,
                "title": "UU No. 23 Tahun 2014",
                "analysis_6d": "Analisis 6 dimensi berhasil.",
                "model_used": "groq:mock",
                "analysis_version": "6D-v2.0-BPHN-PHN.01.03-07"
            }

        monkeypatch.setattr(connector, "synthesize_6_dimensions_async", mock_6d_async)
        res = connector.synthesize_6_dimensions("UU No. 23 Tahun 2014")
        assert res["success"] is True
        assert res["analysis_6d"] == "Analisis 6 dimensi berhasil."


@pytest.mark.asyncio
@pytest.mark.skipif(
    shutil.which("lightpanda") is None,
    reason="biner lightpanda tidak tersedia di runner — TASK-349 Fase E",
)
class TestLightpandaHybridIntegration:
    """Tests for Lightpanda V8 reader-mode (`--strip-mode clutter`) + VaneConnector enrichment."""

    async def test_lightpanda_adapter_availability_and_batch_enrichment(self, monkeypatch):
        from shared.browser.adapters.lightpanda_adapter import lightpanda_adapter

        assert lightpanda_adapter.is_available() is True

        async def mock_batch_fetch(urls, timeout=18, strip_clutter=True, max_bytes=10000):
            return [
                {
                    "success": True,
                    "url": u,
                    "markdown": f"# Konten Resmi ({u})\nPasal 12 UU 23/2014 mengatur 6 urusan wajib pelayanan dasar.",
                    "chars_count": 90,
                    "engine": "lightpanda-v8-batch",
                }
                for u in urls
            ]

        monkeypatch.setattr(lightpanda_adapter, "fetch_batch_markdown_async", mock_batch_fetch)

        connector = VaneConnector()
        sources = [
            {"title": "UU 23/2014", "url": "https://peraturan.bpk.go.id/Details/38685/uu-no-23-tahun-2014", "snippet": "Snippet 1"},
            {"title": "PP 2/2018", "url": "https://peraturan.bpk.go.id/Details/73070/pp-no-2-tahun-2018", "snippet": "Snippet 2"},
        ]
        enriched = await connector.enrich_search_results_async(sources, max_urls=2)
        assert enriched[0].get("engine_scraper") == "lightpanda-v8-batch"
        assert "Pasal 12 UU 23/2014" in enriched[0].get("full_content", "")
        assert enriched[1].get("engine_scraper") == "lightpanda-v8-batch"


