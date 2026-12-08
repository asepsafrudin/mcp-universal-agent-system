#!/usr/bin/env python3
"""Unit test modul akses web Satria (TASK-273, Fase 1)."""

from __future__ import annotations

import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))

from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from access.config import AccessSettings  # noqa: E402
from access.notifier import LoggingNotifier  # noqa: E402
from access.security import iso  # noqa: E402
from access.service import AccessError, AccessService  # noqa: E402
from access.store import AccessStore  # noqa: E402
try:
    from integrations.whatsapp.whitelist_guard import normalize_phone_number  # noqa: E402
except ImportError:
    # `integrations` tidak ada di checkout repo; `serve` pada workspace
    # evaluasi-uu23-2014 adalah sumber kanonik. Path diturunkan dari MCP_ROOT
    # agar sah di runner CI, bukan literal host (TASK-349).
    p = str(MCP_ROOT / "workspace" / "evaluasi-uu23-2014")
    if p not in sys.path:
        sys.path.insert(0, p)
    from serve.whitelist_guard import normalize_phone_number  # noqa: E402
from routers.access import get_service, require_access_secret, router  # noqa: E402


class FakeWhitelist:
    def __init__(self) -> None:
        self.users: dict[str, dict] = {}

    def normalize(self, phone: str) -> str:
        digits = "".join(c for c in str(phone or "") if c.isdigit() or c == "+")
        if digits.startswith("08"):
            return "+62" + digits[1:]
        if digits.startswith("628"):
            return "+" + digits
        if digits.startswith("8") and 9 <= len(digits) <= 13:
            return "+62" + digits
        return digits

    def get_user(self, phone: str) -> dict | None:
        return self.users.get(self.normalize(phone))

    def get_by_nip(self, nip: str) -> dict | None:
        clean = re.sub(r"\D", "", str(nip or ""))
        for user in self.users.values():
            if user.get("nip") == clean:
                return user
        return None

    def save_web_user(self, phone: str, nip: str, name: str) -> dict:
        phone_n = self.normalize(phone)
        user = {
            "user_id": "user_" + phone_n[-4:],
            "phone_number": phone_n,
            "full_name": name,
            "nip": nip,
            "role": "WEB_VIEWER",
            "permissions": ["web_access"],
        }
        self.users[phone_n] = user
        return user


class Clock:
    def __init__(self) -> None:
        self.t = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t

    def advance(self, **kwargs) -> None:
        self.t += timedelta(**kwargs)


@pytest.fixture
def ctx(tmp_path):
    settings = AccessSettings(
        db_path=tmp_path / "access.db",
        session_secret="test-session-secret",
        shared_secret="test-shared-secret",
        public_base="https://uu23.test",
        otp_ttl_sec=300,
        handoff_ttl_sec=600,
        session_hours=8,
        session_idle_min=120,
        audit_retention_days=90,
    )
    store = AccessStore(settings.db_path)
    whitelist = FakeWhitelist()
    notifier = LoggingNotifier()
    clock = Clock()
    service = AccessService(store, whitelist, notifier, settings, now_fn=clock)
    return service, store, whitelist, notifier, clock


def _code_from(message: str) -> str:
    match = re.search(r"\b(\d{6})\b", message)
    assert match, f"kode OTP tidak ditemukan pada pesan: {message!r}"
    return match.group(1)


def _client(ctx, monkeypatch, bypass_secret: bool = False) -> TestClient:
    service = ctx[0]
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_service] = lambda: service
    if bypass_secret:
        app.dependency_overrides[require_access_secret] = lambda: True
    monkeypatch.setenv("ACCESS_SHARED_SECRET", "test-shared-secret")
    return TestClient(app)


def test_normalize_phone_variants():
    assert normalize_phone_number("08123456789") == "+628123456789"
    assert normalize_phone_number("8123456789") == "+628123456789"
    assert normalize_phone_number("81574191868") == "+6281574191868"
    assert normalize_phone_number("628123456789") == "+628123456789"
    assert normalize_phone_number("+628123456789") == "+628123456789"


