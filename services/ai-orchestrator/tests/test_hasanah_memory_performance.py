"""
Regresi performa & fungsional memori HasanahBot (Fase 1 audit 30 Nov 2026).

Mengunci empat kontrak:
1. `recall()` sinkron TIDAK boleh memblokir event loop (langsung "" < 0,5 s).
2. `recall_async()` memanggil hook LTM asinkron dan mengembalikan konteks.
3. `generate_ltm_embedding()` memotong teks panjang agar all-minilm tidak HTTP 500.
4. Node context memory menjalankan simpan LTM di luar event loop (tidak memblokir).
"""

import asyncio
import os
import sys
import time
import unittest
from unittest.mock import AsyncMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

import mcp_tools  # noqa: E402
from shared.llm_provider import MAFChatResponse  # noqa: E402
from shared.maf_harness import HumanMessage, MemForgeContextAdapter  # noqa: E402
from submodules.hasanah.maf_workflow import (  # noqa: E402
    hasanah_context_memory_node_async,
    run_hasanah_orchestrator,
)


class _FakeLLM:
    def __init__(self, reply_text: str = "Mock MAF Reply"):
        self.model_name = "mock-maf-model"
        self.reply_text = reply_text
        self.calls = []

    async def ainvoke(self, messages, config=None):
        self.calls.append(messages)
        return MAFChatResponse(content=self.reply_text, model=self.model_name)

    def invoke(self, messages, config=None):
        self.calls.append(messages)
        return MAFChatResponse(content=self.reply_text, model=self.model_name)


class _FakeOllamaResponse:
    def raise_for_status(self) -> None:
        return None

    def json(self):
        return {"embedding": [0.01] * 384}


class TestRecallNonBlocking(unittest.TestCase):
    def test_recall_sinkron_di_dalam_loop_tidak_memblokir(self):
        async def _run():
            started = time.perf_counter()
            result = MemForgeContextAdapter.recall("tes memori", "ghs", "628123")
            return result, time.perf_counter() - started

        result, elapsed = asyncio.run(_run())
        self.assertEqual(result, "")
        self.assertLess(elapsed, 0.5, "recall sinkron di event loop tidak boleh memblokir")

    def test_recall_async_memakai_hook_asinkron(self):
        async def _run():
            with patch(
                "memory.hooks.recall_context_hook",
                new=AsyncMock(return_value="KONTEKS LTM"),
            ):
                started = time.perf_counter()
                result = await MemForgeContextAdapter.recall_async("tes", "ghs", "628123")
                return result, time.perf_counter() - started

        result, elapsed = asyncio.run(_run())
        self.assertEqual(result, "KONTEKS LTM")
        self.assertLess(elapsed, 0.5)


class TestLtmEmbeddingTruncation(unittest.TestCase):
    def test_prompt_dipotong_di_bawah_batas_konteks(self):
        captured = {}

        def fake_post(url, json=None, timeout=None):
            captured.update(json or {})
            return _FakeOllamaResponse()

        with patch.object(mcp_tools.requests, "post", side_effect=fake_post):
            embedding = mcp_tools.generate_ltm_embedding("x" * 1800)

        self.assertEqual(len(embedding), 384)
        self.assertEqual(captured.get("model"), mcp_tools.LTM_EMBEDDING_MODEL)
        self.assertLessEqual(len(captured.get("prompt", "")), mcp_tools.LTM_EMBEDDING_MAX_CHARS)

    def test_teks_kosong_tidak_memanggil_ollama(self):
        with patch.object(mcp_tools.requests, "post") as mock_post:
            self.assertEqual(mcp_tools.generate_ltm_embedding("   "), [])
            mock_post.assert_not_called()


class TestWorkflowMemoryPath(unittest.TestCase):
    def test_general_chat_memanggil_recall_async(self):
        fake_llm = _FakeLLM("Baik, siap membantu warga GHS.")
        recall_mock = AsyncMock(return_value="konteks warga")
        with patch(
            "submodules.hasanah.maf_workflow.get_llm", return_value=fake_llm
        ), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.recall_async",
            new=recall_mock,
        ):
            started = time.perf_counter()
            reply = asyncio.run(
                run_hasanah_orchestrator(
                    user_id="628123456789@s.whatsapp.net",
                    platform="whatsapp",
                    message="terima kasih infonya",
                    sender_id="628123456789",
                    sender_name="Warga",
                )
            )
            elapsed = time.perf_counter() - started

        recall_mock.assert_awaited_once()
        self.assertEqual(recall_mock.call_args.kwargs["tool_domain"], "ghs")
        self.assertIn("membantu", reply)
        self.assertLess(elapsed, 0.5, "jalur chat dengan mock tidak boleh menunggu recall sinkron")

    def test_simpan_ltm_dijalankan_di_luar_event_loop(self):
        observed = {}

        def fake_invoke(payload):
            try:
                asyncio.get_running_loop()
                observed["in_loop"] = True
            except RuntimeError:
                observed["in_loop"] = False
            observed["content_len"] = len(payload.get("dense_content", ""))
            return "ok"

        state = {
            "final_response": "Jawaban panjang HasanahBot untuk warga GHS. " * 5,
            "user_id": "628123456789",
            "sender_name": "Warga",
            "conversation_id": "conv-1",
            "messages": [HumanMessage(content="Bagaimana aturan ronda?")],
        }
        with patch(
            "submodules.hasanah.maf_workflow.save_ltm_memory.invoke",
            side_effect=fake_invoke,
        ), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.remember"
        ):
            result = asyncio.run(hasanah_context_memory_node_async(state))

        self.assertFalse(observed["in_loop"], "simpan LTM harus berjalan di thread terpisah")
        self.assertLessEqual(observed["content_len"], 1800)
        self.assertEqual(result["final_response"], state["final_response"])


if __name__ == "__main__":
    unittest.main()

