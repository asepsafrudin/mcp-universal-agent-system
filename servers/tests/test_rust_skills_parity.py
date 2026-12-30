"""Paritas server Rust `mcp-rust-hub` modul `skills` vs server Python.

Kontrak yang diuji (PRD 41 Fase 1, pilot Gelombang 1.1):
1. `tools/list` via stdio identik dengan baseline beku `baselines/skills.json`
   (nama, deskripsi, inputSchema) dan `serverInfo.name` sesuai manifest.
2. Alur tool CRUD + recall + registry loader menghasilkan payload JSON yang sama
   antara Rust dan Python pada database sementara masing-masing.
3. Transport HTTP Rust menyediakan `/health`, `/tools`, `/tools/call`, `/messages/`
   dengan bentuk respons kompatibel server Python dan menolak tool lintas domain.

Test di-skip bila binary `target/release/mcp-rust-hub` belum dibangun:
    cargo build -p mcp-rust-hub --release
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "skills.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 30.0


def _env(db_path: Path, registry_dir: Path) -> Dict[str, str]:
    env = dict(os.environ)
    env["SKILLS_DB_PATH"] = str(db_path)
    env["SKILLS_REGISTRY_DIR"] = str(registry_dir)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    return env


def _write_registry_fixture(root: Path) -> None:
    skill_dir = root / "sample-skill"
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        textwrap.dedent(
            """\
            ---
            name: sample-skill
            description: A test agent skill.
            metadata:
              version: "2"
            ---
            # Instructions
            Use the safe workflow.
            """
        ),
        encoding="utf-8",
    )
    (root / "legacy.yaml").write_text(
        textwrap.dedent(
            """\
            name: legacy-skill
            namespace: development
            category: operations
            description: Existing YAML registry format.
            prompt_template: Follow the existing YAML workflow.
            version: 1
            """
        ),
        encoding="utf-8",
    )


def _parse_result(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


def _strip_timestamps(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _strip_timestamps(item)
            for key, item in value.items()
            if key not in {"created_at", "updated_at"}
        }
    if isinstance(value, list):
        return [_strip_timestamps(item) for item in value]
    return value


async def _run_sequence(command: List[str], env: Dict[str, str]) -> Dict[str, Any]:
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            tools = [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema,
                }
                for tool in listed.tools
            ]

            async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                result = await asyncio.wait_for(
                    session.call_tool(name, arguments), CALL_TIMEOUT
                )
                return _strip_timestamps(_parse_result(result))

            results: Dict[str, Any] = {
                "server_name": init.serverInfo.name,
                "tools": sorted(tools, key=lambda item: item["name"]),
            }
            results["register"] = await call(
                "skill_register",
                {
                    "name": "demo-skill",
                    "description": "Deploy checklist for release",
                    "prompt_template": "Use the safe deployment workflow and review checklist.",
                    "namespace": "shared_test",
                    "category": "operations",
                    "triggers": ["deploy", "release"],
                    "tools_required": ["read_file"],
                    "examples": ["deploy build"],
                },
            )
            results["register_update"] = await call(
                "skill_register",
                {
                    "name": "demo-skill",
                    "description": "Deploy checklist for release v2",
                    "prompt_template": "Use the safe deployment workflow and review checklist.",
                    "namespace": "shared_test",
                    "category": "operations",
                    "triggers": ["deploy", "release"],
                    "version": 2,
                },
            )
            results["load"] = await call(
                "skill_load", {"name": "demo-skill", "namespace": "shared_test"}
            )
            results["list"] = await call("skill_list", {"namespace": "shared_test"})
            results["recall"] = await call(
                "skill_recall", {"query": "safe deployment release checklist", "limit": 5}
            )
            results["update"] = await call(
                "skill_update",
                {
                    "name": "demo-skill",
                    "namespace": "shared_test",
                    "updates": {"description": "Updated description", "triggers": ["deploy"]},
                },
            )
            results["load_after_update"] = await call(
                "skill_load", {"name": "demo-skill", "namespace": "shared_test"}
            )
            results["update_no_valid_fields"] = await call(
                "skill_update",
                {
                    "name": "demo-skill",
                    "namespace": "shared_test",
                    "updates": {"unknown_field": "x"},
                },
            )
            results["registry_preview"] = await call("skill_load_registry", {})
            results["registry_apply"] = await call("skill_load_registry", {"dry_run": False})
            results["registry_unchanged"] = await call("skill_load_registry", {})
            results["list_agent_skills"] = await call(
                "skill_list", {"namespace": "workspace_agent_skills"}
            )
            results["delete"] = await call(
                "skill_delete", {"name": "demo-skill", "namespace": "shared_test"}
            )
            results["load_deleted"] = await call(
                "skill_load", {"name": "demo-skill", "namespace": "shared_test"}
            )
            results["invalid_namespace"] = await call(
                "skill_register",
                {
                    "name": "bad-skill",
                    "description": "Bad namespace",
                    "prompt_template": "x",
                    "namespace": "default",
                },
            )
            results["missing_parameter"] = await call("skill_load", {})
            results["cross_domain"] = await call("read_file", {"path": "/etc/passwd"})
            return results


def test_skills_tools_list_matches_frozen_baseline():
    with tempfile.TemporaryDirectory(prefix="rust_skills_tools_") as tmp:
        tmp_path = Path(tmp)
        registry = tmp_path / "registry"
        registry.mkdir()
        env = _env(tmp_path / "skills.sqlite", registry)
        command = [str(BIN), "--module", "skills", "--transport", "stdio"]
        run = asyncio.run(_run_sequence(command, env))
        assert run["server_name"] == BASELINE["server_name"]
        assert run["tools"] == sorted(BASELINE["tools"], key=lambda item: item["name"])


def test_skills_tool_payloads_match_python_server():
    with tempfile.TemporaryDirectory(prefix="rust_skills_parity_") as tmp:
        tmp_path = Path(tmp)
        registry = tmp_path / "registry"
        _write_registry_fixture(registry)

        rust_env = _env(tmp_path / "rust.sqlite", registry)
        python_env = _env(tmp_path / "python.sqlite", registry)
        rust_command = [str(BIN), "--module", "skills", "--transport", "stdio"]
        python_command = [sys.executable, "-m", "servers.stdio_runner", "skills"]

        rust_run = asyncio.run(_run_sequence(rust_command, rust_env))
        python_run = asyncio.run(_run_sequence(python_command, python_env))

        assert rust_run == python_run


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


def test_skills_http_endpoints_parity_shape():
    with tempfile.TemporaryDirectory(prefix="rust_skills_http_") as tmp:
        tmp_path = Path(tmp)
        registry = tmp_path / "registry"
        registry.mkdir()
        port = _free_port()
        env = _env(tmp_path / "skills.sqlite", registry)
        proc = subprocess.Popen(
            [str(BIN), "--module", "skills", "--transport", "http", "--port", str(port)],
            cwd=str(ROOT),
            env=env,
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
            assert health.get("server") == "skills"
            assert health.get("tools_available") == 7
            assert set(health.get("tools", [])) == {tool["name"] for tool in BASELINE["tools"]}

            tools = _http_json(f"http://127.0.0.1:{port}/tools")
            assert tools["count"] == 7
            assert {item["name"] for item in tools["tools"]} == set(health["tools"])
            for definition in tools["tools"]:
                assert {"name", "description", "parameters", "returns", "examples", "idempotent"} <= set(
                    definition
                )

            register = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {
                    "tool": "skill_register",
                    "payload": {
                        "name": "http-skill",
                        "description": "HTTP skill",
                        "prompt_template": "Do HTTP things",
                        "namespace": "shared_test",
                    },
                },
            )
            assert register["success"] is True
            assert register["error"] is None
            assert register["error_code"] is None

            loaded = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {"tool": "skill_load", "payload": {"name": "http-skill", "namespace": "shared_test"}},
            )
            assert loaded["success"] is True
            assert loaded["data"]["skill"]["name"] == "http-skill"

            cross = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {"tool": "read_file", "payload": {}},
            )
            assert cross["success"] is False
            assert cross["error_code"] == "TOOL_NOT_FOUND"

            rpc = _http_json(
                f"http://127.0.0.1:{port}/messages/",
                {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            )
            assert len(rpc["result"]["tools"]) == 7

            registry_info = _http_json(f"http://127.0.0.1:{port}/registry")
            assert registry_info["registered_tools"] == 7
            assert "skill_register" in registry_info["tool_names"]

            stats = _http_json(f"http://127.0.0.1:{port}/stats?namespace=shared_test")
            assert stats["success"] is True
            assert stats["total"] == 1
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
