"""
HTTP client for the modular MCP servers.

Every call is a real network call. There is no mock fallback: if a server is
unreachable the caller receives an explicit error object naming the server, so
a downstream outage can never be mistaken for a successful (empty) result.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from servers.orchestrator import config
from servers.security_primitives import (
    current_request_id,
    emit_observability_event,
)

logger = logging.getLogger(__name__)


def get_request_id() -> str | None:
    """Return the request ID active in the incoming HTTP context."""
    return current_request_id()


def _request_headers(server: Optional[str] = None) -> Dict[str, str]:
    """Header observabilitas + token server khusus yang mewajibkannya.

    Token hanya dikirim ke server yang memerlukan (saat ini ``memory``), agar
    kredensial satu server tidak bocor ke seluruh downstream lain (S0-2).
    """
    request_id = get_request_id()
    headers: Dict[str, str] = {"X-Request-ID": request_id} if request_id else {}
    if server == "memory":
        token = os.environ.get("MEMORY_MCP_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return headers


class ServerUnreachable(RuntimeError):
    """Raised when a downstream server cannot be reached."""


def _url(server: str) -> str:
    url = config.server_url(server)
    if not url:
        raise ServerUnreachable(f"no URL configured for server '{server}'")
    return url


def health(server: str, timeout: Optional[float] = None) -> Dict[str, Any]:
    """Probe a server's /health endpoint."""
    timeout = timeout or config.PROBE_TIMEOUT
    try:
        resp = httpx.get(
            f"{_url(server)}/health",
            headers=_request_headers(server),
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return {
            "server": server,
            "reachable": True,
            "status": data.get("status", "ok"),
            "tools_available": data.get("tools_available"),
            "detail": data,
        }
    except httpx.TimeoutException as exc:
        return {
            "server": server,
            "reachable": False,
            "status": "unreachable",
            "error": str(exc),
            "error_code": "timeout",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "server": server,
            "reachable": False,
            "status": "unreachable",
            "error": str(exc),
            "error_code": "network_error",
        }


def all_status(timeout: Optional[float] = None) -> List[Dict[str, Any]]:
    """Probe downstream servers sequentially, excluding this server itself."""
    return [
        health(name, timeout)
        for name in config.known_servers()
        if name != config.SERVER_ID
    ]


def list_tools(server: str, timeout: Optional[float] = None) -> Dict[str, Any]:
    """Fetch a server's tool definitions."""
    timeout = timeout or config.CALL_TIMEOUT
    try:
        resp = httpx.get(
            f"{_url(server)}/tools",
            headers=_request_headers(server),
            timeout=timeout,
        )
        resp.raise_for_status()
        return {"server": server, "tools": resp.json().get("tools", [])}
    except Exception as exc:  # noqa: BLE001
        return {"server": server, "error": str(exc), "tools": []}


def is_idempotent(server: str, tool: str, timeout: Optional[float] = None) -> bool:
        """Read tool retry metadata; missing or invalid metadata always fails closed."""
        timeout = timeout or config.CALL_TIMEOUT
        try:
            response = httpx.get(
                f"{_url(server)}/tools/{quote(tool, safe='')}",
                headers=_request_headers(server),
                timeout=timeout,
            )
            response.raise_for_status()
            definition = response.json()
            idempotent = isinstance(definition, dict) and definition.get("idempotent") is True
        except Exception:  # noqa: BLE001
            emit_observability_event(
                "tool_metadata_lookup",
                request_id=get_request_id(),
                server=server,
                tool=tool,
                outcome="unavailable",
                idempotent=False,
            )
            return False

        emit_observability_event(
            "tool_metadata_lookup",
            request_id=get_request_id(),
            server=server,
            tool=tool,
            outcome="available",
            idempotent=idempotent,
        )
        return idempotent


def call_tool(
    server: str,
    tool: str,
    payload: Optional[Dict[str, Any]] = None,
    timeout: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Invoke a tool on a downstream server.

    Returns a normalised envelope:
        {server, tool, ok, data, error, error_code, http_status}
    Never raises for a server-side failure — the caller decides what to do.
    """
    timeout = timeout or config.CALL_TIMEOUT
    try:
        url = f"{_url(server)}/tools/call"
    except ServerUnreachable as exc:
        return {
            "server": server, "tool": tool, "ok": False,
            "error": str(exc), "error_code": "server_not_configured",
        }

    try:
        resp = httpx.post(
            url,
            json={"tool": tool, "payload": payload or {}},
            headers=_request_headers(server),
            timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        return {
            "server": server, "tool": tool, "ok": False,
            "error": f"request timed out after {timeout}s: {exc}",
            "error_code": "timeout",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "server": server, "tool": tool, "ok": False,
            "error": f"request failed: {exc}", "error_code": "network_error",
        }

    try:
        body = resp.json()
    except ValueError:
        return {
            "server": server, "tool": tool, "ok": False,
            "error": f"non-JSON response (HTTP {resp.status_code}): {resp.text[:200]}",
            "error_code": "bad_response", "http_status": resp.status_code,
        }

    return {
        "server": server,
        "tool": tool,
        "ok": bool(body.get("success")),
        "data": body.get("data"),
        "error": body.get("error"),
        "error_code": body.get("error_code"),
        "http_status": resp.status_code,
    }


def route_task(task: str, timeout: Optional[float] = None) -> Dict[str, Any]:
    """
    Ask the Decision Server to classify a task.

    Raises ServerUnreachable when the decision server cannot be reached — the
    orchestrator must not fabricate a route in that case.
    """
    result = call_tool(config.PLANNING_DEPENDENCY, "decision_classify", {"task": task}, timeout)
    if not result.get("ok"):
        raise ServerUnreachable(
            f"decision server unavailable ({result.get('error_code')}): {result.get('error')}"
        )
    return result.get("data") or {}


def reachable_servers(timeout: Optional[float] = None) -> List[str]:
    """Names of servers currently answering /health."""
    return [s["server"] for s in all_status(timeout) if s.get("reachable")]
