"""
Suite Pengujian End-to-End Migrasi LangGraph -> Microsoft Agent Framework (MAF v1.19.0)
Mencakup:
1. MAFHasanahWorkflow (sapaan cepat, general chat, complex task GHS, isolasi LTM ghs:*)
2. MAFSatriaWorkflow (RBAC superadmin vs kantor untuk backend status, regulasi & _log_kb_query, generate_briefing)
3. Dispatcher run_orchestrator() (Hasanah vs Satria)
4. Verifikasi AST bahwa modul produksi bebas impor langgraph dan langchain_*
"""

import ast
import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from graph import generate_briefing, run_hasanah_orchestrator, run_orchestrator, run_satria_orchestrator  # noqa: E402
from rbac import USER_SEGMENTS  # noqa: E402
from shared.llm_provider import MAFChatResponse  # noqa: E402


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


class TestMAFHasanahWorkflow(unittest.TestCase):
    def test_fast_greeting_hasanah(self):
        reply = asyncio.run(
            run_hasanah_orchestrator(
                user_id="120363000000@g.us",
                platform="whatsapp",
                message="halo",
                group_name="Paguyuban GHS",
            )
        )
        self.assertIn("HasanahBot", reply)

    def test_general_chat_hasanah_uses_ghs_namespace(self):
        fake_llm = _FakeLLM("Waalaikumsalam, ada yang bisa dibantu warga GHS?")
        recall_mock = AsyncMock(return_value="")
        with patch("submodules.hasanah.maf_workflow.get_llm", return_value=fake_llm), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.recall_async", new=recall_mock
        ):
            reply = asyncio.run(
                run_hasanah_orchestrator(
                    user_id="247871219699963@lid",
                    platform="whatsapp",
                    message="assalamualaikum",
                    sender_id="247871219699963@lid",
                    sender_name="Wawan",
                )
            )
            self.assertIn("warga GHS", reply)
            recall_mock.assert_awaited_once()
            self.assertEqual(recall_mock.call_args.kwargs["tool_domain"], "ghs")

    def test_complex_task_hasanah_and_ltm_save(self):
        fake_llm = _FakeLLM("Aturan ronda warga GHS mewajibkan jadwal bergilir per blok.")
        recall_mock = AsyncMock(return_value="")
        with patch("submodules.hasanah.maf_workflow.get_llm", return_value=fake_llm), patch(
            "submodules.hasanah.maf_workflow.MemForgeContextAdapter.recall_async", new=recall_mock
        ), patch("submodules.hasanah.maf_workflow.MemForgeContextAdapter.remember") as mock_remember, patch(
            "submodules.hasanah.maf_workflow.save_ltm_memory.invoke"
        ) as mock_save_ltm:
            reply = asyncio.run(
                run_hasanah_orchestrator(
                    user_id="120363000000@g.us",
                    platform="whatsapp",
                    message="Bagaimana aturan jadwal ronda warga di AD/ART?",
                    sender_id="247871219699963@lid",
                    sender_name="Wawan",
                    group_name="Paguyuban GHS",
                )
            )
            self.assertIn("ronda", reply.lower())
            mock_save_ltm.assert_called_once()
            mock_remember.assert_called_once()
            self.assertEqual(mock_remember.call_args.kwargs["tool_domain"], "ghs")