async def test_start_unregistered_creates_flow(ctx):
    service, store, _, notifier, _ = ctx
    result = await service.start("08111222333")
    assert result["mode"] == "register"
    assert result["flow_id"]
    assert store.get_flow(result["flow_id"])["status"] == "PENDING"
    assert notifier.messages and "NIP#NAMA" in notifier.messages[0][1]


async def test_start_whitelisted_is_login(ctx):
    service, _, whitelist, notifier, _ = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    result = await service.start("08111222333")
    assert result["mode"] == "login"
    assert result["flow_id"] is None
    assert not notifier.messages


async def test_registration_handoff_and_complete(ctx):
    service, store, whitelist, notifier, _ = ctx
    start = await service.start("08111222333")
    registered = await service.mark_registered(
        start["flow_id"], "197711122006141001", "AMARYADI", sender_phone="08111222333"
    )
    assert store.get_flow(start["flow_id"])["status"] == "REGISTERED"
    assert registered["code"] and registered["handoff_token"]
    assert any("handoff=" in msg for _, msg in notifier.messages)

    session = await service.complete(start["flow_id"], registered["code"])
    assert session["token"]
    assert session["user"]["role"] == "WEB_VIEWER"
    assert store.get_flow(start["flow_id"])["status"] == "COMPLETED"
    assert service.get_session(session["token"])["user_id"] == session["user"]["user_id"]
    assert whitelist.get_user("08111222333") is not None


async def test_handoff_replay_rejected(ctx):
    service, _, _, _, _ = ctx
    start = await service.start("08111222333")
    registered = await service.mark_registered(
        start["flow_id"], "197711122006141001", "AMARYADI"
    )
    await service.complete(start["flow_id"], registered["code"])
    with pytest.raises(AccessError) as exc:
        await service.complete(start["flow_id"], registered["code"])
    assert exc.value.status == 409


async def test_handoff_wrong_code_locks_after_five(ctx):
    service, store, _, _, _ = ctx
    start = await service.start("08111222333")
    await service.mark_registered(start["flow_id"], "197711122006141001", "AMARYADI")
    for _ in range(4):
        with pytest.raises(AccessError) as exc:
            await service.complete(start["flow_id"], "000000")
        assert exc.value.status == 401
    with pytest.raises(AccessError) as exc:
        await service.complete(start["flow_id"], "000000")
    assert exc.value.status == 429
    assert store.get_flow(start["flow_id"])["status"] == "LOCKED"


async def test_otp_login_and_replay(ctx):
    service, _, whitelist, notifier, _ = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    result = await service.request_otp("08111222333")
    assert result["sent"] is True
    code = _code_from(notifier.messages[-1][1])
    session = await service.verify_otp("08111222333", code)
    assert session["token"]
    with pytest.raises(AccessError) as exc:
        await service.verify_otp("08111222333", code)
    assert exc.value.status == 401


async def test_otp_unknown_phone_is_generic(ctx):
    service, _, _, notifier, _ = ctx
    result = await service.request_otp("08199999999")
    assert result["sent"] is False
    assert not notifier.messages


async def test_otp_rate_limit(ctx):
    service, _, whitelist, notifier, _ = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    for _ in range(3):
        assert (await service.request_otp("08111222333"))["sent"] is True
    sent_before = len(notifier.messages)
    assert (await service.request_otp("08111222333"))["sent"] is False
    assert len(notifier.messages) == sent_before


async def test_otp_expiry(ctx):
    service, _, whitelist, notifier, clock = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    await service.request_otp("08111222333")
    code = _code_from(notifier.messages[-1][1])
    clock.advance(seconds=301)
    with pytest.raises(AccessError) as exc:
        await service.verify_otp("08111222333", code)
    assert exc.value.status == 401


async def test_session_idle_timeout_and_logout(ctx):
    service, _, whitelist, notifier, clock = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    await service.request_otp("08111222333")
    code = _code_from(notifier.messages[-1][1])
    session = await service.verify_otp("08111222333", code)

    clock.advance(minutes=121)
    with pytest.raises(AccessError) as exc:
        service.get_session(session["token"])
    assert exc.value.code == "idle_timeout"

    await service.request_otp("08111222333")
    code2 = _code_from(notifier.messages[-1][1])
    session2 = await service.verify_otp("08111222333", code2)
    service.logout(session2["token"])
    with pytest.raises(AccessError) as exc:
        service.get_session(session2["token"])
    assert exc.value.status == 401


