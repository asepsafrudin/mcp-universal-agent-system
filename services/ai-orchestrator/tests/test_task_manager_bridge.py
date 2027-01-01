"""Unit test RBAC & bridge tool Agentic Task Manager di Satria Bot (`services/ai-orchestrator`)."""
from __future__ import annotations

import os
import sys
from unittest.mock import MagicMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from submodules.satria import task_manager_bridge as tmb  # noqa: E402
from submodules.satria.tools import get_satria_tools  # noqa: E402


def test_task_manager_tools_rbac_gating() -> None:
    msg = "Tolong jadikan tugas di task manager untuk rencana kerja regulasi baru"

    kantor_tools, _ = get_satria_tools(user_segment="kantor", last_user_msg=msg)
    kantor_names = {t.name for t in kantor_tools}
    assert {"tm_capture_goal", "tm_list_goals", "tm_resume_task"} <= kantor_names
    assert "tm_approve_goal" not in kantor_names

    sa_tools, _ = get_satria_tools(user_segment="superadmin", last_user_msg=msg)
    sa_names = {t.name for t in sa_tools}
    assert {"tm_capture_goal", "tm_list_goals", "tm_resume_task", "tm_approve_goal"} <= sa_names

    keluarga_tools, _ = get_satria_tools(user_segment="keluarga", last_user_msg=msg)
    keluarga_names = {t.name for t in keluarga_tools}
    assert "tm_capture_goal" not in keluarga_names
    assert "tm_approve_goal" not in keluarga_names


def test_tm_capture_and_approve_calls_orchestrator() -> None:
    tools = tmb.get_task_manager_tools(
        user_segment="superadmin",
        last_user_msg="jadikan tugas baru di task manager",
        effective_user_id="aseps",
    )
    by_name = {t.name: t for t in tools}

    def fake_post(url: str, json: dict, timeout: float):  # noqa: A002
        resp = MagicMock()
        tool = json["tool"]
        if tool == "goal_capture":
            resp.json.return_value = {"success": True, "data": {"id": "goal_123"}}
        elif tool == "goal_plan":
            resp.json.return_value = {"success": True, "data": {"tasks": [{}, {}]}}
        elif tool == "task_approve":
            resp.json.return_value = {
                "success": True,
                "data": {"goal": {"id": "goal_123", "status": "running"}},
            }
        return resp

    with patch.object(tmb.httpx, "post", side_effect=fake_post):
        cap_out = by_name["tm_capture_goal"].invoke(
            {"title": "Uji", "raw_idea": "Ide uji", "auto_plan": True}
        )
        app_out = by_name["tm_approve_goal"].invoke(
            {"goal_id": "goal_123", "decision": "approve"}
        )

    assert "goal_123" in cap_out
    assert "2 langkah" in cap_out
    assert "running" in app_out