class TestMAFSatriaWorkflow(unittest.TestCase):
    def setUp(self):
        USER_SEGMENTS["satria_admin_test"] = {"name": "Admin Test", "segment": "superadmin"}
        USER_SEGMENTS["satria_kantor_test"] = {"name": "Staf Kantor", "segment": "kantor"}

    def test_fast_greeting_satria(self):
        reply = asyncio.run(
            run_satria_orchestrator(
                user_id="satria_kantor_test",
                platform="whatsapp",
                message="ping",
            )
        )
        self.assertEqual(reply, "Halo! Ada yang bisa saya bantu?")

    def test_backend_status_rbac_guard(self):
        router_llm = _FakeLLM("COMPLEX_TASK")
        with patch("submodules.satria.maf_workflow.get_llm", return_value=router_llm):
            reply = asyncio.run(
                run_satria_orchestrator(
                    user_id="satria_kantor_test",
                    platform="whatsapp",
                    message="tolong cek status backend server aktif sekarang",
                )
            )
        self.assertIn("role: superadmin", reply)

    def test_backend_status_superadmin_prefetch(self):
        router_llm = _FakeLLM("COMPLEX_TASK")
        agent_llm = _FakeLLM("Status sistem backend: semua layanan sehat.")

        def _llm_selector(role, platform, ecc_persona=None):
            return router_llm if role == "router" else agent_llm

        with patch("submodules.satria.maf_workflow.get_llm", side_effect=_llm_selector), patch(
            "submodules.satria.maf_workflow.get_backend_status.invoke", return_value="OK:8002-8014"
        ) as mock_status:
            reply = asyncio.run(
                run_satria_orchestrator(
                    user_id="satria_admin_test",
                    platform="whatsapp",
                    message="cek status backend sekarang",
                )
            )
        mock_status.assert_called_once_with({})
        self.assertIn("sehat", reply)

    def test_regulation_query_kb_audit_logging(self):
        router_llm = _FakeLLM("COMPLEX_TASK")
        agent_llm = _FakeLLM("Jawaban regulasi tanpa memanggil tool RAG.")

        def _llm_selector(role, platform, ecc_persona=None):
            return router_llm if role == "router" else agent_llm

        with patch("submodules.satria.maf_workflow.get_llm", side_effect=_llm_selector), patch(
            "submodules.satria.maf_workflow.MemForgeContextAdapter.recall_async", new=AsyncMock(return_value="")
        ), patch("submodules.satria.maf_workflow.MemForgeContextAdapter.remember") as mock_rem, patch(
            "submodules.satria.maf_workflow.save_ltm_memory.invoke"
        ), patch(
            "submodules.satria.maf_workflow._log_kb_query"
        ) as mock_log_kb:
            reply = asyncio.run(
                run_satria_orchestrator(
                    user_id="satria_kantor_test",
                    platform="whatsapp",
                    message="carikan pasal UU 23 tahun 2014 tentang urusan pemerintahan",
                )
            )
            self.assertIn("regulasi", reply.lower())
            mock_log_kb.assert_called_once()
            self.assertEqual(mock_rem.call_args.kwargs["tool_domain"], "regulation")

    def test_generate_briefing_and_dispatcher(self):
        fake_llm = _FakeLLM("Selamat pagi tim! Tetap semangat hari ini.")
        with patch("submodules.satria.maf_workflow.get_llm", return_value=fake_llm):
            briefing = asyncio.run(generate_briefing("Tim PUU"))
            self.assertIn("Selamat pagi", briefing)

        ghs_reply = asyncio.run(
            run_orchestrator(
                user_id="120363000000@g.us",
                platform="whatsapp",
                message="halo",
                group_name="Paguyuban GHS",
            )
        )
        self.assertIn("HasanahBot", ghs_reply)


class TestZeroLangChainDependencies(unittest.TestCase):
    def test_production_modules_free_of_langgraph_and_langchain(self):
        orch_root = Path(_ORCHESTRATOR_DIR)
        target_files = [
            orch_root / "graph.py",
            orch_root / "main.py",
            orch_root / "mcp_tools.py",
            orch_root / "mcp_bridge.py",
            orch_root / "token_callback.py",
            orch_root / "memory_extract.py",
            orch_root / "sync_ghs_doc.py",
            orch_root / "shared" / "llm_provider.py",
            orch_root / "shared" / "maf_harness.py",
            orch_root / "shared" / "tool_adapter.py",
            *sorted((orch_root / "submodules" / "hasanah").glob("*.py")),
            *sorted((orch_root / "submodules" / "satria").glob("*.py")),
        ]

        forbidden_prefixes = ("langgraph", "langchain")
        violations = []

        for file_path in target_files:
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(file_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith(forbidden_prefixes):
                            violations.append(f"{file_path.name}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod.startswith(forbidden_prefixes):
                        violations.append(f"{file_path.name}: from {mod} import ...")

        self.assertEqual(violations, [], f"Impor legacy masih ditemukan: {violations}")


if __name__ == "__main__":
    unittest.main()
