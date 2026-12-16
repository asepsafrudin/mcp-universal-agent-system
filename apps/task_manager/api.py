"""FastAPI Control Plane & Web Task Board untuk Agentic Task Manager (:8112)."""
from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from apps.task_manager.config import settings
from apps.task_manager.models import ApprovalDecision
from apps.task_manager.service import TaskManagerService

BOARD_HTML_PATH = Path(__file__).resolve().parent / "board.html"

_service: Optional[TaskManagerService] = None


def get_task_manager_service() -> TaskManagerService:
    global _service
    if _service is None:
        _service = TaskManagerService()
    return _service


def set_task_manager_service(service: TaskManagerService) -> None:
    """Setter eksplisit untuk injeksi service saat testing."""
    global _service
    _service = service


def _require_admin_if_configured(
    authorization: Optional[str],
    x_admin_token: Optional[str],
) -> None:
    expected = settings.admin_token
    if not expected:
        return
    token = x_admin_token or ""
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Unauthorized: admin token invalid")


class CaptureIdeaRequest(BaseModel):
    title: str
    raw_idea: str
    owner_id: str
    namespace: Optional[str] = None
    source_channel: str = "web_board"
    metadata: Optional[Dict[str, Any]] = None


class PlanRequest(BaseModel):
    actor: str = "task-manager"


class DecideRequest(BaseModel):
    decision: ApprovalDecision
    decided_by: str
    notes: Optional[str] = None


class PriorityRequest(BaseModel):
    priority_band: str
    actor: str = "user"


class GoalActionRequest(BaseModel):
    actor: str = "user"
    reason: Optional[str] = None


class DispatchRequest(BaseModel):
    max_dispatches: Optional[int] = None


class ResumeEventRequest(BaseModel):
    event_type: str
    goal_id: Optional[str] = None
    task_id: Optional[str] = None
    actor: str = "webhook"
    event_payload: Optional[Dict[str, Any]] = None


app = FastAPI(
    title="MCP Agentic Task Manager Control Plane",
    description="Dashboard Visibilitas, HITL Approval Queue, & Closed-Loop Control (Proposal #29)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3080",
        "http://localhost:3080",
        "http://127.0.0.1:8112",
        "http://localhost:8112",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "mcp-task-manager",
        "port": settings.api_port,
        "backend": settings.backend,
    }


@app.get("/", response_class=HTMLResponse)
async def task_board() -> HTMLResponse:
    return HTMLResponse(BOARD_HTML_PATH.read_text(encoding="utf-8"))


@app.get("/api/v1/board")
async def get_board(limit: int = 100) -> Dict[str, Any]:
    return get_task_manager_service().get_board_snapshot(limit=limit)


@app.post("/api/v1/goals/idea")
async def capture_idea(
    req: CaptureIdeaRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        goal = get_task_manager_service().capture_idea(
            title=req.title,
            raw_idea=req.raw_idea,
            owner_id=req.owner_id,
            namespace=req.namespace,
            source_channel=req.source_channel,
            metadata=req.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"goal": goal.model_dump(mode="json")}


@app.post("/api/v1/goals/{goal_id}/plan")
async def plan_goal(
    goal_id: str,
    req: PlanRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        return await get_task_manager_service().ground_and_plan(goal_id, actor=req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/goals/{goal_id}/decide")
async def decide_goal(
    goal_id: str,
    req: DecideRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        return get_task_manager_service().decide_goal(
            goal_id, req.decision, req.decided_by, notes=req.notes
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/goals/{goal_id}/priority")
async def update_priority(
    goal_id: str,
    req: PriorityRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        goal = get_task_manager_service().set_priority(
            goal_id, req.priority_band, actor=req.actor
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"goal": goal}


@app.post("/api/v1/goals/{goal_id}/pause")
async def pause_goal(
    goal_id: str,
    req: GoalActionRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        goal = get_task_manager_service().pause_goal(
            goal_id,
            actor=req.actor,
            reason=req.reason or "Dijeda via Control Plane",
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"goal": goal}


@app.post("/api/v1/goals/{goal_id}/cancel")
async def cancel_goal(
    goal_id: str,
    req: GoalActionRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        goal = get_task_manager_service().cancel_goal(
            goal_id,
            actor=req.actor,
            reason=req.reason or "Dibatalkan via Control Plane",
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"goal": goal}


@app.post("/api/v1/dispatch")
async def trigger_dispatch(
    req: DispatchRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    return await get_task_manager_service().run_dispatch_cycle(
        max_dispatches=req.max_dispatches
    )


@app.post("/api/v1/events/resume")
async def trigger_resume(
    req: ResumeEventRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    resumed = get_task_manager_service().resume_event(
        req.event_type,
        goal_id=req.goal_id,
        task_id=req.task_id,
        event_payload=req.event_payload,
        actor=req.actor,
    )
    return {"count": len(resumed), "resumed": resumed}
