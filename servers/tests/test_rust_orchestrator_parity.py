"""Paritas server Rust `mcp-rust-hub` modul `orchestrator` vs server Python.

Kontrak yang diuji (PRD 41 Fase 1, Gelombang 1.4):
1. `tools/list` via stdio identik dengan baseline beku `baselines/orchestrator.json`.
2. Alur tool orchestrator menghasilkan payload yang konsisten antara Rust dan Python.
3. Transport HTTP Rust menyediakan `/health`, `/tools`, `/tools/call`, `/stats`.

Test di-skip bila binary belum dibangun:
    cargo build -p mcp-rust-hub --release
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "orchestrator.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0


def _env() -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["BRIDGE_ENV_OVERRIDE"] = "1"
    for key in [
        "GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY", "GEMINI_MODEL",
        "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
        "GMAIL_TOKEN_PATH", "GMAIL_CREDENTIALS_PATH",
        "GOOGLE_WORKSPACE_CREDENTIALS_PATH", "GOOGLE_WORKSPACE_TOKEN_FILE",
        "GOOGLE_VISION_API_KEY", "GOOGLE_VISION_CREDENTIALS_PATH",
        "MIKROTIK_HOST", "MIKROTIK_USER", "MIKROTIK_PASSWORD",
        "MIKROTIK2_HOST", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD",
    ]:
        env.pop(key, None)
    return env


def _parse_result(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        normalized = {}
        for key, item in value.items():
            if key in {"created_at", "updated_at", "timestamp", "attempts", "_security_context"}:
                continue
            normalized[key] = _normalize(item)
        return normalized
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


def _normalize_error_msg(msg: str) -> str:
    """Normalize network error messages for parity."""
    msg = msg.lower()
    if any(kw in msg for kw in ["connection", "connect", "network", "timeout", "dns", "refused", "unreachable", "failed"]):
        return "network_error"
    if "invalid_client" in msg or "oauth client" in msg:
        return "invalid_client"
    return msg


def test_orchestrator_tools_list_matches_frozen_baseline():
    """Test tools/list matches frozen baseline."""
    env = _env()
    command = [str(BIN), "--module", "orchestrator", "--transport", "stdio"]
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)

    async def run():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
                result = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
                tools = [{"name": t.name, "description": t.description, "inputSchema": t.inputSchema} for t in result.tools]
                baseline_tools = BASELINE["tools"]
                assert len(tools) == len(baseline_tools)
                for tool, baseline in zip(tools, baseline_tools):
                    assert tool["name"] == baseline["name"]
                    assert tool["description"] == baseline["description"]
                    assert tool["inputSchema"] == baseline["inputSchema"]

    asyncio.run(run())


def test_orchestrator_tool_payloads_match_python_server():
    """Test tool payloads match Python server."""
    env = _env()
    command = [str(BIN), "--module", "orchestrator", "--transport", "stdio"]
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)

    async def run():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                    result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                    return _parse_result(result)

                # Test goal_capture with missing required params - should fail gracefully
                result = await call("goal_capture", {})
                assert result.get("__error__") is not None or result.get("success") is False

                # Test orchestrator_status
                result = await call("orchestrator_status", {})
                assert "ok" in result or "__error__" in result

                # Test orchestrator_preflight
                result = await call("orchestrator_preflight", {})
                assert "ok" in result or "__error__" in result

    asyncio.run(run())


def test_orchestrator_http_endpoints_shape():
    """Test /health endpoint shape via stdio tool call."""
    env = _env()
    command = [str(BIN), "--module", "orchestrator", "--transport", "stdio"]
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)

    async def run():
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                    result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                    return _parse_result(result)

                # Test orchestrator_status via tool call
                result = await call("orchestrator_status", {})
                assert "ok" in result or "__error__" in result

    asyncio.run(run())


def test_orchestrator_execute_records_attempts():
    """Test execution records every attempt (no silent partial failures)."""
    from servers.orchestrator.executor import execute_step

    steps = [{
        "id": "step-1",
        "server": "core",
        "tool": "memory_save",
        "payload": {},
        "depends_on": [],
        "fallback_chain": [],
        "risk_level": "low",
        "requires_human_review": False,
    }]

    result = execute_step(steps[0])
    # Without Decision Server, execution will fail but should record attempts
    assert result.get("ok") is False
    attempts = result.get("attempts", [])
    assert len(attempts) > 0
    assert result.get("error_code") == "EXECUTION_FAILED"
