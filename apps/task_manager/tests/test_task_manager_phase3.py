"""Unit test Fase 3 Agentic Task Manager — Control Plane, Web Task Board & Notifier."""
from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from apps.task_manager import api as tm_api
from apps.task_manager.config import settings
from apps.task_manager.models import GoalStatus
from apps.task_manager.notifier import AntiBloatNotifier
from apps.task_manager.service import TaskManagerService
from apps.task_manager.store import SQLiteTaskStore
from apps.task_manager.tests.test_task_manager_phase2 import _StubDispatcher


@pytest.mark.asyncio
async def test_antibloat_notifier_filters_and_deduplicates() -> None:
    sent_payloads = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent_payloads.append(request.content.decode("utf-8"))
        return httpx.Response(200, json={"status": "sent"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        notifier = AntiBloatNotifier(
            enabled=True,
            recipient="6285717223889",
            http_client=client,
        )
        # Event non-kritis difilter
        r0 = await notifier.notify("task_started", "g1", "Judul")
        assert r0["sent"] is False
        assert r0["reason"] == "filtered_non_critical"

        # Event kritis pertama terkirim
        r1 = await notifier.notify("approval_needed", "g1", "Judul", "Perlu review")
        assert r1["sent"] is True

        # Event kritis yang sama dideduplikasi
        r2 = await notifier.notify("approval_needed", "g1", "Judul", "Perlu review")
        assert r2["sent"] is False
        assert r2["reason"] == "deduplicated"

    assert len(sent_payloads) == 1


def test_control_plane_board_lifecycle_and_controls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "admin_token", "")
    svc = TaskManagerService(
        store=SQLiteTaskStore(":memory:"),
        dispatcher=_StubDispatcher(),
        notifier=AntiBloatNotifier(enabled=False),
    )
    tm_api.set_task_manager_service(svc)
    client = TestClient(tm_api.app)

    # Health & HTML UI
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["port"] == 8112

    ui = client.get("/")
    assert ui.status_code == 200
    assert "Agentic Task Manager" in ui.text

    # 1. Capture idea -> masuk idea_inbox
    cap = client.post(
        "/api/v1/goals/idea",
        json={
            "title": "Riset Permendagri Baru",
            "raw_idea": "Telusuri regulasi dan susun draf nota dinas",
            "owner_id": "asep",
            "namespace": "shared_tech",
        },
    )
    assert cap.status_code == 200
    gid = cap.json()["goal"]["id"]

    board1 = client.get("/api/v1/board").json()
    assert board1["summary"]["idea_inbox"] == 1

    # 2. Plan -> masuk approval_queue
    plan = client.post(f"/api/v1/goals/{gid}/plan", json={"actor": "asep"})
    assert plan.status_code == 200
    assert plan.json()["goal"]["status"] == GoalStatus.AWAITING_APPROVAL.value

    board2 = client.get("/api/v1/board").json()
    assert board2["summary"]["approval_queue"] == 1

    # 3. Approve -> masuk active_goals
    dec = client.post(
        f"/api/v1/goals/{gid}/decide",
        json={"decision": "approve", "decided_by": "asep"},
    )
    assert dec.status_code == 200
    assert dec.json()["goal"]["status"] == GoalStatus.RUNNING.value

    # 4. Ubah prioritas & pause -> masuk suspended_goals
    prio = client.post(
        f"/api/v1/goals/{gid}/priority",
        json={"priority_band": "critical", "actor": "asep"},
    )
    assert prio.status_code == 200
    assert prio.json()["goal"]["priority_band"] == "critical"

    paused = client.post(
        f"/api/v1/goals/{gid}/pause",
        json={"actor": "asep", "reason": "Tunggu arahan"},
    )
    assert paused.status_code == 200
    assert paused.json()["goal"]["status"] == GoalStatus.SUSPENDED.value

    # 5. Cancel -> masuk completed_goals
    cancelled = client.post(
        f"/api/v1/goals/{gid}/cancel",
        json={"actor": "asep"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["goal"]["status"] == GoalStatus.CANCELLED.value

    board3 = client.get("/api/v1/board").json()
    assert board3["summary"]["completed_goals"] == 1


def test_control_plane_enforces_admin_token_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "admin_token", "secret-uji-fase3")
    svc = TaskManagerService(
        store=SQLiteTaskStore(":memory:"),
        notifier=AntiBloatNotifier(enabled=False),
    )
    tm_api.set_task_manager_service(svc)
    client = TestClient(tm_api.app)

    unauth = client.post(
        "/api/v1/goals/idea",
        json={
            "title": "Tanpa Token",
            "raw_idea": "Harus ditolak",
            "owner_id": "asep",
            "namespace": "shared_tech",
        },
    )
    assert unauth.status_code == 401

    auth = client.post(
        "/api/v1/goals/idea",
        headers={"X-Admin-Token": "secret-uji-fase3"},
        json={
            "title": "Dengan Token",
            "raw_idea": "Harus diterima",
            "owner_id": "asep",
            "namespace": "shared_tech",
        },
    )
    assert auth.status_code == 200
