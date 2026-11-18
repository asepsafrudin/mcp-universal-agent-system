"""
Telegram Provider - Bridge Server

Telegram Bot API client.

Security properties:
- The bot token is part of the Telegram API path (unavoidable with this API),
  so every error string is passed through `credentials.scrub()`, which replaces
  the token with `<REDACTED>` before it can reach a caller or a log.
"""
import logging
from typing import Any, Dict, List, Optional

import httpx

from servers.bridge.tools import credentials as creds
from servers.security_primitives import tag_untrusted

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"
REQUEST_TIMEOUT = 30.0


def _token() -> str:
    return creds.require("TELEGRAM_BOT_TOKEN")


def _default_chat_id() -> str:
    return creds.get("TELEGRAM_CHAT_ID")


def _api_url(token: str, method: str) -> str:
    return f"{TELEGRAM_API_BASE}/bot{token}/{method}"


def _safe_result(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Scrub a Telegram API payload's description field."""
    if not payload.get("ok", False):
        return {
            "status": "error",
            "error": creds.scrub(payload.get("description") or "Telegram API error"),
            "error_code": payload.get("error_code"),
        }
    return {"status": "ok", "result": payload.get("result")}


async def send_message(text: str, chat_id: Optional[str] = None) -> Dict[str, Any]:
    """Send a text message to a Telegram chat."""
    target = chat_id or _default_chat_id()
    if not target:
        return {
            "status": "error",
            "error": "chat_id not provided and TELEGRAM_CHAT_ID is not set",
            "error_code": "missing_chat_id",
        }

    try:
        token = _token()
    except creds.CredentialError as exc:
        return {"status": "error", "error": str(exc), "error_code": "credential_missing"}

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                _api_url(token, "sendMessage"),
                json={"chat_id": target, "text": text},
            )
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "error": creds.scrub(f"Telegram request failed: {exc}"),
            "error_code": "network_error",
        }

    try:
        data = response.json()
    except ValueError:
        return {
            "status": "error",
            "error": creds.scrub(response.text[:200]),
            "error_code": "bad_response",
        }

    result = _safe_result(data)
    if result["status"] == "ok":
        message = result["result"] or {}
        return {
            "status": "sent",
            "message_id": message.get("message_id"),
            "chat_id": target,
        }
    return result


async def get_updates(limit: int = 10) -> Dict[str, Any]:
    """Fetch recent updates (incoming messages) for the bot."""
    try:
        token = _token()
    except creds.CredentialError as exc:
        return {"status": "error", "error": str(exc), "error_code": "credential_missing"}

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.get(
                _api_url(token, "getUpdates"),
                params={"limit": max(1, min(limit, 100))},
            )
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "error": creds.scrub(f"Telegram request failed: {exc}"),
            "error_code": "network_error",
        }

    try:
        data = response.json()
    except ValueError:
        return {
            "status": "error",
            "error": creds.scrub(response.text[:200]),
            "error_code": "bad_response",
        }

    result = _safe_result(data)
    if result["status"] != "ok":
        return result

    updates: List[Dict[str, Any]] = []
    for item in result["result"] or []:
        message = item.get("message") or {}
        chat = message.get("chat") or {}
        updates.append({
            "update_id": item.get("update_id"),
            "message_id": message.get("message_id"),
            "chat_id": chat.get("id"),
            "from": (message.get("from") or {}).get("username"),
            "date": message.get("date"),
            "text": message.get("text"),
        })

    return tag_untrusted({"status": "ok", "count": len(updates), "updates": updates})


async def get_me() -> Dict[str, Any]:
    """Return the bot identity (used by the status endpoint)."""
    try:
        token = _token()
    except creds.CredentialError as exc:
        return {"status": "error", "error": str(exc), "error_code": "credential_missing"}

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.get(_api_url(token, "getMe"))
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "error": creds.scrub(f"Telegram request failed: {exc}"),
            "error_code": "network_error",
        }

    try:
        data = response.json()
    except ValueError:
        return {"status": "error", "error": "bad response", "error_code": "bad_response"}

    result = _safe_result(data)
    if result["status"] != "ok":
        return result

    me = result["result"] or {}
    return {
        "status": "ok",
        "id": me.get("id"),
        "username": me.get("username"),
        "first_name": me.get("first_name"),
    }
