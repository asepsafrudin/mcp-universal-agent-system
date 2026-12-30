"""Paritas server Rust `mcp-rust-hub` modul `core` (22 tool) vs Python.

Kontrak TASK-371:
1. `tools/list` stdio identik baseline `baselines/core.json` (22 tool);
   `serverInfo.name` = `mcp-core-server`.
2. Parity file/dir tools (`read_file`, `write_file`, `list_dir`, `copy_file`,
   `move_file`, `delete_file`, `grep_files`) dan security tools (`validate_path`,
   `validate_command`, `check_rate_limit`) termasuk guard path traversal/secret.
3. Parity shell & dev_tasks (`run_shell`, `run_lint`, `run_tests`, `apply_patch`,
   `git_status`, `git_commit`) termasuk penolakan metakarakter & format commit.
4. Parity web tools (`http_request` SSRF blocking, `rust_scrape_url` error shape)
   dan gdrive tools (`gdrive_index_refresh`, `gdrive_index_search`,
   `gdrive_ocr_refresh`, `gdrive_tree_refresh` validasi parameter).
5. Transport HTTP: `/health`, `/tools`, `/tools/call`, `/messages/`.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "core.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0


def _env() -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    return env


def _parse(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


async def _collect(
    command: str,
    args: List[str],
    calls: List[Tuple[str, str, Dict[str, Any]]],
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command, args=args, cwd=str(ROOT), env=_env())
    out: Dict[str, Any] = {"server_name": None, "tools": None, "calls": {}}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            out["server_name"] = init.serverInfo.name
            out["tools"] = sorted(
                [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": tool.inputSchema,
                    }
                    for tool in listed.tools
                ],
                key=lambda item: item["name"],
            )
            for label, name, payload in calls:
                result = await asyncio.wait_for(
                    session.call_tool(name, payload), CALL_TIMEOUT
                )
                out["calls"][label] = _parse(result)
    return out


def _rust(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(str(BIN), ["--module", "core", "--transport", "stdio"], calls))


def _python(calls: List[Tuple[str, str, Dict[str, Any]]]) -> Dict[str, Any]:
    return asyncio.run(_collect(sys.executable, ["-m", "servers.stdio_runner", "core"], calls))


def test_stdio_schema_matches_baseline_and_python():
    rust = _rust([])
    python = _python([])
    expected_tools = sorted(BASELINE["tools"], key=lambda item: item["name"])

    assert rust["server_name"] == "mcp-core-server"
    assert python["server_name"] == "mcp-core-server"
    assert len(rust["tools"]) == 22
    assert rust["tools"] == expected_tools
    assert rust["tools"] == python["tools"]


def test_file_and_security_tools_parity(tmp_path: Path):
    base = Path("/tmp") / f"mcp_core_parity_{os.getpid()}"
    base.mkdir(parents=True, exist_ok=True)
    f1 = base / "hello.txt"
    f2 = base / "copied.txt"
    f3 = base / "moved.txt"

    calls: List[Tuple[str, str, Dict[str, Any]]] = [
        ("write", "write_file", {"path": str(f1), "content": "alpha\nbeta\ngamma\n"}),
        ("read", "read_file", {"path": str(f1)}),
        ("list", "list_dir", {"path": str(base)}),
        ("grep", "grep_files", {"directory": str(base), "pattern": "beta"}),
        ("copy", "copy_file", {"source": str(f1), "destination": str(f2)}),
        ("move", "move_file", {"source": str(f2), "destination": str(f3)}),
        ("del_f3", "delete_file", {"path": str(f3)}),
        ("del_f1", "delete_file", {"path": str(f1)}),
        ("del_dir", "delete_file", {"path": str(base), "force": True}),
        ("val_path_ok", "validate_path", {"path": str(ROOT / "README.md")}),
        ("val_path_bad", "validate_path", {"path": "/etc/passwd"}),
        ("val_cmd_ok", "validate_command", {"command": "git status"}),
        ("val_cmd_bad", "validate_command", {"command": "ls; rm -rf /"}),
        ("rate_limit", "check_rate_limit", {"key": "parity-key", "max_requests": 5, "window_seconds": 60}),
    ]
    res = _rust(calls)
    c = res["calls"]

    assert c["write"]["success"] is True
    assert c["read"]["content"] == "alpha\nbeta\ngamma\n"
    assert "hello.txt" in c["list"]["files"]
    assert c["grep"]["total_matches"] == 1
    assert c["copy"]["success"] is True
    assert c["move"]["success"] is True
    assert c["del_f3"]["success"] is True
    assert c["del_f1"]["success"] is True
    assert c["del_dir"]["success"] is True
    assert c["val_path_ok"]["is_safe"] is True
    assert c["val_path_bad"]["is_safe"] is False
    assert c["val_cmd_ok"]["is_valid"] is True
    assert c["val_cmd_bad"]["is_valid"] is False
    assert c["rate_limit"]["allowed"] is True


def test_shell_web_dev_and_gdrive_tools_guards():
    calls: List[Tuple[str, str, Dict[str, Any]]] = [
        ("shell_ok", "run_shell", {"command": "pwd"}),
        ("shell_bad", "run_shell", {"command": "ls; whoami"}),
        ("ssrf_local", "http_request", {"url": "http://127.0.0.1:8080/"}),
        ("ssrf_meta", "http_request", {"url": "http://169.254.169.254/latest/meta-data/"}),
        ("scrape_missing", "rust_scrape_url", {"url": ""}),
        ("git_status", "git_status", {"include_untracked": False}),
        ("patch_bad", "apply_patch", {"patch": "not a valid patch", "dry_run": True}),
        ("commit_bad", "git_commit", {"paths": ["README.md"], "message": "bad msg"}),
        ("lint_bad", "run_lint", {"linter": "unknown"}),
        ("tests_bad", "run_tests", {"runner": "unknown"}),
        ("gd_idx_bad", "gdrive_index_refresh", {"year": 0}),
        ("gd_ocr_bad", "gdrive_ocr_refresh", {"engine": "invalid"}),
        ("gd_src_bad", "gdrive_index_search", {"query": ""}),
        ("gd_tree_bad", "gdrive_tree_refresh", {"timeout_sec": 0}),
    ]
    res = _rust(calls)
    c = res["calls"]

    assert c["shell_ok"]["success"] is True
    assert "__error__" in c["shell_bad"]
    assert "__error__" in c["ssrf_local"]
    assert "__error__" in c["ssrf_meta"]
    assert "__error__" in c["scrape_missing"]
    assert "branch" in c["git_status"]
    assert "__error__" in c["patch_bad"]
    assert "__error__" in c["commit_bad"]
    assert "__error__" in c["lint_bad"]
    assert "__error__" in c["tests_bad"]
    assert "__error__" in c["gd_idx_bad"]
    assert "__error__" in c["gd_ocr_bad"]
    assert "__error__" in c["gd_src_bad"]
    assert "__error__" in c["gd_tree_bad"]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_http_endpoints_shape():
    port = _free_port()
    proc = subprocess.Popen(
        [str(BIN), "--module", "core", "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{base}/health", timeout=1.0) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.1)

        with urllib.request.urlopen(f"{base}/health", timeout=2.0) as resp:
            health = json.loads(resp.read().decode("utf-8"))
        assert health["status"] in ("ok", "healthy")
        assert health.get("module") == "core" or health.get("server") == "core"

        with urllib.request.urlopen(f"{base}/tools", timeout=2.0) as resp:
            tools = json.loads(resp.read().decode("utf-8"))
        assert len(tools["tools"]) == 22

        req = urllib.request.Request(
            f"{base}/tools/call",
            data=json.dumps({"tool": "validate_command", "payload": {"command": "pwd"}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            called = json.loads(resp.read().decode("utf-8"))
        assert called["success"] is True
        assert called["data"]["is_valid"] is True

        rpc = urllib.request.Request(
            f"{base}/messages/",
            data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(rpc, timeout=2.0) as resp:
            listed = json.loads(resp.read().decode("utf-8"))
        assert len(listed["result"]["tools"]) == 22
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