async def test_register_complete_creates_flow_and_handoff(ctx):
    service, store, whitelist, notifier, _ = ctx
    result = await service.register_complete(
        "08111222333", "197711122006141001", "AMARYADI"
    )
    assert result["status"] == "REGISTERED"
    assert store.get_flow(result["flow_id"])["status"] == "REGISTERED"
    assert whitelist.get_user("08111222333")["role"] == "WEB_VIEWER"
    assert any("handoff=" in msg for _, msg in notifier.messages)


def test_router_register_complete(ctx, monkeypatch):
    _, _, whitelist, _, _ = ctx
    client = _client(ctx, monkeypatch, bypass_secret=True)
    response = client.post(
        "/api/v1/access/register/complete",
        json={
            "phone": "08111222333",
            "nip": "197711122006141001",
            "name": "AMARYADI",
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "REGISTERED"
    assert whitelist.get_user("08111222333") is not None


def test_router_requires_shared_secret(ctx, monkeypatch):
    client = _client(ctx, monkeypatch)
    denied = client.post("/api/v1/access/start", json={"phone": "08111222333"})
    assert denied.status_code == 401
    allowed = client.post(
        "/api/v1/access/start",
        json={"phone": "08111222333"},
        headers={"X-Access-Secret": "test-shared-secret"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["mode"] == "register"


def test_router_otp_flow(ctx, monkeypatch):
    _, _, whitelist, notifier, _ = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    client = _client(ctx, monkeypatch, bypass_secret=True)

    assert client.post(
        "/api/v1/access/otp/request", json={"phone": "08111222333"}
    ).status_code == 200
    code = _code_from(notifier.messages[-1][1])
    verified = client.post(
        "/api/v1/access/otp/verify", json={"phone": "08111222333", "code": code}
    )
    assert verified.status_code == 200
    token = verified.json()["token"]

    session = client.get(
        "/api/v1/access/session", headers={"Authorization": f"Bearer {token}"}
    )
    assert session.status_code == 200
    assert session.json()["user_id"] == "u1"

    assert client.post(
        "/api/v1/access/logout", headers={"Authorization": f"Bearer {token}"}
    ).status_code == 204
    assert client.get(
        "/api/v1/access/session", headers={"Authorization": f"Bearer {token}"}
    ).status_code == 401


async def test_store_revoke_all_and_purge(ctx):
    service, store, whitelist, notifier, clock = ctx
    whitelist.users["+628111222333"] = {
        "user_id": "u1",
        "phone_number": "+628111222333",
        "full_name": "Test User",
        "role": "WEB_VIEWER",
    }
    await service.request_otp("08111222333")
    code = _code_from(notifier.messages[-1][1])
    session = await service.verify_otp("08111222333", code)
    assert store.counts()["sessions_active"] == 1

    assert store.revoke_all_sessions(iso(clock())) == 1
    with pytest.raises(AccessError):
        service.get_session(session["token"])

    await service.start("08999999999")
    now = clock()
    flow_before = iso(now + timedelta(days=1))
    session_before = iso(now + timedelta(days=1))
    audit_before = iso(now + timedelta(days=1))
    preview = store.purge_counts(flow_before, session_before, audit_before, iso(now))
    assert preview["flows"] >= 1 and preview["sessions"] >= 1
    deleted = store.purge_expired(flow_before, session_before, audit_before, iso(now))
    assert deleted["flows"] >= 1 and deleted["sessions"] >= 1


async def test_start_whitelisted_without_leading_zero(ctx):
    service, _, whitelist, notifier, _ = ctx
    whitelist.users["+6281574191868"] = {
        "user_id": "romi",
        "phone_number": "+6281574191868",
        "full_name": "Romi",
        "role": "LEGAL_ANALYST",
    }
    result = await service.start("81574191868")
    assert result["mode"] == "login"
    assert result["flow_id"] is None
    assert not notifier.messages
