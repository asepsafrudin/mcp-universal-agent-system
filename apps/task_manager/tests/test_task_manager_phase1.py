"""Unit test Fase 1 Agentic Task Manager (Proposal #29)."""
from __future__ import annotations

import json
import pytest
import httpx

from apps.task_manager.models import ApprovalDecision, GoalStatus, TaskStatus
from apps.task_manager.service import TaskManagerService
from apps.task_manager.store import SQLiteTaskStore
from servers.orchestrator.tools import task_manager_tools


def _mock_transport(fail_servers: set[str] | None = None) -> httpx.MockTransport:
    fail_servers = fail_servers or set()

    def handler(request: httpx.Request) -> httpx.Response:
        port = request.url.port
        if port == 8005 and "knowledge" not in fail_servers:
            return httpx.Response(200, json={"success": True, "data": {"hits": ["uu23"]}})
        if port == 8004 and "memory" not in fail_servers:
            return httpx.Response(200, json={"success": True, "data": {"memories": []}})
        if port == 8006 and "skills" not in fail_servers:
            return httpx.Response(200, json={"success": True, "data": {"skills": ["notulensi"]}})
        if port == 8009 and "decision" not in fail_servers:
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "risk_level": "medium",
                        "priority_band": "high",
                        "requires_human_review": True,
                        "routing": {"target_server": "legal"},
                    },
                },
            )
        return httpx.Response(503, json={"success": False, "error": "service unavailable"})

    return httpx.MockTransport(handler)


def test_capture_idea_rejects_default_namespace() -> None:
    svc = TaskManagerService(store=SQLiteTaskStore(":memory:"))
    with pytest.raises(ValueError, match="default"):
        svc.capture_idea(
            title="Ide Uji",
            raw_idea="Susun telaahan regulasi baru",
            owner_id="asep",
            namespace="default",
        )


@pytest.mark.asyncio
async def test_idea_to_plan_pilot_legal_office_and_approve() -> None:
    svc = TaskManagerService(store=SQLiteTaskStore(":memory:"))
    goal = svc.capture_idea(
        title="Telaahan Regulasi Pengawasan Daerah",
        raw_idea="Riset peraturan terkait pembinaan pengawasan dan susun draf nota dinas",
        owner_id="asep",
        namespace="puu:bangda:asep",
        source_channel="whatsapp",
    )
    assert goal.status == GoalStatus.IDEA

    async with httpx.AsyncClient(transport=_mock_transport()) as client:
        planned = await svc.ground_and_plan(goal.id, http_client=client)

    assert planned["goal"]["status"] == GoalStatus.AWAITING_APPROVAL.value
    assert planned["goal"]["priority_band"] == "high"
    assert planned["goal"]["grounding_summary"]["fully_grounded"] is True
    assert len(planned["tasks"]) == 4
    assert planned["tasks"][0]["target_server"] == "legal"
    assert planned["tasks"][3]["target_server"] == "office"
    assert planned["tasks"][1]["depends_on"] == [planned["tasks"][0]["id"]]
    assert planned["approval"]["decision"] is None

    approved = svc.decide_goal(
        goal.id, ApprovalDecision.APPROVE, decided_by="asep", notes="Lanjut"
    )
    assert approved["goal"]["status"] == GoalStatus.RUNNING.value
    assert approved["tasks"][0]["status"] == TaskStatus.READY.value
    assert approved["tasks"][1]["status"] == TaskStatus.BLOCKED.value
    assert approved["approval"]["decision"] == ApprovalDecision.APPROVE.value

    detail = svc.get_goal_detail(goal.id)
    assert detail is not None
    event_types = {e["event_type"] for e in detail["events"]}
    assert {"idea_captured", "goal_planned_awaiting_approval", "approval_approve"} <= event_types


@pytest.mark.asyncio
async def test_grounding_reports_degraded_sources_honestly() -> None:
    svc = TaskManagerService(store=SQLiteTaskStore(":memory:"))
    goal = svc.capture_idea(
        title="Audit Internal",
        raw_idea="Evaluasi kinerja triwulan",
        owner_id="asep",
        namespace="shared_tech",
    )
    async with httpx.AsyncClient(
        transport=_mock_transport(fail_servers={"knowledge", "skills"})
    ) as client:
        planned = await svc.ground_and_plan(goal.id, http_client=client)

    summary = planned["goal"]["grounding_summary"]
    assert summary["fully_grounded"] is False
    degraded_names = {d["server"] for d in summary["degraded_sources"]}
    assert degraded_names == {"knowledge", "skills"}


def test_park_and_reject_decisions() -> None:
    svc = TaskManagerService(store=SQLiteTaskStore(":memory:"))
    g1 = svc.capture_idea("Ide 1", "Gagasan satu", "asep", "shared_tech")
    svc.store.replace_goal_tasks(
        g1.id,
        [{"step_order": 1, "title": "Langkah 1", "description": "Detail"}],
    )
    svc.store.create_approval_request(g1.id, "Review")
    parked = svc.decide_goal(g1.id, ApprovalDecision.PARK, "asep")
    assert parked["goal"]["status"] == GoalStatus.PARKED.value

    rejected = svc.decide_goal(g1.id, ApprovalDecision.REJECT, "asep")
    assert rejected["goal"]["status"] == GoalStatus.CANCELLED.value
    assert rejected["tasks"][0]["status"] == TaskStatus.CANCELLED.value


@pytest.mark.asyncio
async def test_orchestrator_mcp_tools_integration(monkeypatch: pytest.MonkeyPatch) -> None:
    svc = TaskManagerService(store=SQLiteTaskStore(":memory:"))
    monkeypatch.setattr(task_manager_tools, "_service", svc)

    cap_res = await task_manager_tools.GoalCaptureTool().execute(
        {
            "title": "Riset Permendagri",
            "raw_idea": "Analisis regulasi dan buat nota dinas",
            "owner_id": "asep",
            "namespace": "shared_tech",
        }
    )
    assert cap_res.success
    goal_id = cap_res.data["id"]

    plan_res = await task_manager_tools.GoalPlanTool().execute({"goal_id": goal_id})
    assert plan_res.success
    assert len(plan_res.data["tasks"]) == 4

    list_res = await task_manager_tools.TaskListTool().execute({"goal_id": goal_id})
    assert list_res.success
    assert list_res.data["count"] == 4

    app_res = await task_manager_tools.TaskApproveTool().execute(
        {"goal_id": goal_id, "decision": "approve", "decided_by": "asep"}
    )
    assert app_res.success
    assert app_res.data["goal"]["status"] == "running"
    assert json.loads(json.dumps(app_res.data))["tasks"][0]["status"] == "ready"
