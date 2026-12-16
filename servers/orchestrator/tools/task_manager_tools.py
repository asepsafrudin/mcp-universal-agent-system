"""Kontrak tool MCP tipis untuk Agentic Task Manager (Proposal #29 Fase 1)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from apps.task_manager.models import ApprovalDecision, GoalStatus, TaskStatus
from apps.task_manager.service import TaskManagerService
from servers.base import (
    BaseTool,
    ToolDefinition,
    ToolParameter,
    ToolResult,
    register_tool,
)

_service: Optional[TaskManagerService] = None


def _get_service() -> TaskManagerService:
    global _service
    if _service is None:
        _service = TaskManagerService()
    return _service


@register_tool
class GoalCaptureTool(BaseTool):
    """Tangkap gagasan mentah (Stage 0) ke Unified Goal Store tanpa eksekusi langsung."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="goal_capture",
            description=(
                "Tangkap gagasan atau tujuan baru ke backlog Agentic Task Manager "
                "(status awal 'idea', belum mengeksekusi tool berefek samping)."
            ),
            parameters=[
                ToolParameter(name="title", type="string", description="Judul singkat gagasan/goal", required=True),
                ToolParameter(name="raw_idea", type="string", description="Deskripsi lengkap gagasan mentah", required=True),
                ToolParameter(name="owner_id", type="string", description="Identitas pemilik gagasan", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace LTM terisolasi (bukan 'default')", required=False),
                ToolParameter(name="source_channel", type="string", description="Kanal asal (ide, whatsapp, telegram, librechat)", required=False),
            ],
            returns="Dict berisi record Goal yang tersimpan",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        title = (payload.get("title") or "").strip()
        raw_idea = (payload.get("raw_idea") or "").strip()
        owner_id = (payload.get("owner_id") or "").strip()
        if not title or not raw_idea or not owner_id:
            return ToolResult.failure(
                "Parameter wajib tidak lengkap: title, raw_idea, owner_id",
                "MISSING_PARAMETERS",
            )
        try:
            goal = _get_service().capture_idea(
                title=title,
                raw_idea=raw_idea,
                owner_id=owner_id,
                namespace=payload.get("namespace"),
                source_channel=payload.get("source_channel") or "ide",
                metadata=payload.get("metadata"),
            )
            return ToolResult.success(goal.model_dump(mode="json"))
        except ValueError as exc:
            return ToolResult.failure(str(exc), "INVALID_PARAMETERS")


@register_tool
class GoalPlanTool(BaseTool):
    """Lakukan grounding konteks, dekomposisi sub-tugas, dan buat permintaan approval HITL."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="goal_plan",
            description=(
                "Perkaya konteks gagasan dari knowledge/memory/skills/decision, "
                "pecah menjadi sub-tugas berdependensi, dan ajukan ke gerbang persetujuan HITL."
            ),
            parameters=[
                ToolParameter(name="goal_id", type="string", description="ID Goal yang akan direncanakan", required=True),
                ToolParameter(name="actor", type="string", description="Identitas pemicu perencanaan", required=False),
            ],
            returns="Dict berisi goal, daftar tasks, dan approval request",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        goal_id = (payload.get("goal_id") or "").strip()
        if not goal_id:
            return ToolResult.failure("Missing required parameter: goal_id", "MISSING_PARAMETERS")
        try:
            planned = await _get_service().ground_and_plan(
                goal_id=goal_id,
                actor=payload.get("actor") or "task-manager",
            )
            return ToolResult.success(planned)
        except KeyError as exc:
            return ToolResult.failure(str(exc), "GOAL_NOT_FOUND")


@register_tool
class TaskListTool(BaseTool):
    """Daftar Goal atau Sub-tugas di Agentic Task Manager."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="task_list",
            description="Lihat daftar goals atau sub-tugas beserta statusnya di Agentic Task Manager.",
            parameters=[
                ToolParameter(name="goal_id", type="string", description="Filter berdasarkan goal_id", required=False),
                ToolParameter(name="status", type="string", description="Filter berdasarkan status", required=False),
                ToolParameter(name="owner_id", type="string", description="Filter berdasarkan owner_id (untuk goals)", required=False),
                ToolParameter(name="kind", type="string", description="'tasks' (default jika goal_id diisi) atau 'goals'", required=False),
                ToolParameter(name="limit", type="integer", description="Batas jumlah hasil", required=False),
            ],
            returns="Dict berisi daftar goals atau tasks",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        svc = _get_service()
        goal_id = payload.get("goal_id")
        kind = payload.get("kind") or ("tasks" if goal_id else "goals")
        limit = int(payload.get("limit") or 50)
        status_raw = payload.get("status")
        try:
            if kind == "tasks":
                t_status = TaskStatus(status_raw) if status_raw else None
                items = svc.list_tasks(goal_id=goal_id, status=t_status, limit=limit)
            else:
                g_status = GoalStatus(status_raw) if status_raw else None
                items = svc.list_goals(
                    status=g_status, owner_id=payload.get("owner_id"), limit=limit
                )
            return ToolResult.success({"kind": kind, "count": len(items), "items": items})
        except ValueError as exc:
            return ToolResult.failure(str(exc), "INVALID_PARAMETERS")


@register_tool
class TaskApproveTool(BaseTool):
    """Proses keputusan HITL (approve, revise, park, reject) terhadap rencana Goal."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="task_approve",
            description=(
                "Berikan keputusan HITL (approve, revise, park, reject) untuk sebuah Goal "
                "yang menunggu persetujuan."
            ),
            parameters=[
                ToolParameter(name="goal_id", type="string", description="ID Goal yang diputuskan", required=True),
                ToolParameter(name="decision", type="string", description="approve | revise | park | reject", required=True),
                ToolParameter(name="decided_by", type="string", description="Identitas pemberi keputusan", required=True),
                ToolParameter(name="notes", type="string", description="Catatan opsional keputusan", required=False),
            ],
            returns="Dict berisi goal, tasks yang diperbarui, dan record approval",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        goal_id = (payload.get("goal_id") or "").strip()
        decision_raw = (payload.get("decision") or "").strip().lower()
        decided_by = (payload.get("decided_by") or "").strip()
        if not goal_id or not decision_raw or not decided_by:
            return ToolResult.failure(
                "Parameter wajib tidak lengkap: goal_id, decision, decided_by",
                "MISSING_PARAMETERS",
            )
        try:
            decision = ApprovalDecision(decision_raw)
        except ValueError:
            return ToolResult.failure(
                f"Keputusan tidak valid: {decision_raw}. Gunakan approve/revise/park/reject",
                "INVALID_PARAMETERS",
            )
        try:
            result = _get_service().decide_goal(
                goal_id=goal_id,
                decision=decision,
                decided_by=decided_by,
                notes=payload.get("notes"),
            )
            return ToolResult.success(result)
        except KeyError as exc:
            return ToolResult.failure(str(exc), "GOAL_NOT_FOUND")


@register_tool
class GoalDispatchTool(BaseTool):
    """Jalankan satu putaran Closed-Loop Controller lintas-goal."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="goal_dispatch",
            description=(
                "Jalankan satu siklus Closed-Loop Controller: bangunkan timer jatuh tempo, "
                "buka dependensi, dan eksekusi task READY sesuai prioritas & batas konkurensi."
            ),
            parameters=[
                ToolParameter(name="max_dispatches", type="integer", description="Batas maksimum task yang dikirim pada siklus ini", required=False),
            ],
            returns="Dict berisi ringkasan task yang di-resume, di-dispatch, dibuka, dan status goal",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        max_dispatches = payload.get("max_dispatches")
        result = await _get_service().run_dispatch_cycle(
            max_dispatches=int(max_dispatches) if max_dispatches is not None else None
        )
        return ToolResult.success(result)


@register_tool
class TaskResumeTool(BaseTool):
    """Bangunkan task yang sedang suspended atau waiting_human dari event eksternal."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="task_resume",
            description=(
                "Bangunkan task berstatus suspended/waiting_human ketika event eksternal "
                "(mis. human_approval, whatsapp_reply, webhook) diterima."
            ),
            parameters=[
                ToolParameter(name="event_type", type="string", description="Jenis pemicu event (human_approval, whatsapp_reply, webhook)", required=True),
                ToolParameter(name="goal_id", type="string", description="Filter opsional goal_id", required=False),
                ToolParameter(name="task_id", type="string", description="Filter opsional task_id", required=False),
                ToolParameter(name="actor", type="string", description="Identitas pengirim event", required=False),
                ToolParameter(name="event_payload", type="object", description="Data tambahan dari event", required=False),
            ],
            returns="Dict berisi daftar task yang berhasil dibangunkan",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        event_type = (payload.get("event_type") or "").strip()
        if not event_type:
            return ToolResult.failure("Missing required parameter: event_type", "MISSING_PARAMETERS")
        resumed = _get_service().resume_event(
            event_type,
            goal_id=payload.get("goal_id"),
            task_id=payload.get("task_id"),
            event_payload=payload.get("event_payload"),
            actor=payload.get("actor") or "webhook",
        )
        return ToolResult.success({"count": len(resumed), "resumed": resumed})
