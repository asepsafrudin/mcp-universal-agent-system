#!/usr/bin/env python3
"""Test penjaga laju & idempotensi webhook WhatsApp (TASK-333 S1-8)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from webhook_guard import WebhookGuard  # noqa: E402


@pytest.mark.unit
def test_rate_limit_per_pengguna():
    guard = WebhookGuard(per_user=2, global_limit=100, window_seconds=60, dedup_ttl_seconds=0)
    assert guard.check("u1", None, now=0)[0] is True
    assert guard.check("u1", None, now=1)[0] is True
    allowed, reason = guard.check("u1", None, now=2)
    assert allowed is False and reason == "rate_user"
    # Pengguna lain tidak terdampak
    assert guard.check("u2", None, now=2)[0] is True
    # Window bergulir: setelah 61 detik kuota pulih
    assert guard.check("u1", None, now=62)[0] is True


@pytest.mark.unit
def test_rate_limit_global():
    guard = WebhookGuard(per_user=10, global_limit=2, window_seconds=60, dedup_ttl_seconds=0)
    assert guard.check("a", None, now=0)[0] is True
    assert guard.check("b", None, now=1)[0] is True
    allowed, reason = guard.check("c", None, now=2)
    assert allowed is False and reason == "rate_global"


@pytest.mark.unit
def test_dedup_request_id_dan_ttl():
    guard = WebhookGuard(per_user=10, global_limit=10, window_seconds=60, dedup_ttl_seconds=60)
    assert guard.check("u", "req-1", now=0)[0] is True
    allowed, reason = guard.check("u", "req-1", now=5)
    assert allowed is False and reason == "duplicate"
    # TTL habis -> boleh diproses lagi
    assert guard.check("u", "req-1", now=61)[0] is True


@pytest.mark.unit
def test_limit_nonaktif():
    guard = WebhookGuard(enabled=False, per_user=1, global_limit=1, dedup_ttl_seconds=60)
    for _ in range(50):
        assert guard.check("u", "req-sama")[0] is True


@pytest.mark.unit
def test_endpoint_menolak_duplikat_dan_banjir(monkeypatch):
    import main as bot_main

    async def _noop_observe(*_args, **_kwargs):
        return None

    class _FakeResponse:
        status_code = 200

        def json(self):
            return {"status": "ok"}

    class _FakeClient:
        async def post(self, *_args, **_kwargs):
            return _FakeResponse()

    monkeypatch.setenv("MCP_WEBHOOK_SECRET", "uji-secret")
    monkeypatch.setattr(bot_main, "shadow_observe", _noop_observe)
    monkeypatch.setattr(bot_main, "get_http_client", lambda: _FakeClient())
    monkeypatch.setattr(
        bot_main,
        "_WEBHOOK_GUARD",
        WebhookGuard(per_user=1, global_limit=10, window_seconds=60, dedup_ttl_seconds=60),
    )

    client = TestClient(bot_main.app)
    headers = {"X-Webhook-Secret": "uji-secret"}
    payload = {"user_id": "628111@s.whatsapp.net", "message": "halo", "request_id": "req-a"}

    first = client.post("/webhook/wa", json=payload, headers=headers)
    assert first.status_code == 200

    duplicate = client.post("/webhook/wa", json=payload, headers=headers)
    assert duplicate.status_code == 200
    assert duplicate.json()["status"] == "duplicate_ignored"

    flood = client.post(
        "/webhook/wa",
        json={**payload, "request_id": "req-b"},
        headers=headers,
    )
    assert flood.status_code == 429
    assert flood.headers.get("Retry-After") == "60"
