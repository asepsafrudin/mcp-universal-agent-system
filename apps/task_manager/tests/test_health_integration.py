"""Uji integrasi Health-Awareness pada Agentic Task Manager (Fase 2 & Fase 4)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Dict, List

from fastapi.testclient import TestClient
import pytest

from apps.task_manager import api as tm_api
from apps.task_manager.controller import ClosedLoopController, TaskDispatcher
from apps.task_manager.health_awareness import read_fleet_health_snapshot
from apps.task_manager.models import ApprovalDecision, GoalRecord, TaskRecord, TaskStatus
from apps.task_manager.service import TaskManagerService
from apps.task_manager.store import SQLiteTaskStore


class _RecordingDispatcher(TaskDispatcher):
    def __init__(self) -> None:
        self.called_task_ids: List[str] = []

    async def dispatch(self, goal: GoalRecord, task: TaskRecord) -> Dict[str, Any]:
        self.called_task_ids.append(task.id)
        return {"outcome": "done", "data": {"ok": True}}


def _write_health_status(path: Path, ts: datetime, *, legal_status: str = "healthy") -> None:
    payload = {
        "timestamp": ts.isoformat(),
        "summary": {
            "healthy": 2 if legal_status == "healthy" else 1,
            "warning": 0,
            "critical": 0 if legal_status == "healthy" else 1,
        },
        "critical": {
            "mcp-legal-server": {
                "port": 8019,
                "status": legal_status,
                "diagnosis": (
                    {"root_cause": "Port 8019 tidak listening", "ops_mode": "runner"}
                    if legal_status != "healthy"
                    else {}
                ),
            }
        },
        "optional": {
            "mcp-orchestrator-server": {"port": 8010, "status": "healthy"},
            "rust-crawler": {
                "port": 8110,
                "status": "warning",
                "diagnosis": {"root_cause": "Unit crawler inactive", "ops_mode": "user_unit"},
            },
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_read_fleet_health_snapshot_staleness_and_circuit_breaker(tmp_path: Path) -> None:
    status_file = tmp_path / "health_status.json"
    heal_file = tmp_path / "health_self_heal_state.json"

    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    _write_health_status(status_file, now - timedelta(minutes=25), legal_status="critical")
    heal_file.write_text(
        json.dumps(
            {
                "services": {
                    "ghs-keuangan-api": {"consecutive_failures": 3},
                    "mcp-core-server": {"consecutive_failures": 1},
                }
            }
        ),
        encoding="utf-8",
    )

    snap = read_fleet_health_snapshot(
        status_file,
        heal_file,
        max_age_seconds=900,
        now=now,
    )
    assert snap["available"] is True
    assert snap["stale"] is True
    assert snap["overall"] == "critical"
    assert snap["circuit_breakers_open"] == ["ghs-keuangan-api"]


@pytest.mark.asyncio
async def test_controller_suspends_on_unhealthy_target_and_resumes_selectively(tmp_path: Path) -> None:
    status_file = tmp_path / "health_status.json"
    _write_health_status(status_file, datetime.now(timezone.utc), legal_status="critical")

    store = SQLiteTaskStore(":memory:")
    dispatcher = _RecordingDispatcher()
    controller = ClosedLoopController(
        store,
        dispatcher=dispatcher,
        health_check_enabled=True,
        health_status_path=status_file,
    )
    svc = TaskManagerService(store=store, dispatcher=dispatcher)
    svc.controller = controller

    g_legal = svc.capture_idea("Riset Regulasi", "Analisis DIM UU", "asep", "shared_tech")
    store.replace_goal_tasks(
        g_legal.id,
        [{"step_order": 1, "title": "Audit DIM", "description": "d", "target_server": "legal"}],
    )
    svc.decide_goal(g_legal.id, ApprovalDecision.APPROVE, "asep")

    g_crawl = svc.capture_idea("Crawl JDIH", "Ambil metadata", "asep", "shared_tech")
    store.replace_goal_tasks(
        g_crawl.id,
        [{"step_order": 1, "title": "Crawl", "description": "d", "target_server": "crawler"}],
    )
    svc.decide_goal(g_crawl.id, ApprovalDecision.APPROVE, "asep")

    cycle = await svc.run_dispatch_cycle()
    assert dispatcher.called_task_ids == []
    assert all(item["status"] == TaskStatus.SUSPENDED.value for item in cycle["dispatched"])

    legal_task = store.list_tasks(goal_id=g_legal.id)[0]
    crawl_task = store.list_tasks(goal_id=g_crawl.id)[0]
    assert legal_task.resume_trigger == {"type": "service_recovered", "service": "mcp-legal-server"}
    assert crawl_task.resume_trigger == {"type": "service_recovered", "service": "rust-crawler"}

    # Hanya mcp-legal-server yang pulih -> hanya task legal yang bangkit ke READY
    resumed = svc.resume_event(
        "service_recovered",
        event_payload={"service": "mcp-legal-server"},
        actor="health-agent",
    )
    assert [t["id"] for t in resumed] == [legal_task.id]
    assert store.list_tasks(goal_id=g_legal.id)[0].status == TaskStatus.READY
    assert store.list_tasks(goal_id=g_crawl.id)[0].status == TaskStatus.SUSPENDED


@pytest.mark.asyncio
async def test_controller_ignores_stale_health_status(tmp_path: Path) -> None:
    status_file = tmp_path / "health_status.json"
    old_ts = datetime.now(timezone.utc) - timedelta(minutes=30)
    _write_health_status(status_file, old_ts, legal_status="critical")

    store = SQLiteTaskStore(":memory:")
    dispatcher = _RecordingDispatcher()
    controller = ClosedLoopController(
        store,
        dispatcher=dispatcher,
        health_check_enabled=True,
        health_status_path=status_file,
    )
    svc = TaskManagerService(store=store, dispatcher=dispatcher)
    svc.controller = controller

    g = svc.capture_idea("Riset Regulasi", "Analisis DIM UU", "asep", "shared_tech")
    store.replace_goal_tasks(
        g.id,
        [{"step_order": 1, "title": "Audit DIM", "description": "d", "target_server": "legal"}],
    )
    svc.decide_goal(g.id, ApprovalDecision.APPROVE, "asep")

    cycle = await svc.run_dispatch_cycle()
    assert len(dispatcher.called_task_ids) == 1
    assert cycle["dispatched"][0]["status"] == TaskStatus.DONE.value


def test_meta_overview_exposes_fleet_health(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    status_file = tmp_path / "health_status.json"
    _write_health_status(status_file, datetime.now(timezone.utc), legal_status="critical")

    monkeypatch.setattr(
        tm_api,
        "read_fleet_health_snapshot",
        lambda: read_fleet_health_snapshot(status_file, tmp_path / "missing_heal.json"),
    )

    prev = tm_api.get_task_manager_service()
    try:
        tm_api.set_task_manager_service(TaskManagerService(store=SQLiteTaskStore(":memory:")))
        client = TestClient(tm_api.app)
        resp = client.get("/api/v1/meta/overview")
        assert resp.status_code == 200
        body = resp.json()
        assert body["fleet_health"]["available"] is True
        assert body["fleet_health"]["overall"] == "critical"
        assert any(
            item["service"] == "mcp-legal-server"
            for item in body["fleet_health"]["unhealthy_services"]
        )
    finally:
        tm_api.set_task_manager_service(prev)


def test_lifespan_logs_recovery_failure_but_still_starts(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Regresi audit #1: kegagalan recovery saat startup tetap fail-soft namun tercatat di log."""
    import logging

    class _BrokenService:
        def recover_interrupted(self, _reason: str) -> None:
            raise RuntimeError("db terkunci")

    monkeypatch.setattr(tm_api, "get_task_manager_service", lambda: _BrokenService())
    with caplog.at_level(logging.ERROR, logger="task_manager.api"):
        with TestClient(tm_api.app):
            pass
    assert "Pemulihan task 'running' saat startup gagal" in caplog.text
