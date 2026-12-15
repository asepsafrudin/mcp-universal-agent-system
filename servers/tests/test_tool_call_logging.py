"""Tes telemetri pemanggilan tool JSONL ter-scrub (PRD v3.1 Fase 0 / TASK-358).

Memastikan:
1. Pemanggilan tool via HTTP (`TestClient`) dan via `stdio_runner` menulis baris
   JSONL valid ke `MCP_TOOL_CALL_LOG_PATH` berisi `server`, `tool`, `transport`,
   `caller`, `success`, `duration_ms`, dan `ts`.
2. Nilai sensitif pada header caller disensor (`scrub_sensitive_data`) dan payload
   argumen mentah maupun isi respons tidak pernah bocor ke berkas log.
3. Penolakan lintas-domain (`TOOL_NOT_FOUND`) pada stdio juga tercatat sebagai bukti
   audit.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


def test_http_tool_call_writes_scrubbed_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log_file = tmp_path / "tool_calls_http.jsonl"
    monkeypatch.setenv("MCP_TOOL_CALL_LOG_PATH", str(log_file))

    from servers.core.main import app

    fake_token = "ghp_" + ("B" * 28)
    secret_payload_marker = "RAHASIA_PAYLOAD_JANGAN_TERLOG"
    with TestClient(app) as client:
        resp = client.post(
            "/tools/call",
            headers={"X-MCP-Caller": f"librechat token={fake_token}"},
            json={
                "tool": "validate_command",
                "payload": {"command": f"echo {secret_payload_marker}"},
            },
        )
    assert resp.status_code == 200
    assert log_file.is_file(), "berkas log pemanggilan tool HTTP tidak terbentuk"

    raw = log_file.read_text(encoding="utf-8")
    assert fake_token not in raw, "token rahasia pada caller bocor ke log"
    assert secret_payload_marker not in raw, "argumen payload mentah tidak boleh dicatat ke log"

    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    assert len(records) >= 1
    rec = records[-1]
    assert rec["event"] == "tool_call"
    assert rec["server"] == "core"
    assert rec["tool"] == "validate_command"
    assert rec["transport"] == "http"
    assert "<REDACTED>" in rec["caller"]
    assert rec["success"] is True
    assert isinstance(rec["duration_ms"], (int, float))
    assert rec["ts"].endswith("Z")


@pytest.mark.asyncio
async def test_stdio_tool_call_and_cross_domain_logged(tmp_path: Path) -> None:
    log_file = tmp_path / "tool_calls_stdio.jsonl"
    env = dict(os.environ)
    env["MCP_TOOL_CALL_LOG_PATH"] = str(log_file)
    env["MCP_CALLER_ID"] = "antigravity-ide"

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "servers.stdio_runner", "document"],
        cwd=str(ROOT),
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await asyncio.wait_for(session.initialize(), 30.0)
            # 1. Panggilan tool valid (error mode tidak sah tetap tercatat oleh BaseTool)
            await asyncio.wait_for(
                session.call_tool("ocr_extract_text", {"mode": "invalid_mode"}),
                30.0,
            )
            # 2. Panggilan tool lintas domain (TOOL_NOT_FOUND)
            await asyncio.wait_for(
                session.call_tool("read_file", {"path": "/tmp/x"}),
                30.0,
            )

    assert log_file.is_file(), "berkas log pemanggilan tool stdio tidak terbentuk"
    records = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(records) == 2

    first, second = records
    assert first["server"] == "document"
    assert first["tool"] == "ocr_extract_text"
    assert first["transport"] == "stdio"
    assert first["caller"] == "antigravity-ide"
    assert first["success"] is False
    assert first["error_code"] == "INVALID_MODE"

    assert second["server"] == "document"
    assert second["tool"] == "read_file"
    assert second["transport"] == "stdio"
    assert second["error_code"] == "TOOL_NOT_FOUND"
