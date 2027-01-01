"""Unit test ekspansi peran Agentic Task Manager (Fase 1-5)."""
from __future__ import annotations

from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx
import pytest

from apps.task_manager import api as tm_api
from apps.task_manager.config import settings
from apps.task_manager.controller import TaskDispatcher
from apps.task_manager.models import (
    ApprovalDecision,
    GoalRecord,
    GoalStatus,
    TaskRecord,
    TaskStatus,
)
from apps.task_manager.notifier import AntiBloatNotifier
from apps.task_manager.service import TaskManagerService
from apps.task_manager.store import SQLiteTaskStore


class _ChainingRetryDispatcher(TaskDispatcher):
    def __init__(self) -> None:
        self.received_payloads: List[Dict[str, Any]] = []
        self.fail_once = True

    async def dispatch(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        self.received_payloads.append(dict(task.payload or {}))
        if task.step_order == 1 and self.fail_once:
            self.fail_once = False
            return {"outcome": "failed", "error": "connection timeout downstream"}
        return {"outcome": "done", "data": {"step": task.step_order, "ok": True}}


@pytest.mark.asyncio
async def test_artifact_chaining_and_transient_retry_backoff() -> None:
    store = SQLiteTaskStore(":memory:")
    dispatcher = _ChainingRetryDispatcher()
    svc = TaskManagerService(store=store, dispatcher=dispatcher)

    g = svc.capture_idea("Riset & Analisis", "Riset data lalu proses", "asep", "shared_tech")
    store.replace_goal_tasks(
        g.id,
        [
            {
                "step_order": 1,
                "title": "Riset Legal",
                "description": "d",
                "target_server": "legal",
                "payload": {"_meta": {"max_retries": 2}},
            },
            {
                "step_order": 2,
                "title": "Sintesis",
                "description": "d",
                "target_server": "knowledge",
                "depends_on_steps": [1],
            },
        ],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")

    # Siklus 1: Step 1 gagal transien -> suspended timer retry_count=1
    c1 = await svc.run_dispatch_cycle()
    assert c1["dispatched"][0]["status"] == TaskStatus.SUSPENDED.value
    tasks_after_c1 = store.list_tasks(goal_id=g.id)
    assert tasks_after_c1[0].resume_trigger is not None
    assert tasks_after_c1[0].resume_trigger["type"] == "timer"
    assert tasks_after_c1[0].result["retry_count"] == 1

    # Paksa timer jatuh tempo -> siklus 2: Step 1 sukses dan membuka Step 2
    store.update_task_state(
        tasks_after_c1[0].id,
        status=TaskStatus.READY,
        clear_resume_trigger=True,
    )
    store.update_goal(g.id, status=GoalStatus.RUNNING)
    await svc.run_dispatch_cycle()

    # Siklus 3: Step 2 menerima _upstream_results dari Step 1 dengan trust=untrusted_external
    c3 = await svc.run_dispatch_cycle()
    assert c3["goal_states"][g.id] == GoalStatus.COMPLETED.value
    step2_payload = dispatcher.received_payloads[-1]
    assert "_upstream_results" in step2_payload
    upstream_entry = step2_payload["_upstream_results"][tasks_after_c1[0].id]
    assert upstream_entry["trust"] == "untrusted_external"
    assert upstream_entry["data"]["step"] == 1


@pytest.mark.asyncio
async def test_budget_guard_halts_at_waiting_human() -> None:
    store = SQLiteTaskStore(":memory:")
    svc = TaskManagerService(store=store, dispatcher=_ChainingRetryDispatcher())
    g = svc.capture_idea(
        "Goal Berbudget",
        "Uji batas anggaran",
        "asep",
        "shared_tech",
        metadata={"budget": {"max_dispatches": 1, "max_llm_tasks": 1}},
    )
    store.replace_goal_tasks(
        g.id,
        [
            {"step_order": 1, "title": "Step 1", "description": "d", "target_server": "core"},
            {"step_order": 2, "title": "Step 2", "description": "d", "depends_on_steps": [1]},
        ],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")
    # Simulasikan 1 dispatch sudah terjadi sebelumnya
    store.record_event(g.id, "task_dispatched", "controller", {"category": "general"})

    c = await svc.run_dispatch_cycle()
    assert c["dispatched"][0]["status"] == TaskStatus.WAITING_HUMAN.value
    assert c["goal_states"][g.id] == GoalStatus.WAITING_HUMAN.value


@pytest.mark.asyncio
async def test_coding_and_web_blueprints_and_overlap_detection() -> None:
    store = SQLiteTaskStore(":memory:")
    svc = TaskManagerService(store=store)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 8009:
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "risk_level": "low",
                        "priority_band": "medium",
                        "suggested_tools": ["knowledge_search"],
                        "routing": {"target_server": "knowledge"},
                    },
                },
            )
        return httpx.Response(200, json={"success": True, "data": {}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        g_code = svc.capture_idea(
            "Refactor Modul Rust",
            "Perbaiki bug refactor kode python dan tambah unit test",
            "asep",
            "shared_tech",
        )
        p_code = await svc.ground_and_plan(g_code.id, http_client=client)
        assert p_code["tasks"][0]["target_server"] == "fs"
        assert p_code["tasks"][0]["suggested_tool"] == "octofs_tree"
        assert p_code["tasks"][3]["category"] == "hitl"

        g_web = svc.capture_idea(
            "Pantau Web Portal",
            "Scrape website https://portal.kemendagri.go.id/berita untuk update terbaru",
            "asep",
            "shared_tech",
        )
        p_web = await svc.ground_and_plan(g_web.id, http_client=client)
        assert p_web["tasks"][0]["suggested_tool"] == "rust_scrape_url"
        assert p_web["tasks"][0]["payload"]["url"] == "https://portal.kemendagri.go.id/berita"

        # Overlap check pada ide coding kedua
        g_code2 = svc.capture_idea(
            "Audit Refactor Rust Lanjutan",
            "Refactor kode python dan unit test modul orchestrator",
            "asep",
            "shared_tech",
        )
        p_code2 = await svc.ground_and_plan(g_code2.id, http_client=client)
        related = p_code2["goal"]["grounding_summary"]["related_active_goals"]
        assert any(r["id"] == g_code.id for r in related)


def test_control_plane_detail_retry_and_meta_overview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "admin_token", "")
    store = SQLiteTaskStore(":memory:")
    svc = TaskManagerService(store=store, notifier=AntiBloatNotifier(enabled=False))
    tm_api.set_task_manager_service(svc)
    client = TestClient(tm_api.app)

    g = svc.capture_idea("Detail Uji", "Cek endpoint detail dan retry", "asep", "shared_tech")
    tasks = store.replace_goal_tasks(
        g.id,
        [{"step_order": 1, "title": "Langkah Gagal", "description": "d"}],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")
    store.update_task_state(tasks[0].id, status=TaskStatus.FAILED, result={"error": "boom"})

    detail_res = client.get(f"/api/v1/goals/{g.id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["goal"]["id"] == g.id
    assert len(detail_res.json()["tasks"]) == 1

    retry_res = client.post(f"/api/v1/tasks/{tasks[0].id}/retry", json={"actor": "asep"})
    assert retry_res.status_code == 200
    assert retry_res.json()["task"]["status"] == TaskStatus.READY.value

    meta_res = client.get("/api/v1/meta/overview")
    assert meta_res.status_code == 200
    assert meta_res.json()["cron_jobs_registered"] >= 1


def test_task_manager_tick_runner() -> None:
    from scripts.ops import task_manager_tick

    fake_resp = MagicMock()
    fake_resp.json.return_value = {"success": True, "data": {"dispatched": []}}
    fake_resp.raise_for_status.return_value = None
    with patch.object(task_manager_tick.httpx, "post", return_value=fake_resp) as post_mock:
        res = task_manager_tick.run_tick("http://127.0.0.1:8010", max_dispatches=3)
    assert res["success"] is True
    assert post_mock.call_args.kwargs["json"]["payload"] == {"max_dispatches": 3}
