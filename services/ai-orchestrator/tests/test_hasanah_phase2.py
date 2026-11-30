"""
Regresi Fase 2 (audit 30 Nov 2026):
1. Router Hasanah deterministik: kasus jelas tidak memanggil LLM.
2. Fallback router LLM dibatasi timeout dan tidak menggantung.
3. Agen kompleks dibatasi `max_iterations` & timeout.
4. Token tracker SQLite menulis, meringkas, dan mengekspor Prometheus.
5. Metrik latensi orkestrator menyajikan histogram & counter.
"""

import asyncio
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from memory.token_tracker import TokenUsageTracker  # noqa: E402
from shared.llm_provider import MAFChatResponse, _llm_timeout_for_role  # noqa: E402
from shared.maf_harness import HumanMessage  # noqa: E402
from shared.observability import OrchestratorMetrics  # noqa: E402
from submodules.hasanah.maf_workflow import (  # noqa: E402
    _classify_hasanah_intent,
    hasanah_complex_task_node_async,
    hasanah_intent_router_node_async,
)


class _FakeLLM:
    model_name = "mock-model"

    def __init__(self, reply: str = "GENERAL_CHAT"):
        self.reply = reply

    async def ainvoke(self, messages, config=None):
        return MAFChatResponse(content=self.reply, model=self.model_name)

    def invoke(self, messages, config=None):
        return MAFChatResponse(content=self.reply, model=self.model_name)


class _SlowLLM(_FakeLLM):
    async def ainvoke(self, messages, config=None):
        await asyncio.sleep(1.0)
        return MAFChatResponse(content="GENERAL_CHAT", model=self.model_name)


def _state(message: str) -> dict:
    return {
        "messages": [HumanMessage(content=message)],
        "user_id": "628123456789@s.whatsapp.net",
        "platform": "whatsapp",
        "sender_id": "628123456789",
        "sender_name": "Warga",
        "group_name": None,
        "conversation_id": "conv-fase2",
        "intent": "",
        "final_response": "",
        "tool_domain": "ghs",
    }


class TestRouterDeterministik(unittest.TestCase):
    def test_klasifikasi_rule(self):
        self.assertEqual(_classify_hasanah_intent("Jadwal ronda malam ini?"), "COMPLEX_TASK")
        self.assertEqual(_classify_hasanah_intent("Berapa iuran kas RT?"), "COMPLEX_TASK")
        self.assertEqual(_classify_hasanah_intent("Terima kasih ya"), "GENERAL_CHAT")
        self.assertIsNone(_classify_hasanah_intent("Tolong jelaskan hal ini secara rinci dan mendalam ya"))

    def test_router_tanpa_llm_untuk_kasus_jelas(self):
        async def _run():
            with patch("submodules.hasanah.maf_workflow.get_llm") as mock_llm:
                started = time.perf_counter()
                complex_res = await hasanah_intent_router_node_async(_state("Jadwal ronda malam ini?"))
                general_res = await hasanah_intent_router_node_async(_state("Terima kasih ya"))
                return complex_res, general_res, mock_llm, time.perf_counter() - started

        complex_res, general_res, mock_llm, elapsed = asyncio.run(_run())
        mock_llm.assert_not_called()
        self.assertEqual(complex_res["intent"], "COMPLEX_TASK")
        self.assertEqual(general_res["intent"], "GENERAL_CHAT")
        self.assertLess(elapsed, 0.2)

    def test_router_timeout_fallback_cepat(self):
        async def _run():
            with patch(
                "submodules.hasanah.maf_workflow.get_llm", return_value=_SlowLLM()
            ), patch(
                "submodules.hasanah.maf_workflow._ROUTER_LLM_TIMEOUT_SEC", 0.05
            ):
                started = time.perf_counter()
                result = await hasanah_intent_router_node_async(
                    _state("Tolong jelaskan hal ini secara rinci dan mendalam ya")
                )
                return result, time.perf_counter() - started

        result, elapsed = asyncio.run(_run())
        self.assertEqual(result["intent"], "GENERAL_CHAT")
        self.assertLess(elapsed, 0.5)


