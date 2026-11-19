"""
Unit tests untuk Hard-Lock Akun Tunggal & Whitelist Specialist MAF Agents di Satria Bot.
"""

import asyncio
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from submodules.satria.specialist_runner import (  # noqa: E402
    ALLOWED_SPECIALIST_AGENTS,
    ALLOWED_SUPERADMIN_ID,
    execute_specialist_agent,
    is_authorized_superadmin,
    list_specialist_agents,
    set_specialist_caller_context,
)
from submodules.satria.tools import get_satria_tools  # noqa: E402


class TestSpecialistRunnerHardLock(unittest.TestCase):
    def test_authorized_superadmin_exact_match(self):
        self.assertTrue(is_authorized_superadmin("superadmin", ALLOWED_SUPERADMIN_ID))
        self.assertFalse(is_authorized_superadmin("superadmin", "999999999@lid"))
        self.assertFalse(is_authorized_superadmin("superadmin", ""))
        self.assertFalse(is_authorized_superadmin("kantor", ALLOWED_SUPERADMIN_ID))
        self.assertFalse(is_authorized_superadmin("keluarga", ALLOWED_SUPERADMIN_ID))

    def test_tools_exposed_only_for_whitelisted_superadmin(self):
        tools_ok, _ = get_satria_tools("superadmin", "halo", effective_user_id=ALLOWED_SUPERADMIN_ID)
        names_ok = {getattr(t, "name", "") for t in tools_ok}
        self.assertIn("run_specialist_agent", names_ok)
        self.assertIn("list_specialist_agents", names_ok)

        for seg, uid in [
            ("superadmin", "other_admin@lid"),
            ("superadmin", ""),
            ("kantor", ALLOWED_SUPERADMIN_ID),
            ("keluarga", ALLOWED_SUPERADMIN_ID),
            ("ghs", ALLOWED_SUPERADMIN_ID),
        ]:
            tools_denied, _ = get_satria_tools(seg, "halo", effective_user_id=uid)
            names_denied = {getattr(t, "name", "") for t in tools_denied}
            self.assertNotIn("run_specialist_agent", names_denied)
            self.assertNotIn("list_specialist_agents", names_denied)

    def test_list_specialist_agents_double_gate(self):
        set_specialist_caller_context("superadmin", "intruder@lid")
        res_denied = list_specialist_agents.invoke({})
        self.assertIn("[DITOLAK]", res_denied)

        set_specialist_caller_context("superadmin", ALLOWED_SUPERADMIN_ID)
        res_ok = list_specialist_agents.invoke({})
        for key in ("legal_drafting", "legal_counsel", "nd_laporan", "memory"):
            self.assertIn(key, res_ok)

    def test_execute_rejects_unauthorized_user_and_non_whitelist_agent(self):
        res_user = asyncio.run(
            execute_specialist_agent(
                agent_name="legal_counsel",
                task_prompt="Analisis pasal 1",
                user_segment="superadmin",
                effective_user_id="intruder@lid",
            )
        )
        self.assertIn("[DITOLAK]", res_user)

        for bad_agent in ("coding", "general", "gdrive", "bash"):
            res_agent = asyncio.run(
                execute_specialist_agent(
                    agent_name=bad_agent,
                    task_prompt="Jalankan sesuatu",
                    user_segment="superadmin",
                    effective_user_id=ALLOWED_SUPERADMIN_ID,
                )
            )
            self.assertIn("[DITOLAK]", res_agent)

    def test_all_four_whitelisted_agents_run_with_mock_llm(self):
        fake_runner = AsyncMock(return_value=("Hasil analisis spesialis.", ["search_mcp_knowledge"]))
        with (
            patch("submodules.satria.specialist_runner.get_llm", return_value=object()),
            patch("submodules.satria.specialist_runner.run_maf_agent_with_failover", fake_runner),
        ):
            for agent_key in ALLOWED_SPECIALIST_AGENTS:
                res = asyncio.run(
                    execute_specialist_agent(
                        agent_name=agent_key,
                        task_prompt=f"Uji tugas untuk {agent_key}",
                        user_segment="superadmin",
                        effective_user_id=ALLOWED_SUPERADMIN_ID,
                        task_id="test-conv-1",
                    )
                )
                self.assertIn(ALLOWED_SPECIALIST_AGENTS[agent_key]["display_name"], res)
                self.assertIn("Hasil analisis spesialis.", res)
        self.assertEqual(fake_runner.await_count, 4)


if __name__ == "__main__":
    unittest.main()
