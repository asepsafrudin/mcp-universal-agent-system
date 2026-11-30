"""
Regresi Fase 3 orchestrator:
1. Klien LLM dipakai ulang (connection pooling) per event loop.
2. Batas konkurensi/antrean task: tolak saat penuh, registry bersih setelah selesai.
3. Gauge task tertunda terekspor.
"""

import asyncio
import os
import sys
import unittest
from unittest.mock import patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

import main as orch_main  # noqa: E402
from shared.llm_provider import MAFChatClientWrapper  # noqa: E402
from shared.observability import OrchestratorMetrics  # noqa: E402


class TestSharedClientReuse(unittest.TestCase):
    def test_klien_dipakai_ulang(self):
        wrapper = MAFChatClientWrapper(
            candidates=[
                {
                    "provider": "groq",
                    "api_key": "dummy-key",
                    "base_url": "https://api.groq.com/openai/v1",
                    "model": "dummy-model",
                    "temperature": 0,
                    "timeout": 5,
                    "max_retries": 1,
                }
            ],
            max_iterations=6,
        )

        async def _run():
            first, _ = wrapper.build_shared_chat_client()
            second, _ = wrapper.build_shared_chat_client()
            return first, second

        first, second = asyncio.run(_run())
        self.assertIs(first, second)


class TestTaskConcurrency(unittest.TestCase):
    @staticmethod
    def _req():
        return orch_main.ChatRequest(
            platform="whatsapp",
            user_id="628123@s.whatsapp.net",
            message="halo",
            webhook_url="http://127.0.0.1:3001/webhook/whatsapp",
        )

    def test_tolak_saat_antrean_penuh(self):
        with patch.object(orch_main, "AI_TASK_MAX_PENDING", 0):
            self.assertIsNone(orch_main._spawn_ai_task(self._req()))

    def test_registry_dan_gauge_bersih_setelah_selesai(self):
        async def fake_process(req, forced_submodule=None, _guard_checked=False):
            await asyncio.sleep(0.01)

        async def _run():
            with patch.object(orch_main, "process_ai_task", fake_process), patch.object(
                orch_main, "AI_TASK_MAX_PENDING", 50
            ):
                task = orch_main._spawn_ai_task(self._req())
                self.assertIsNotNone(task)
                gauge_awal = orch_main.orchestrator_metrics.get_summary()["gauges"].get(
                    "orchestrator_pending_tasks"
                )
                await task
                await asyncio.sleep(0)
                return gauge_awal, len(orch_main.AI_TASK_REGISTRY)

        gauge_awal, sisa = asyncio.run(_run())
        self.assertEqual(gauge_awal, 1)
        self.assertEqual(sisa, 0)
        self.assertEqual(
            orch_main.orchestrator_metrics.get_summary()["gauges"].get(
                "orchestrator_pending_tasks"
            ),
            0,
        )


class TestGaugeExport(unittest.TestCase):
    def test_gauge_muncul_di_prometheus(self):
        metrics = OrchestratorMetrics()
        metrics.set_gauge("orchestrator_pending_tasks", 3)
        text = metrics.export_prometheus_metrics()
        self.assertIn('orchestrator_gauge{name="orchestrator_pending_tasks"} 3.0', text)


if __name__ == "__main__":
    unittest.main()