class TestAgenKompleksDibatasi(unittest.TestCase):
    def test_max_iterations_dan_recall_async(self):
        agent_mock = AsyncMock(return_value=("Jawaban ronda GHS.", []))
        recall_mock = AsyncMock(return_value="konteks")
        with patch(
            "submodules.hasanah.maf_workflow.get_llm", return_value=_FakeLLM()
        ), patch(
            "submodules.hasanah.maf_workflow.get_hasanah_tools", return_value=[]
        ), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.recall_async", new=recall_mock
        ), patch(
            "submodules.hasanah.maf_workflow.run_maf_agent_with_failover", new=agent_mock
        ):
            result = asyncio.run(
                hasanah_complex_task_node_async(_state("Jadwal ronda malam ini?"))
            )

        self.assertEqual(result["final_response"], "Jawaban ronda GHS.")
        recall_mock.assert_awaited_once()
        self.assertEqual(agent_mock.await_args.kwargs["max_iterations"], 6)

    def test_timeout_agen_memberi_pesan_santun(self):
        async def _slow_agent(**kwargs):
            await asyncio.sleep(1.0)
            return "terlambat", []

        with patch(
            "submodules.hasanah.maf_workflow.get_llm", return_value=_FakeLLM()
        ), patch(
            "submodules.hasanah.maf_workflow.get_hasanah_tools", return_value=[]
        ), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.recall_async",
            new=AsyncMock(return_value=""),
        ), patch(
            "submodules.hasanah.maf_workflow.run_maf_agent_with_failover", new=_slow_agent
        ), patch(
            "submodules.hasanah.maf_workflow._COMPLEX_TIMEOUT_SEC", 0.05
        ):
            result = asyncio.run(
                hasanah_complex_task_node_async(_state("Jadwal ronda malam ini?"))
            )

        self.assertIn("terlalu lama", result["final_response"].lower())


class TestTokenTracker(unittest.TestCase):
    def test_tulis_ringkas_dan_ekspor(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = TokenUsageTracker(
                db_path=os.path.join(tmp, "token.sqlite3"), autostart=False
            )
            tracker.record(
                task_id="t1", agent_id="hasanah", model="mock-model",
                prompt_tokens=100, completion_tokens=40, latency_ms=120.5,
                source="test",
            )
            tracker.record(
                task_id="t2", agent_id="hasanah", model="mock-model",
                prompt_tokens=50, completion_tokens=10, latency_ms=80.0,
                source="test",
            )
            self.assertEqual(tracker.drain_now(), 2)

            summary = tracker.get_summary()
            self.assertEqual(summary["total_requests"], 2)
            self.assertEqual(summary["total_tokens"], 200)
            item = summary["items"][0]
            self.assertEqual(item["prompt_tokens"], 150)
            self.assertEqual(item["completion_tokens"], 50)

            prom = tracker.export_prometheus_metrics()
            self.assertIn('llm_tokens_total{agent="hasanah",model="mock-model",type="prompt"} 150', prom)
            self.assertIn('llm_requests_total{agent="hasanah",model="mock-model"} 2', prom)
            self.assertIn("llm_token_tracker_queue_depth", prom)


class TestObservability(unittest.TestCase):
    def test_histogram_dan_counter(self):
        metrics = OrchestratorMetrics()
        metrics.observe("hasanah.router", 0.05)
        metrics.observe("hasanah.router", 1.2)
        metrics.increment("hasanah_router_route_total", route="rule")

        summary = metrics.get_summary()
        node = next(n for n in summary["nodes"] if n["node"] == "hasanah.router")
        self.assertEqual(node["count"], 2)
        self.assertGreaterEqual(node["p95_sec"], 1.0)

        prom = metrics.export_prometheus_metrics()
        self.assertIn('orchestrator_node_duration_seconds_count{node="hasanah.router",status="ok"} 2', prom)
        self.assertIn('hasanah_router_route_total{route="rule"} 1', prom)

    def test_timeout_llm_per_role(self):
        self.assertLessEqual(_llm_timeout_for_role("router"), 10)
        self.assertLessEqual(_llm_timeout_for_role("chat"), 15)
        self.assertLessEqual(_llm_timeout_for_role("complex"), 20)


if __name__ == "__main__":
    unittest.main()

