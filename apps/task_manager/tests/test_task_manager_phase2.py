"""Unit test Fase 2 Agentic Task Manager — Closed-Loop & Controlled Multi-Tasking."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import pytest

from apps.task_manager.controller import (
    ConcurrencyLimits,
    TaskDispatcher,
)
from apps.task_manager.models import (
    ApprovalDecision,
    GoalRecord,
    GoalStatus,
    TaskRecord,
    TaskStatus,
)
from apps.task_manager.service import TaskManagerService
from apps.task_manager.store import SQLiteTaskStore
from servers.orchestrator.tools import task_manager_tools


class _StubDispatcher(TaskDispatcher):
    """Dispatcher deterministik untuk menguji konkurensi, suspend, dan HITL."""

    def __init__(self, suspend_titles: set[str] | None = None) -> None:
        self.dispatched: List[str] = []
        self.suspend_titles = suspend_titles or set()

    async def dispatch(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        self.dispatched.append(f"{goal.title}:{task.title}")
        if task.title in self.suspend_titles:
            return {
                "outcome": "suspended",
                "data": {"waiting_for": "whatsapp_reply"},
                "resume_trigger": {"type": "whatsapp_reply"},
            }
        if task.category == "hitl" or (
            task.requires_human_review
            and (task.resume_trigger or {}).get("approved") is not True
        ):
            return {
                "outcome": "waiting_human",
                "data": {"reason": "Butuh approval"},
                "resume_trigger": {"type": "human_approval", "task_id": task.id},
            }
        return {"outcome": "done", "data": {"ok": True}}


@pytest.mark.asyncio
async def test_controlled_multitasking_concurrency_and_priority() -> None:
    store = SQLiteTaskStore(":memory:")
    dispatcher = _StubDispatcher()
    limits = ConcurrencyLimits(
        max_total=2,
        per_category={"io": 1, "llm": 1, "general": 2, "hitl": 1},
    )
    svc = TaskManagerService(store=store, dispatcher=dispatcher, limits=limits)

    g_low = svc.capture_idea("Goal Low", "Tugas rendah", "asep", "shared_tech")
    store.update_goal(g_low.id, priority_band="low")
    store.replace_goal_tasks(
        g_low.id,
        [
            {"step_order": 1, "title": "IO-Low", "description": "d", "category": "io"},
        ],
    )
    svc.decide_goal(g_low.id, ApprovalDecision.APPROVE, "asep")

    g_high = svc.capture_idea("Goal High", "Tugas tinggi", "asep", "shared_tech")
    store.update_goal(g_high.id, priority_band="high")
    store.replace_goal_tasks(
        g_high.id,
        [
            {"step_order": 1, "title": "IO-High", "description": "d", "category": "io"},
            {"step_order": 2, "title": "LLM-High", "description": "d", "category": "llm"},
        ],
    )
    svc.decide_goal(g_high.id, ApprovalDecision.APPROVE, "asep")

    # Siklus 1: max_total=2 dan io=1, jadi IO-High menang atas IO-Low, dan LLM-High ikut jalan paralel.
    cycle1 = await svc.run_dispatch_cycle()
    assert set(dispatcher.dispatched) == {"Goal High:IO-High", "Goal High:LLM-High"}
    assert cycle1["goal_states"][g_high.id] == GoalStatus.COMPLETED.value

    # Siklus 2: giliran IO-Low selesai.
    cycle2 = await svc.run_dispatch_cycle()
    assert dispatcher.dispatched[-1] == "Goal Low:IO-Low"
    assert cycle2["goal_states"][g_low.id] == GoalStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_suspend_and_resume_by_timer_and_webhook() -> None:
    store = SQLiteTaskStore(":memory:")
    dispatcher = _StubDispatcher(suspend_titles={"Tunggu Balasan"})
    svc = TaskManagerService(store=store, dispatcher=dispatcher)

    g = svc.capture_idea("Follow Up", "Kirim dan tunggu balasan", "asep", "shared_tech")
    tasks = store.replace_goal_tasks(
        g.id,
        [
            {"step_order": 1, "title": "Tunggu Balasan", "description": "d"},
            {
                "step_order": 2,
                "title": "Finalisasi",
                "description": "d",
                "depends_on_steps": [1],
            },
        ],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")

    # Siklus 1: langkah 1 masuk suspended, goal ikut suspended
    c1 = await svc.run_dispatch_cycle()
    assert c1["goal_states"][g.id] == GoalStatus.SUSPENDED.value

    # Webhook whatsapp_reply datang -> langkah 1 dibangunkan ke READY (clear suspend)
    dispatcher.suspend_titles.clear()
    resumed = svc.resume_event("whatsapp_reply", goal_id=g.id, event_payload={"msg": "ok"})
    assert len(resumed) == 1
    assert resumed[0]["status"] == TaskStatus.READY.value

    # Siklus 2 & 3: langkah 1 selesai -> buka langkah 2 -> selesai -> goal completed
    await svc.run_dispatch_cycle()
    c3 = await svc.run_dispatch_cycle()
    assert c3["goal_states"][g.id] == GoalStatus.COMPLETED.value

    # Uji timer resume secara langsung
    g2 = svc.capture_idea("Timer Test", "Tunda sampai tenggat", "asep", "shared_tech")
    t2 = store.replace_goal_tasks(
        g2.id, [{"step_order": 1, "title": "Tunggu Timer", "description": "d"}]
    )
    svc.decide_goal(g2.id, ApprovalDecision.APPROVE, "asep")
    past_due = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    svc.controller.suspend_task(
        t2[0].id,
        reason="Menunggu jam kerja",
        resume_trigger={"type": "timer", "resume_at": past_due},
    )
    assert store.get_goal(g2.id).status == GoalStatus.SUSPENDED  # type: ignore[union-attr]
    resumed_timers = svc.controller.resume_due_timers()
    assert len(resumed_timers) == 1
    assert resumed_timers[0].id == t2[0].id
    assert resumed_timers[0].status == TaskStatus.READY
    assert tasks[0].id != t2[0].id


@pytest.mark.asyncio
async def test_hitl_gate_and_crash_recovery() -> None:
    store = SQLiteTaskStore(":memory:")
    dispatcher = _StubDispatcher()
    svc = TaskManagerService(store=store, dispatcher=dispatcher)

    g = svc.capture_idea("Naskah Dinas", "Susun draf dengan approval", "asep", "shared_tech")
    tasks = store.replace_goal_tasks(
        g.id,
        [
            {"step_order": 1, "title": "Riset", "description": "d", "category": "io"},
            {
                "step_order": 2,
                "title": "Gate Pimpinan",
                "description": "d",
                "category": "hitl",
                "requires_human_review": True,
                "depends_on_steps": [1],
            },
            {
                "step_order": 3,
                "title": "Cetak Final",
                "description": "d",
                "category": "general",
                "depends_on_steps": [2],
            },
        ],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")

    # Simulasikan crash saat step-1 masih RUNNING
    store.update_task_state(tasks[0].id, status=TaskStatus.RUNNING)
    recovered = svc.recover_interrupted()
    assert len(recovered) == 1
    assert recovered[0]["status"] == TaskStatus.READY.value

    # Siklus 1: step-1 selesai, step-2 terbuka ke READY
    await svc.run_dispatch_cycle()
    # Siklus 2: step-2 hitl masuk WAITING_HUMAN
    c2 = await svc.run_dispatch_cycle()
    assert c2["goal_states"][g.id] == GoalStatus.WAITING_HUMAN.value

    # Manusia approve -> step-2 DONE -> siklus 3 jalankan step-3 -> COMPLETED
    svc.resume_event("human_approval", goal_id=g.id, actor="asep")
    c3 = await svc.run_dispatch_cycle()
    assert c3["goal_states"][g.id] == GoalStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_orchestrator_dispatch_and_resume_mcp_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = SQLiteTaskStore(":memory:")
    svc = TaskManagerService(store=store, dispatcher=_StubDispatcher(suspend_titles={"Langkah 1"}))
    monkeypatch.setattr(task_manager_tools, "_service", svc)

    g = svc.capture_idea("MCP Dispatch", "Uji tool Fase 2", "asep", "shared_tech")
    store.replace_goal_tasks(
        g.id, [{"step_order": 1, "title": "Langkah 1", "description": "d"}]
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")

    d_res = await task_manager_tools.GoalDispatchTool().execute({})
    assert d_res.success
    assert d_res.data["goal_states"][g.id] == GoalStatus.SUSPENDED.value

    svc.controller.dispatcher.suspend_titles.clear()  # type: ignore[attr-defined]
    r_res = await task_manager_tools.TaskResumeTool().execute(
        {"event_type": "whatsapp_reply", "goal_id": g.id}
    )
    assert r_res.success
    assert r_res.data["count"] == 1

    d_res2 = await task_manager_tools.GoalDispatchTool().execute({})
    assert d_res2.success
    assert d_res2.data["goal_states"][g.id] == GoalStatus.COMPLETED.value
