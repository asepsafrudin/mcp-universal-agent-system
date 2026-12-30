"""Paritas server Rust `mcp-rust-hub` modul `fs` (octofs 8 tool) vs Python.

Kontrak (TASK-367 / Proposal 42 Fase B):
1. `tools/list` stdio identik baseline `baselines/fs.json`; `serverInfo.name` = `mcp-fs-server`.
2. Payload 8 tool (tree/read/write/edit/patch/search/find/git) identik dengan golden
   Python `servers/fs/engine.py` pada direktori sementara terpisah.
3. Keamanan: sandbox path (di luar allowed, prefix sibling `allowed-evil`, `..`,
   symlink escape), mode `--read-only`/`FS_MCP_READ_ONLY`, audit JSONL.
4. Transport HTTP: `/health`, `/tools`, `/tools/call`, `/messages/` kompatibel.

Test di-skip bila binary `target/release/mcp-rust-hub` belum dibangun:
    cargo build -p mcp-rust-hub --release
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "fs.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 30.0


def _env(allowed: Path, mcp_root: Path, extra: Dict[str, str] | None = None) -> Dict[str, str]:
    env = dict(os.environ)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["MCP_ROOT"] = str(mcp_root)
    env["ALLOWED_DIRECTORIES"] = json.dumps([str(allowed)])
    env["FS_MCP_READ_ONLY"] = "0"
    env["FS_MODULE_READ_ONLY"] = "0"
    # Isolasi: matikan hook Hindsight agar field `hindsight` deterministik (`disabled`).
    # String kosong menutup fallback `config/env/.env.*` di envcfg.
    env["FS_MCP_HINDSIGHT_URL"] = ""
    env["FS_MCP_HINDSIGHT_ENABLED"] = "0"
    if extra:
        env.update(extra)
    return env


def _parse(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


def _normalize(value: Any, root: Path) -> Any:
    if isinstance(value, dict):
        return {key: _normalize(item, root) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item, root) for item in value]
    if isinstance(value, str):
        return value.replace(str(root), "<ROOT>")
    return value


def _prepare_workspace(base: Path) -> Path:
    base.mkdir(parents=True, exist_ok=True)
    (base / "a.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
    (base / "dup.txt").write_text("x x\n", encoding="utf-8")
    (base / "src").mkdir(exist_ok=True)
    (base / "src" / "app.py").write_text("def foo():\n    return 1\n", encoding="utf-8")
    (base / "sub").mkdir(exist_ok=True)
    (base / "sub" / "note.md").write_text("hello foo\n", encoding="utf-8")
    (base / ".hidden").write_text("h\n", encoding="utf-8")
    return base


async def _rust_sequence(
    workdir: Path, mcp_root: Path, extra_env: Dict[str, str] | None = None
) -> Dict[str, Any]:
    env = _env(workdir, mcp_root, extra_env)
    params = StdioServerParameters(
        command=str(BIN), args=["--module", "fs", "--transport", "stdio"], cwd=str(ROOT), env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            tools = sorted(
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

            async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                return _normalize(_parse(result), workdir)

            out: Dict[str, Any] = {
                "server_name": init.serverInfo.name,
                "tools": tools,
            }
            root = str(workdir)
            out["tree"] = await call("octofs_tree", {"path": ".", "root": root, "max_depth": 3})
            out["read"] = await call(
                "octofs_read", {"path": "a.txt", "root": root, "start_line": 1, "end_line": 2}
            )
            out["write"] = await call(
                "octofs_write", {"path": "new/created.txt", "content": "hi\n", "root": root}
            )
            out["edit"] = await call(
                "octofs_edit",
                {"path": "a.txt", "old_text": "beta", "new_text": "BETA", "root": root},
            )
            out["patch"] = await call(
                "octofs_patch",
                {"path": "a.txt", "patch": "@@ -2,1 +2,1 @@\n-BETA\n+BETA2\n", "root": root},
            )
            out["search"] = await call(
                "octofs_search",
                {"pattern": "foo", "path": root, "root": root, "glob": "*.py"},
            )
            out["find"] = await call(
                "octofs_find", {"pattern": "*.txt", "path": root, "root": root}
            )
            out["read_missing"] = await call("octofs_read", {"path": "nope.txt", "root": root})
            out["edit_ambiguous"] = await call(
                "octofs_edit",
                {"path": "dup.txt", "old_text": "x", "new_text": "y", "root": root},
            )
            out["patch_mismatch"] = await call(
                "octofs_patch",
                {"path": "a.txt", "patch": "@@ -2,1 +2,1 @@\n-WRONG\n+RIGHT\n", "root": root},
            )
            out["git"] = await call(
                "octofs_git", {"root": root, "subcommand": "status"}
            )
            return out


@contextmanager
def _python_settings(workdir: Path, mcp_root: Path):
    from shared import config as shared_config

    previous = shared_config._settings
    shared_config._settings = shared_config.Settings(
        allowed_directories=[str(workdir)],
        mcp_root=mcp_root,
    )
    try:
        yield
    finally:
        shared_config._settings = previous


def _python_sequence(workdir: Path, mcp_root: Path) -> Dict[str, Any]:
    from servers.fs import engine

    with _python_settings(workdir, mcp_root):
        root = str(workdir)
        out: Dict[str, Any] = {}
        out["tree"] = _normalize(engine.tree(".", root=root, max_depth=3), workdir)
        out["read"] = _normalize(
            engine.read("a.txt", root=root, start_line=1, end_line=2), workdir
        )
        out["write"] = _normalize(
            engine.write("new/created.txt", "hi\n", root=root), workdir
        )
        out["edit"] = _normalize(
            engine.edit("a.txt", "beta", "BETA", root=root), workdir
        )
        out["patch"] = _normalize(
            engine.patch("a.txt", "@@ -2,1 +2,1 @@\n-BETA\n+BETA2\n", root=root), workdir
        )
        out["search"] = _normalize(
            engine.search("foo", path=root, root=root, glob="*.py"), workdir
        )
        out["find"] = _normalize(engine.find("*.txt", path=root, root=root), workdir)
        out["git_status_only"] = True
        return out


def _git_init(path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True
    )
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test"], check=True)


def _git_commit(path: Path) -> None:
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "init"], check=True)


def _error_of(result: Dict[str, Any]) -> str:
    assert result.get("status") == "error", result
    return str(result.get("error"))


def test_tools_list_stdio_identik_baseline_dan_parity_engine(tmp_path):
    rust_dir = _prepare_workspace(tmp_path / "rust-work")
    py_dir = _prepare_workspace(tmp_path / "py-work")
    _git_init(rust_dir)
    _git_init(py_dir)
    _git_commit(rust_dir)
    _git_commit(py_dir)

    rust = asyncio.run(_rust_sequence(rust_dir, tmp_path / "rust-mcp-root"))
    py = _python_sequence(py_dir, tmp_path / "py-mcp-root")

    assert rust["server_name"] == "mcp-fs-server"
    assert rust["tools"] == sorted(BASELINE["tools"], key=lambda item: item["name"])

    for key in ("tree", "read", "write", "search", "find"):
        assert rust[key] == py[key], f"parity {key} berbeda:\nrust={rust[key]}\npy={py[key]}"

    # `octofs_edit`/`octofs_patch` menambah field aditif `hindsight` (Gate 0 D4).
    for key in ("edit", "patch"):
        payload = dict(rust[key])
        assert payload.pop("hindsight") == {"status": "disabled"}, rust[key]
        assert payload == py[key], f"parity {key} berbeda:\nrust={payload}\npy={py[key]}"

    assert rust["git"]["status"] == "ok"
    assert rust["git"]["command"] == "git status --short --branch"
    assert rust["git"]["output"].startswith("##")

    assert rust["read_missing"]["status"] == "error"
    assert "Not a file" in _error_of(rust["read_missing"])
    assert "matched 2 times" in _error_of(rust["edit_ambiguous"])
    assert "Context mismatch" in _error_of(rust["patch_mismatch"])


def test_read_only_menolak_semua_mutasi(tmp_path):
    workdir = _prepare_workspace(tmp_path / "ro-work")
    original = (workdir / "a.txt").read_text(encoding="utf-8")

    result = asyncio.run(
        _rust_sequence(workdir, tmp_path / "ro-root", {"FS_MCP_READ_ONLY": "true"})
    )

    for key in ("write", "edit", "patch"):
        assert result[key]["status"] == "error", result[key]
        assert result[key]["error"] == "Server is in read-only mode"

    assert (workdir / "a.txt").read_text(encoding="utf-8") == original
    assert not (workdir / "new" / "created.txt").exists()
    assert result["tree"]["status"] == "ok"
    assert result["read"]["status"] == "ok"


def test_sandbox_menolak_path_di_luar_dan_symlink(tmp_path):
    workdir = _prepare_workspace(tmp_path / "sb-work")
    sibling = tmp_path / "sb-work-evil"
    sibling.mkdir()
    (sibling / "secret.txt").write_text("SECRET", encoding="utf-8")
    link = workdir / "escape-link"
    link.symlink_to("/etc/hostname")

    env = _env(workdir, tmp_path / "sb-root")

    async def probe() -> Dict[str, Any]:
        params = StdioServerParameters(
            command=str(BIN), args=["--module", "fs", "--transport", "stdio"], cwd=str(ROOT), env=env
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                    res = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                    return _parse(res)

                return {
                    "outside": await call("octofs_read", {"path": "/etc/hostname"}),
                    "sibling": await call("octofs_read", {"path": str(sibling / "secret.txt")}),
                    "traversal": await call(
                        "octofs_read", {"path": f"{workdir}/../sb-work-evil/secret.txt"}
                    ),
                    "symlink": await call("octofs_read", {"path": str(link)}),
                    "tree": await call("octofs_tree", {"path": str(workdir)}),
                }

    out = asyncio.run(probe())
    assert "Access to path not allowed" in _error_of(out["outside"])
    assert "Access to path not allowed" in _error_of(out["sibling"])
    assert "Path traversal not allowed" in _error_of(out["traversal"])
    assert "Access to path not allowed" in _error_of(out["symlink"])

    entries = {entry["path"]: entry["type"] for entry in out["tree"]["entries"]}
    assert entries.get("escape-link") == "symlink"


def test_audit_log_mutasi_jsonl(tmp_path):
    workdir = _prepare_workspace(tmp_path / "audit-work")
    mcp_root = tmp_path / "audit-root"

    asyncio.run(_rust_sequence(workdir, mcp_root))

    log_path = mcp_root / "logs" / "audit.log"
    assert log_path.is_file()
    entries: List[Dict[str, Any]] = [
        json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line
    ]
    by_action = {entry["action"]: entry for entry in entries if entry["result"] == "success"}
    for action in ("octofs_write", "octofs_edit", "octofs_patch"):
        assert action in by_action, by_action.keys()
        entry = by_action[action]
        assert len(entry["id"]) == 8
        assert entry["result"] == "success"
        assert entry["metadata"]["root"]

    edit_entry = by_action["octofs_edit"]
    assert edit_entry["resource"] == "a.txt"
    assert edit_entry["metadata"]["replacements"] == 1
    assert edit_entry["timestamp"].endswith("Z")
    assert any(
        entry["action"] == "octofs_edit"
        and entry["result"] == "error"
        and entry["metadata"].get("error")
        for entry in entries
    ), "kegagalan edit (ambiguitas) harus tercatat di audit"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(url: str, payload: Dict[str, Any] | None = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def test_http_endpoints_shape(tmp_path):
    workdir = _prepare_workspace(tmp_path / "http-work")
    port = _free_port()
    proc = subprocess.Popen(
        [str(BIN), "--module", "fs", "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=_env(workdir, tmp_path / "http-root"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        health: Dict[str, Any] = {}
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                health = _http_json(f"http://127.0.0.1:{port}/health")
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)
        assert health.get("status") == "ok"
        assert health.get("server") == "fs"
        assert health.get("tools_available") == 8

        tools = _http_json(f"http://127.0.0.1:{port}/tools")
        assert tools["count"] == 8
        assert {tool["name"] for tool in tools["tools"]} == {
            "octofs_tree",
            "octofs_read",
            "octofs_write",
            "octofs_edit",
            "octofs_patch",
            "octofs_search",
            "octofs_find",
            "octofs_git",
        }

        called = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {"tool": "octofs_tree", "payload": {"path": str(workdir)}},
        )
        assert called["success"] is True
        assert called["data"]["status"] == "ok"

        cross = _http_json(
            f"http://127.0.0.1:{port}/tools/call",
            {"tool": "read_file", "payload": {}},
        )
        assert cross["success"] is False
        assert cross["error_code"] == "TOOL_NOT_FOUND"

        messages = _http_json(
            f"http://127.0.0.1:{port}/messages/",
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert len(messages["result"]["tools"]) == 8
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
