"""Unit test untuk bridge Rust HTTP & mcp-execution-engine pada smolagents tool_bindings."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest

from servers.orchestrator.workflows import tool_bindings


def test_read_and_write_workspace_file_uses_rust_octofs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sample_rel = "storage/tmp/test_smolagents_bridge.txt"
    monkeypatch.setenv("SMOLAGENTS_USE_RUST_MCP", "1")

    def fake_post(url: str, json: dict, timeout: float):  # noqa: A002
        resp = MagicMock()
        resp.status_code = 200
        if json["tool"] == "octofs_write":
            assert ":8020/tools/call" in url
            resp.json.return_value = {"success": True, "data": {"status": "ok", "bytes": 5}}
        elif json["tool"] == "octofs_read":
            assert ":8020/tools/call" in url
            resp.json.return_value = {"success": True, "data": {"status": "ok", "content": "hello"}}
        return resp

    with patch.object(tool_bindings.httpx, "post", side_effect=fake_post):
        w_out = tool_bindings.write_workspace_file(sample_rel, "hello")
        r_out = tool_bindings.read_workspace_file(sample_rel)

    assert "Sukses menulis file" in w_out
    assert r_out == "hello"


def test_run_tests_uses_rust_core_and_falls_back_when_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMOLAGENTS_USE_RUST_MCP", "1")
    monkeypatch.setenv("SMOLAGENTS_STRICT_RUST", "0")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "success": True,
        "data": {"passed_run": True, "returncode": 0, "stdout": "3 passed", "stderr": ""},
    }

    with patch.object(tool_bindings.httpx, "post", return_value=mock_resp) as post_mock:
        out = tool_bindings.run_tests("servers/orchestrator/tests")
    assert "[PASSED]" in out
    assert "3 passed" in out
    assert ":8002/tools/call" in post_mock.call_args.args[0]

    # Saat Rust core offline & strict=0 -> fallback ke RunTestsTool Python
    fake_result = MagicMock(success=True, data={"passed_run": True, "returncode": 0, "stdout": "fallback ok", "stderr": ""})
    with (
        patch.object(tool_bindings.httpx, "post", side_effect=httpx.ConnectError("offline")),
        patch("servers.core.tools.dev_tasks.RunTestsTool.execute", new=MagicMock(return_value=fake_result)),
        patch.object(tool_bindings, "_run_coro_sync", return_value=fake_result),
    ):
        fb_out = tool_bindings.run_tests("servers/orchestrator/tests")
    assert "[PASSED]" in fb_out
    assert "fallback ok" in fb_out


def test_strict_rust_mode_rejects_offline_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SMOLAGENTS_USE_RUST_MCP", "1")
    monkeypatch.setenv("SMOLAGENTS_STRICT_RUST", "1")

    with patch.object(tool_bindings.httpx, "post", side_effect=httpx.ConnectError("offline")):
        out = tool_bindings.run_sandbox_command("git status")
    assert "tidak terjangkau" in out


def test_validate_syntax_with_mcp_execution_engine() -> None:
    if not tool_bindings._EXEC_ENGINE_BIN.is_file():
        pytest.skip("mcp-execution-engine belum di-build")
    ok_res = tool_bindings.validate_syntax("python", "def tambah(a: int, b: int) -> int:\n    return a + b\n")
    assert '"valid":true' in ok_res.replace(" ", "") or '"valid": true' in ok_res

    bad_res = tool_bindings.validate_syntax("python", "def rusak(:\n    pass\n")
    assert '"valid":false' in bad_res.replace(" ", "") or '"valid": false' in bad_res
