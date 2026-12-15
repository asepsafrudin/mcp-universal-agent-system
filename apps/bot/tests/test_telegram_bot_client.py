"""Uji unit & fungsional sintetis klien Telegram `apps/bot/main.py` (Fase 4.2b)."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

bot_main = importlib.import_module("apps.bot.main")


class _FakeThinkingMsg:
    def __init__(self, message_id: int = 4242) -> None:
        self.message_id = message_id
        self.edits: list[str] = []

    async def edit_text(self, text: str, parse_mode: str | None = None) -> None:
        self.edits.append(text)


class _FakeIncomingMsg:
    def __init__(self, text: str) -> None:
        self.text = text
        self.replies: list[str] = []
        self.thinking = _FakeThinkingMsg()

    async def reply_text(self, text: str, parse_mode: str | None = None) -> _FakeThinkingMsg:
        self.replies.append(text)
        return self.thinking


@pytest.mark.asyncio
async def test_start_command_sends_greeting() -> None:
    msg = _FakeIncomingMsg("/start")
    update = SimpleNamespace(message=msg, effective_user=SimpleNamespace(id=99001))
    await bot_main.start(update, SimpleNamespace())
    assert len(msg.replies) == 1
    assert "agen AI" in msg.replies[0]


@pytest.mark.asyncio
async def test_handle_message_forwards_telegram_payload_to_orchestrator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}

    class _FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, *, json: dict, headers: dict, timeout: float):
            captured["url"] = url
            captured["json"] = json
            captured["headers"] = headers
            captured["timeout"] = timeout
            return SimpleNamespace(status_code=202)

    monkeypatch.setattr(bot_main.httpx, "AsyncClient", _FakeAsyncClient)
    monkeypatch.setenv("WEBHOOK_SECRET", "uji-secret-sintetis")

    msg = _FakeIncomingMsg("Halo dari uji sintetis Telegram")
    update = SimpleNamespace(message=msg, effective_user=SimpleNamespace(id=778899))
    await bot_main.handle_message(update, SimpleNamespace())

    assert captured["url"] == bot_main.FASTAPI_URL
    assert captured["json"] == {
        "platform": "telegram",
        "user_id": "778899",
        "message": "Halo dari uji sintetis Telegram",
        "webhook_url": "4242",
    }
    assert captured["headers"] == {"X-Webhook-Secret": "uji-secret-sintetis"}
    assert len(msg.thinking.edits) == 1
    assert "antrean AI" in msg.thinking.edits[0]


@pytest.mark.asyncio
async def test_handle_message_reports_error_gracefully_on_http_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        post = AsyncMock(side_effect=RuntimeError("connection refused"))

    monkeypatch.setattr(bot_main.httpx, "AsyncClient", _FailingClient)

    msg = _FakeIncomingMsg("Uji error koneksi")
    update = SimpleNamespace(message=msg, effective_user=SimpleNamespace(id=112233))
    await bot_main.handle_message(update, SimpleNamespace())

    assert len(msg.thinking.edits) == 1
    assert "tidak aktif" in msg.thinking.edits[0]
