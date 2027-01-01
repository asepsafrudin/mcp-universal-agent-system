"""Layanan inti Agentic Task Manager (Proposal #29 — Fase 1)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from apps.task_manager.config import settings
from apps.task_manager.controller import (
    ClosedLoopController,
    ConcurrencyLimits,
    TaskDispatcher,
)
from apps.task_manager.grounding import (
    decompose_goal,
    find_related_active_goals,
    gather_grounding_context,
)
from apps.task_manager.models import (
    ApprovalDecision,
    GoalRecord,
    GoalStatus,
    TaskStatus,
)
from apps.task_manager.notifier import AntiBloatNotifier
from apps.task_manager.store import TaskStore, get_store

_VALID_PRIORITIES = {"critical", "high", "medium", "low"}


class TaskManagerService:
    """Mengelola siklus hidup Goal dari gagasan hingga approval gate."""

    def __init__(
        self,
        store: Optional[TaskStore] = None,
        dispatcher: Optional[TaskDispatcher] = None,
        limits: Optional[ConcurrencyLimits] = None,
        notifier: Optional[AntiBloatNotifier] = None,
    ) -> None:
        self.store = store or get_store()
        self.controller = ClosedLoopController(
            self.store, dispatcher=dispatcher, limits=limits
        )
        self.notifier = notifier or AntiBloatNotifier()

    def capture_idea(
        self,
        title: str,
        raw_idea: str,
        owner_id: str,
        namespace: Optional[str] = None,
        source_channel: str = "ide",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> GoalRecord:
        """Tangkap gagasan mentah (Stage 0) tanpa langsung mengeksekusi."""
        if not title or not title.strip():
            raise ValueError("title tidak boleh kosong")
        if not raw_idea or not raw_idea.strip():
            raise ValueError("raw_idea tidak boleh kosong")

        resolved_ns = namespace or settings.default_namespace
        goal = self.store.create_goal(
            title=title,
            raw_idea=raw_idea,
            owner_id=owner_id,
            namespace=resolved_ns,
            source_channel=source_channel,
            metadata=metadata,
        )
        self.store.record_event(
            goal_id=goal.id,
            event_type="idea_captured",
            actor=owner_id,
            detail={"source_channel": source_channel, "namespace": resolved_ns},
        )
        return goal

    async def ground_and_plan(
        self,
        goal_id: str,
        actor: str = "task-manager",
        *,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> Dict[str, Any]:
        """Lakukan grounding konteks, dekomposisi sub-tugas, dan buat HITL approval request."""
        goal = self.store.get_goal(goal_id)
        if goal is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")

        self.store.update_goal(goal_id, status=GoalStatus.GROUNDING)
        existing_goals = self.store.list_goals(limit=50)
        related = find_related_active_goals(
            goal.raw_idea,
            goal.title,
            existing_goals,
            exclude_goal_id=goal_id,
        )
        grounding = await gather_grounding_context(
            goal.raw_idea,
            goal.namespace,
            http_client=http_client,
            related_active_goals=related,
        )
        plan = decompose_goal(goal.title, goal.raw_idea, grounding)

        tasks = self.store.replace_goal_tasks(goal_id, plan["steps"])
        approval = self.store.create_approval_request(
            goal_id=goal_id,
            reason=(
                f"Persetujuan rencana kerja ({len(tasks)} langkah, "
                f"risk={plan['risk_level']}, priority={plan['priority_band']})"
            ),
            requested_by=actor,
        )
        updated_goal = self.store.update_goal(
            goal_id,
            status=GoalStatus.AWAITING_APPROVAL,
            priority_band=plan["priority_band"],
            risk_level=plan["risk_level"],
            grounding_summary=grounding,
        )
        self.store.record_event(
            goal_id=goal_id,
            event_type="goal_planned_awaiting_approval",
            actor=actor,
            detail={
                "task_count": len(tasks),
                "approval_id": approval.id,
                "fully_grounded": grounding.get("fully_grounded"),
                "degraded_sources": grounding.get("degraded_sources"),
            },
        )
        await self.notifier.notify(
            "approval_needed",
            goal_id,
            updated_goal.title,
            approval.reason,
        )
        return {
            "goal": updated_goal.model_dump(mode="json"),
            "tasks": [t.model_dump(mode="json") for t in tasks],
            "approval": approval.model_dump(mode="json"),
        }

    def decide_goal(
        self,
        goal_id: str,
        decision: ApprovalDecision,
        decided_by: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Proses keputusan HITL Go/No-Go Gate terhadap sebuah Goal."""
        goal = self.store.get_goal(goal_id)
        if goal is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")

        approval = self.store.decide_latest_approval(
            goal_id=goal_id,
            decision=decision,
            decided_by=decided_by,
            notes=notes,
        )
        tasks = self.store.list_tasks(goal_id=goal_id)

        if decision == ApprovalDecision.APPROVE:
            next_goal_status = GoalStatus.RUNNING
            for task in tasks:
                next_task_status = (
                    TaskStatus.READY if not task.depends_on else TaskStatus.BLOCKED
                )
                self.store.update_task_status(task.id, next_task_status)
        elif decision == ApprovalDecision.REVISE:
            next_goal_status = GoalStatus.PLANNED
        elif decision == ApprovalDecision.PARK:
            next_goal_status = GoalStatus.PARKED
        else:
            next_goal_status = GoalStatus.CANCELLED
            for task in tasks:
                self.store.update_task_status(task.id, TaskStatus.CANCELLED)

        updated_goal = self.store.update_goal(goal_id, status=next_goal_status)
        updated_tasks = self.store.list_tasks(goal_id=goal_id)
        self.store.record_event(
            goal_id=goal_id,
            event_type=f"approval_{decision.value}",
            actor=decided_by,
            detail={"notes": notes or ""},
        )
        return {
            "goal": updated_goal.model_dump(mode="json"),
            "tasks": [t.model_dump(mode="json") for t in updated_tasks],
            "approval": approval.model_dump(mode="json") if approval else None,
        }

    def list_goals(
        self,
        status: Optional[GoalStatus] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        return [
            g.model_dump(mode="json")
            for g in self.store.list_goals(status=status, owner_id=owner_id, limit=limit)
        ]

    def list_tasks(
        self,
        goal_id: Optional[str] = None,
        status: Optional[TaskStatus] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        return [
            t.model_dump(mode="json")
            for t in self.store.list_tasks(goal_id=goal_id, status=status, limit=limit)
        ]

    def get_goal_detail(self, goal_id: str) -> Optional[Dict[str, Any]]:
        goal = self.store.get_goal(goal_id)
        if goal is None:
            return None
        tasks = self.store.list_tasks(goal_id=goal_id)
        events = self.store.list_events(goal_id=goal_id)
        return {
            "goal": goal.model_dump(mode="json"),
            "tasks": [t.model_dump(mode="json") for t in tasks],
            "events": [e.model_dump(mode="json") for e in events],
        }

    async def run_dispatch_cycle(
        self, max_dispatches: Optional[int] = None
    ) -> Dict[str, Any]:
        """Jalankan satu putaran ClosedLoopController lintas-goal."""
        cycle = await self.controller.run_cycle(max_dispatches=max_dispatches)
        for gid, state in (cycle.get("goal_states") or {}).items():
            if state in {GoalStatus.COMPLETED.value, GoalStatus.WAITING_HUMAN.value}:
                goal = self.store.get_goal(gid)
                if goal is not None:
                    kind = (
                        "goal_completed"
                        if state == GoalStatus.COMPLETED.value
                        else "approval_needed"
                    )
                    await self.notifier.notify(kind, gid, goal.title)
        return cycle

    def set_priority(
        self, goal_id: str, priority_band: str, actor: str = "user"
    ) -> Dict[str, Any]:
        """Ubah prioritas sebuah Goal secara dinamis."""
        band = priority_band.strip().lower()
        if band not in _VALID_PRIORITIES:
            raise ValueError(
                f"Prioritas tidak valid: {priority_band}. Pilih: critical/high/medium/low"
            )
        updated = self.store.update_goal(goal_id, priority_band=band)
        self.store.record_event(
            goal_id=goal_id,
            event_type="priority_updated",
            actor=actor,
            detail={"priority_band": band},
        )
        return updated.model_dump(mode="json")

    def pause_goal(
        self, goal_id: str, actor: str = "user", reason: str = "Dijeda oleh pengguna"
    ) -> Dict[str, Any]:
        """Jeda Goal beserta task READY-nya ke status suspended."""
        goal = self.store.get_goal(goal_id)
        if goal is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")
        for task in self.store.list_tasks(goal_id=goal_id, limit=200):
            if task.status in {TaskStatus.READY, TaskStatus.RUNNING}:
                self.store.update_task_state(
                    task.id,
                    status=TaskStatus.SUSPENDED,
                    resume_trigger={"type": "manual_resume"},
                    result={"paused_reason": reason},
                )
        updated = self.store.update_goal(goal_id, status=GoalStatus.SUSPENDED)
        self.store.record_event(
            goal_id=goal_id,
            event_type="goal_paused",
            actor=actor,
            detail={"reason": reason},
        )
        return updated.model_dump(mode="json")

    def cancel_goal(
        self, goal_id: str, actor: str = "user", reason: str = "Dibatalkan oleh pengguna"
    ) -> Dict[str, Any]:
        """Batalkan Goal beserta seluruh task yang belum selesai."""
        goal = self.store.get_goal(goal_id)
        if goal is None:
            raise KeyError(f"Goal tidak ditemukan: {goal_id}")
        for task in self.store.list_tasks(goal_id=goal_id, limit=200):
            if task.status not in {TaskStatus.DONE, TaskStatus.CANCELLED}:
                self.store.update_task_state(task.id, status=TaskStatus.CANCELLED)
        updated = self.store.update_goal(goal_id, status=GoalStatus.CANCELLED)
        self.store.record_event(
            goal_id=goal_id,
            event_type="goal_cancelled",
            actor=actor,
            detail={"reason": reason},
        )
        return updated.model_dump(mode="json")

    def get_board_snapshot(self, limit: int = 100) -> Dict[str, Any]:
        """Susun snapshot Task Board untuk Dashboard Visibilitas & HITL."""
        all_goals = self.store.list_goals(limit=limit)
        enriched: List[Dict[str, Any]] = []
        buckets: Dict[str, List[Dict[str, Any]]] = {
            "idea_inbox": [],
            "approval_queue": [],
            "active_goals": [],
            "suspended_goals": [],
            "completed_goals": [],
        }

        for goal in all_goals:
            tasks = [
                t.model_dump(mode="json")
                for t in self.store.list_tasks(goal_id=goal.id, limit=100)
            ]
            item = {**goal.model_dump(mode="json"), "tasks": tasks}
            enriched.append(item)

            if goal.status in {GoalStatus.IDEA, GoalStatus.GROUNDING, GoalStatus.PLANNED}:
                buckets["idea_inbox"].append(item)
            elif goal.status in {GoalStatus.AWAITING_APPROVAL, GoalStatus.WAITING_HUMAN}:
                buckets["approval_queue"].append(item)
            elif goal.status == GoalStatus.RUNNING:
                buckets["active_goals"].append(item)
            elif goal.status in {GoalStatus.SUSPENDED, GoalStatus.PARKED}:
                buckets["suspended_goals"].append(item)
            else:
                buckets["completed_goals"].append(item)

        return {
            **buckets,
            "summary": {
                "total_goals": len(enriched),
                "idea_inbox": len(buckets["idea_inbox"]),
                "approval_queue": len(buckets["approval_queue"]),
                "active_goals": len(buckets["active_goals"]),
                "suspended_goals": len(buckets["suspended_goals"]),
                "completed_goals": len(buckets["completed_goals"]),
            },
        }

    def resume_event(
        self,
        event_type: str,
        *,
        goal_id: Optional[str] = None,
        task_id: Optional[str] = None,
        event_payload: Optional[Dict[str, Any]] = None,
        actor: str = "webhook",
    ) -> List[Dict[str, Any]]:
        """Bangunkan task suspended / waiting_human dari event eksternal."""
        resumed = self.controller.resume_by_event(
            event_type,
            goal_id=goal_id,
            task_id=task_id,
            event_payload=event_payload,
            actor=actor,
        )
        return [t.model_dump(mode="json") for t in resumed]

    def recover_interrupted(self, actor: str = "controller") -> List[Dict[str, Any]]:
        """Pulihkan task 'running' yang terhenti akibat crash/restart."""
        recovered = self.controller.recover_interrupted(actor=actor)
        return [t.model_dump(mode="json") for t in recovered]

    def retry_task(self, task_id: str, actor: str = "user") -> Dict[str, Any]:
        """Reset task FAILED kembali ke READY agar dapat dieksekusi ulang."""
        tasks = self.store.list_tasks(limit=500)
        target = next((t for t in tasks if t.id == task_id), None)
        if target is None:
            raise KeyError(f"Task tidak ditemukan: {task_id}")
        updated = self.store.update_task_state(
            task_id,
            status=TaskStatus.READY,
            clear_resume_trigger=True,
        )
        self.store.record_event(
            goal_id=updated.goal_id,
            task_id=updated.id,
            event_type="task_manual_retry",
            actor=actor,
        )
        goal = self.controller._sync_goal_status(updated.goal_id)
        return {
            "task": updated.model_dump(mode="json"),
            "goal": goal.model_dump(mode="json"),
        }
