"""FastAPI Control Plane & Web Task Board untuk Agentic Task Manager (:8112)."""
from __future__ import annotations

from contextlib import asynccontextmanager
import hmac
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import httpx
from pydantic import BaseModel

from apps.task_manager.config import settings
from apps.task_manager.health_awareness import read_fleet_health_snapshot
from apps.task_manager.models import ApprovalDecision
from apps.task_manager.service import TaskManagerService

logger = logging.getLogger("task_manager.api")

BOARD_HTML_PATH = Path(__file__).resolve().parent / "board.html"
CRON_REGISTRY_PATH = Path(__file__).resolve().parents[2] / "config" / "cron-registry.json"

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


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    """Pulihkan task yang tertinggal di status `running` saat Control Plane start."""
    try:
        get_task_manager_service().recover_interrupted("startup")
    except Exception:  # noqa: BLE001
        # Tetap fail-soft (service harus start), tetapi kegagalan wajib terlihat di log.
        logger.exception("Pemulihan task 'running' saat startup gagal")
    yield


app = FastAPI(
    title="MCP Agentic Task Manager Control Plane",
    description="Dashboard Visibilitas, HITL Approval Queue, & Closed-Loop Control (Proposal #29)",
    version="1.1.0",
    lifespan=_lifespan,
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


@app.get("/api/v1/goals/{goal_id}")
async def get_goal_detail(goal_id: str) -> Dict[str, Any]:
    detail = get_task_manager_service().get_goal_detail(goal_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Goal tidak ditemukan: {goal_id}")
    return detail


@app.post("/api/v1/tasks/{task_id}/retry")
async def retry_task(
    task_id: str,
    req: GoalActionRequest,
    authorization: Optional[str] = Header(default=None),
    x_admin_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_admin_if_configured(authorization, x_admin_token)
    try:
        return get_task_manager_service().retry_task(task_id, actor=req.actor)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/meta/overview")
async def meta_overview() -> Dict[str, Any]:
    """Read-only meta-tracker status ULA SLA & Cron Registry (Proposal #29 §4)."""
    cron_count = 0
    if CRON_REGISTRY_PATH.is_file():
        try:
            cron_data = json.loads(CRON_REGISTRY_PATH.read_text(encoding="utf-8"))
            cron_count = len(cron_data.get("cron_jobs") or [])
        except Exception:  # noqa: BLE001
            cron_count = 0

    ula_status: Dict[str, Any] = {"reachable": False}
    ula_url = os.getenv("MCP_ULA_URL", "http://127.0.0.1:8018").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get(f"{ula_url}/health")
            if r.status_code == 200:
                h = r.json()
                ula_status = {
                    "reachable": True,
                    "status": h.get("status", "ok"),
                    "tools_available": h.get("tools_available"),
                }
    except Exception as exc:  # noqa: BLE001
        # Endpoint di-poll berkala: cukup level debug; status sudah tercermin di `reachable`.
        logger.debug("Probe ULA %s gagal", ula_url, exc_info=True)
        ula_status["error"] = type(exc).__name__

    fleet_health = read_fleet_health_snapshot()
    return {
        "cron_jobs_registered": cron_count,
        "ula_server": ula_status,
        "fleet_health": {
            "available": fleet_health["available"],
            "stale": fleet_health["stale"],
            "overall": fleet_health["overall"],
            "timestamp": fleet_health["timestamp"],
            "summary": fleet_health["summary"],
            "unhealthy_services": fleet_health["unhealthy_services"],
            "circuit_breakers_open": fleet_health["circuit_breakers_open"],
        },
    }
