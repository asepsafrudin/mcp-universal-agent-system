"""Closed-Loop Controller, Concurrency Pool, dan Dispatcher (Proposal #29 Fase 2)."""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from apps.task_manager.config import settings
from apps.task_manager.models import GoalRecord, GoalStatus, TaskRecord, TaskStatus
from apps.task_manager.store import TaskStore

_PRIORITY_RANK = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
}


@dataclass(frozen=True)
class ConcurrencyLimits:
    """Batas konkurensi terkontrol per putaran eksekusi."""

    max_total: int = settings.max_concurrent_total
    per_category: Dict[str, int] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.per_category is None:
            object.__setattr__(
                self,
                "per_category",
                {
                    "io": settings.max_concurrent_io,
                    "llm": settings.max_concurrent_llm,
                    "general": settings.max_concurrent_general,
                    "hitl": 1,
                },
            )


class TaskDispatcher(ABC):
    """Abstraksi pengirim eksekusi task ke lapisan Orchestrator / Worker."""

    @abstractmethod
    async def dispatch(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        """Eksekusi satu task dan kembalikan hasil terstruktur.

        Format return:
        {
            "outcome": "done" | "suspended" | "waiting_human" | "failed",
            "data": {...},
            "resume_trigger": {...} | None,
            "error": str | None,
        }
        """
        ...


class OrchestratorHTTPDispatcher(TaskDispatcher):
    """Dispatcher produksi ke mcp-orchestrator-server (:8010)."""

    def __init__(
        self,
        orchestrator_url: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.orchestrator_url = (orchestrator_url or settings.orchestrator_url).rstrip("/")
        self._http_client = http_client

    async def dispatch(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        if task.category == "hitl" or (
            task.requires_human_review
            and (task.resume_trigger or {}).get("approved") is not True
        ):
            return {
                "outcome": "waiting_human",
                "data": {"reason": "Membutuhkan persetujuan/tinjauan manusia sebelum lanjut"},
                "resume_trigger": {"type": "human_approval", "task_id": task.id},
            }

        payload = {
            "tool": "orchestrator_execute",
            "payload": {
                "task": f"{task.title}: {task.description}",
                "tool": task.suggested_tool,
                "payload": task.payload,
                "goal_id": goal.id,
                "task_id": task.id,
                "namespace": goal.namespace,
            },
        }
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=settings.http_timeout_seconds)
        try:
            resp = await client.post(f"{self.orchestrator_url}/tools/call", json=payload)
            if resp.status_code >= 400:
                return {
                    "outcome": "failed",
                    "error": f"Orchestrator HTTP {resp.status_code}",
                }
            body = resp.json()
            if not body.get("success"):
                return {
                    "outcome": "failed",
                    "error": body.get("error") or "orchestrator_execute gagal",
                }
            return {
                "outcome": "done",
                "data": body.get("data") or {},
            }
        except Exception as exc:  # noqa: BLE001
            return {"outcome": "failed", "error": str(exc)}
        finally:
            if owns_client:
                await client.aclose()


class ClosedLoopController:
    """Pengendali siklus hidup otonom & multi-tasking terkontrol."""

    def __init__(
        self,
        store: TaskStore,
        dispatcher: Optional[TaskDispatcher] = None,
        limits: Optional[ConcurrencyLimits] = None,
    ) -> None:
        self.store = store
        self.dispatcher = dispatcher or OrchestratorHTTPDispatcher()
        self.limits = limits or ConcurrencyLimits()

    def recover_interrupted(self, actor: str = "controller") -> List[TaskRecord]:
        """Pulihkan task yang tertinggal di status 'running' akibat crash/restart."""
        recovered = self.store.recover_interrupted_tasks()
        for task in recovered:
            self.store.record_event(
                goal_id=task.goal_id,
                task_id=task.id,
                event_type="task_recovered_from_running",
                actor=actor,
            )
        return recovered

    def suspend_task(
        self,
        task_id: str,
        reason: str,
        resume_trigger: Dict[str, Any],
        actor: str = "controller",
    ) -> TaskRecord:
        """Tangguhkan task dengan pemicu resume (timer atau event eksternal)."""
        updated = self.store.update_task_state(
            task_id,
            status=TaskStatus.SUSPENDED,
            resume_trigger=resume_trigger,
            result={"suspended_reason": reason},
        )
        self.store.record_event(
            goal_id=updated.goal_id,
            task_id=updated.id,
            event_type="task_suspended",
            actor=actor,
            detail={"reason": reason, "resume_trigger": resume_trigger},
        )
        self._sync_goal_status(updated.goal_id)
        return updated

    def resume_due_timers(
        self, now: Optional[datetime] = None, actor: str = "controller"
    ) -> List[TaskRecord]:
        """Bangunkan task suspended yang tenggat waktunya sudah lewat."""
        current = now or datetime.now(timezone.utc)
        resumed: List[TaskRecord] = []
        for task in self.store.list_tasks(status=TaskStatus.SUSPENDED, limit=200):
            trigger = task.resume_trigger or {}
            if trigger.get("type") != "timer" or not trigger.get("resume_at"):
                continue
            due = datetime.fromisoformat(str(trigger["resume_at"]))
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
            if due <= current:
                updated = self.store.update_task_state(
                    task.id,
                    status=TaskStatus.READY,
                    clear_resume_trigger=True,
                )
                self.store.record_event(
                    goal_id=updated.goal_id,
                    task_id=updated.id,
                    event_type="task_resumed_by_timer",
                    actor=actor,
                    detail={"due": due.isoformat()},
                )
                self._sync_goal_status(updated.goal_id)
                resumed.append(updated)
        return resumed

    def resume_by_event(
        self,
        event_type: str,
        *,
        goal_id: Optional[str] = None,
        task_id: Optional[str] = None,
        event_payload: Optional[Dict[str, Any]] = None,
        actor: str = "webhook",
    ) -> List[TaskRecord]:
        """Bangunkan task suspended / waiting_human ketika pemicu eksternal tiba."""
        candidates = (
            self.store.list_tasks(goal_id=goal_id, status=TaskStatus.SUSPENDED, limit=200)
            + self.store.list_tasks(goal_id=goal_id, status=TaskStatus.WAITING_HUMAN, limit=200)
        )
        resumed: List[TaskRecord] = []
        for task in candidates:
            if task_id and task.id != task_id:
                continue
            trigger = task.resume_trigger or {}
            if trigger.get("type") != event_type:
                continue

            if event_type == "human_approval" and task.category == "hitl":
                updated = self.store.update_task_state(
                    task.id,
                    status=TaskStatus.DONE,
                    result={"approved_by": actor, "payload": event_payload or {}},
                    clear_resume_trigger=True,
                )
            else:
                merged_trigger = (
                    {"type": event_type, "approved": True}
                    if event_type == "human_approval"
                    else None
                )
                updated = self.store.update_task_state(
                    task.id,
                    status=TaskStatus.READY,
                    result={"resumed_event": event_type, "payload": event_payload or {}},
                    resume_trigger=merged_trigger,
                    clear_resume_trigger=(merged_trigger is None),
                )
            self.store.record_event(
                goal_id=updated.goal_id,
                task_id=updated.id,
                event_type="task_resumed_by_event",
                actor=actor,
                detail={"trigger_type": event_type},
            )
            self._sync_goal_status(updated.goal_id)
            resumed.append(updated)
        return resumed

    def resolve_dependencies(self, goal_id: Optional[str] = None) -> List[TaskRecord]:
        """Buka task 'blocked' menjadi 'ready' jika seluruh dependensinya 'done'."""
        unlocked: List[TaskRecord] = []
        active_goals = (
            [self.store.get_goal(goal_id)]
            if goal_id
            else self.store.list_goals(status=GoalStatus.RUNNING, limit=100)
        )
        for goal in active_goals:
            if goal is None or goal.status != GoalStatus.RUNNING:
                continue
            all_tasks = self.store.list_tasks(goal_id=goal.id, limit=200)
            status_by_id = {t.id: t.status for t in all_tasks}
            for task in all_tasks:
                if task.status != TaskStatus.BLOCKED:
                    continue
                if all(status_by_id.get(dep) == TaskStatus.DONE for dep in task.depends_on):
                    updated = self.store.update_task_state(task.id, status=TaskStatus.READY)
                    unlocked.append(updated)
        return unlocked

    def select_next_tasks(self, max_dispatches: Optional[int] = None) -> List[TaskRecord]:
        """Pilih task READY lintas-goal berdasarkan prioritas & batas konkurensi."""
        running_goals = {
            g.id: g for g in self.store.list_goals(status=GoalStatus.RUNNING, limit=100)
        }
        if not running_goals:
            return []

        already_running = self.store.list_tasks(status=TaskStatus.RUNNING, limit=200)
        total_slots_left = max(0, self.limits.max_total - len(already_running))
        if max_dispatches is not None:
            total_slots_left = min(total_slots_left, max_dispatches)
        if total_slots_left <= 0:
            return []

        cat_counts: Dict[str, int] = {}
        for t in already_running:
            cat_counts[t.category] = cat_counts.get(t.category, 0) + 1

        ready_tasks = [
            t
            for t in self.store.list_tasks(status=TaskStatus.READY, limit=200)
            if t.goal_id in running_goals
        ]
        ready_tasks.sort(
            key=lambda t: (
                _PRIORITY_RANK.get(running_goals[t.goal_id].priority_band, 99),
                t.step_order,
                t.created_at,
            )
        )

        selected: List[TaskRecord] = []
        for task in ready_tasks:
            if len(selected) >= total_slots_left:
                break
            cat_limit = self.limits.per_category.get(task.category, self.limits.max_total)
            if cat_counts.get(task.category, 0) >= cat_limit:
                continue
            cat_counts[task.category] = cat_counts.get(task.category, 0) + 1
            selected.append(task)
        return selected

    def _sync_goal_status(self, goal_id: str) -> GoalRecord:
        goal = self.store.get_goal(goal_id)
        if goal is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")
        if goal.status in {GoalStatus.IDEA, GoalStatus.PARKED, GoalStatus.CANCELLED}:
            return goal

        tasks = self.store.list_tasks(goal_id=goal_id, limit=200)
        if not tasks:
            return goal

        statuses = {t.status for t in tasks}
        if statuses == {TaskStatus.DONE}:
            next_status = GoalStatus.COMPLETED
        elif TaskStatus.RUNNING in statuses or TaskStatus.READY in statuses:
            next_status = GoalStatus.RUNNING
        elif TaskStatus.WAITING_HUMAN in statuses:
            next_status = GoalStatus.WAITING_HUMAN
        elif TaskStatus.SUSPENDED in statuses:
            next_status = GoalStatus.SUSPENDED
        elif TaskStatus.BLOCKED in statuses or TaskStatus.PENDING in statuses:
            next_status = GoalStatus.RUNNING
        else:
            next_status = goal.status

        if next_status != goal.status:
            return self.store.update_goal(goal_id, status=next_status)
        return goal

    async def _execute_one(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        self.store.update_task_state(task.id, status=TaskStatus.RUNNING)
        self.store.record_event(
            goal_id=goal.id,
            task_id=task.id,
            event_type="task_dispatched",
            actor="controller",
        )
        outcome_payload = await self.dispatcher.dispatch(goal, task)
        outcome = outcome_payload.get("outcome", "failed")

        if outcome == "done":
            updated = self.store.update_task_state(
                task.id,
                status=TaskStatus.DONE,
                result=outcome_payload.get("data") or {},
                clear_resume_trigger=True,
            )
            self.store.record_event(
                goal_id=goal.id,
                task_id=task.id,
                event_type="task_completed",
                actor="controller",
            )
        elif outcome == "suspended":
            updated = self.store.update_task_state(
                task.id,
                status=TaskStatus.SUSPENDED,
                result=outcome_payload.get("data"),
                resume_trigger=outcome_payload.get("resume_trigger"),
            )
            self.store.record_event(
                goal_id=goal.id,
                task_id=task.id,
                event_type="task_suspended",
                actor="controller",
                detail={"trigger": outcome_payload.get("resume_trigger")},
            )
        elif outcome == "waiting_human":
            updated = self.store.update_task_state(
                task.id,
                status=TaskStatus.WAITING_HUMAN,
                result=outcome_payload.get("data"),
                resume_trigger=outcome_payload.get("resume_trigger")
                or {"type": "human_approval", "task_id": task.id},
            )
            self.store.record_event(
                goal_id=goal.id,
                task_id=task.id,
                event_type="task_waiting_human",
                actor="controller",
            )
        else:
            updated = self.store.update_task_state(
                task.id,
                status=TaskStatus.FAILED,
                result={"error": outcome_payload.get("error") or "unknown error"},
            )
            self.store.record_event(
                goal_id=goal.id,
                task_id=task.id,
                event_type="task_failed",
                actor="controller",
                detail={"error": outcome_payload.get("error")},
            )

        return {"task_id": updated.id, "goal_id": goal.id, "status": updated.status.value}

    async def run_cycle(
        self,
        *,
        max_dispatches: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Jalankan satu putaran kontrol tertutup lintas-goal."""
        resumed_timers = self.resume_due_timers(now=now)
        self.resolve_dependencies()

        selected = self.select_next_tasks(max_dispatches=max_dispatches)
        goals_by_id = {
            g.id: g for g in self.store.list_goals(status=GoalStatus.RUNNING, limit=100)
        }
        dispatched_results = await asyncio.gather(
            *(self._execute_one(goals_by_id[t.goal_id], t) for t in selected)
        )

        unlocked_after = self.resolve_dependencies()
        affected_goals = {r["goal_id"] for r in dispatched_results} | {
            t.goal_id for t in resumed_timers
        }
        goal_states = {
            gid: self._sync_goal_status(gid).status.value for gid in affected_goals
        }
        return {
            "resumed_by_timer": [t.id for t in resumed_timers],
            "dispatched": dispatched_results,
            "unlocked_after": [t.id for t in unlocked_after],
            "goal_states": goal_states,
        }
