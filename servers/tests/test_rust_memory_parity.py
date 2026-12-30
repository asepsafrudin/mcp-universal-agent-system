"""Paritas server Rust `mcp-rust-hub` modul `memory` (12 tool) vs Python.

Cakupan (PRD 41 Fase 1, Gelombang 1.3):
1. `tools/list` stdio identik baseline `baselines/memory.json`.
2. Alur SQLite MemForge v2 (save/update/search/list/quantize/evaluate/delete,
   redaksi/encoding tag+metadata, LIKE escape, otorisasi namespace/principal)
   menghasilkan payload identik Python↔Rust pada database sementara.
3. Tool PostgreSQL read-only (`db_list_tables`, `db_describe_table`, `db_select`,
   `ltm_stats`, `ltm_search` via embedding palsu) identik dan tetap menolak
   kolom sensitif/PII, wildcard, tabel `member_profiles`, serta filter wajib.
4. Transport HTTP `/health`, `/tools`, `/tools/call`, `/stats` kompatibel.

Test di-skip bila binary belum dibangun:
    cargo build -p mcp-rust-hub --release
Test PostgreSQL di-skip bila `MCP_MEMORY_POSTGRES_ENABLED` tidak aktif/DSN absen.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"
BASELINE = json.loads(
    (Path(__file__).resolve().parent / "baselines" / "memory.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0

V2_SCHEMA = """
CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    namespace TEXT NOT NULL,
    content TEXT NOT NULL,
    summary TEXT,
    category TEXT NOT NULL DEFAULT 'general',
    tags TEXT DEFAULT '[]',
    importance INTEGER NOT NULL DEFAULT 5,
    access_count INTEGER NOT NULL DEFAULT 0,
    quant_level TEXT NOT NULL DEFAULT 'raw',
    memory_type TEXT NOT NULL DEFAULT 'semantic',
    validation_status TEXT NOT NULL DEFAULT 'pending',
    source_task_id TEXT,
    is_archived INTEGER NOT NULL DEFAULT 0,
    source TEXT,
    project TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    expires_at TEXT
)
"""
FTS_SCHEMA = """
CREATE VIRTUAL TABLE memory_fts USING fts5(
    memory_id UNINDEXED, namespace UNINDEXED, content, summary, category, tags,
    tokenize='trigram'
)
"""


def _create_db(path: Path) -> None:
    with sqlite3.connect(path) as conn:
        conn.execute(V2_SCHEMA)
        conn.execute(FTS_SCHEMA)


def _env(db_path: Path) -> Dict[str, str]:
    env = dict(os.environ)
    env["MEMORY_DB_PATH"] = str(db_path)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["MEMORY_ALLOW_LEGACY_NAMESPACE"] = "0"
    env["MEMORY_REQUIRE_PRINCIPAL"] = "0"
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
            if key in {"created_at", "updated_at"}:
                continue
            normalized[key] = _normalize(item)
        for list_key in ("results", "memories"):
            items = normalized.get(list_key)
            if isinstance(items, list) and all(isinstance(entry, dict) for entry in items):
                normalized[list_key] = sorted(
                    items, key=lambda entry: str(entry.get("id") or entry.get("key") or "")
                )
        return normalized
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


async def _run_memory_sequence(
    command: List[str], env: Dict[str, str]
) -> Dict[str, Any]:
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
                result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                return _normalize(_parse_result(result))

            results: Dict[str, Any] = {
                "server_name": init.serverInfo.name,
                "tools": sorted(tools, key=lambda item: item["name"]),
            }
            saved = await call(
                "memory_save",
                {
                    "key": "decision-1",
                    "content": "Use the modular stdio runner",
                    "namespace": "shared_tech",
                    "metadata": {"source": "test", "priority": 2},
                    "tags": ["mcp", "architecture"],
                    "importance": 8,
                    "category": "decision",
                    "summary": "pick modular",
                    "project": "mcp",
                    "source": "unit",
                    "expires_at": "2099-01-01T00:00:00+00:00",
                },
            )
            results["save_created"] = saved
            results["save_updated"] = await call(
                "memory_save",
                {
                    "key": "decision-1",
                    "content": "Keep the modular stdio runner",
                    "namespace": "shared_tech",
                    "metadata": {"source": "updated"},
                    "tags": ["mcp"],
                    "importance": 9,
                },
            )
            results["save_handshake"] = await call(
                "memory_save",
                {
                    "key": "two",
                    "content": "copilot modular handshake",
                    "namespace": "shared_tech",
                    "importance": 7,
                },
            )
            results["save_other_ns"] = await call(
                "memory_save",
                {
                    "key": "two",
                    "content": "copilot modular handshake",
                    "namespace": "shared_general",
                },
            )
            results["save_percent"] = await call(
                "memory_save",
                {
                    "key": "percent",
                    "content": "literal 100% complete",
                    "namespace": "shared_tech",
                },
            )
            results["save_underscore"] = await call(
                "memory_save",
                {
                    "key": "underscore",
                    "content": "literal 100x complete",
                    "namespace": "shared_tech",
                },
            )
            results["save_alias"] = await call(
                "memory_save",
                {
                    "key": "alias",
                    "content": "legacy alias write",
                    "namespace": "bot:satria:memory",
                },
            )
            results["search_modular"] = await call(
                "memory_search",
                {"query": "modular", "namespace": "shared_tech", "limit": 10},
            )
            results["search_percent"] = await call(
                "memory_search",
                {"query": "100%", "namespace": "shared_tech"},
            )
            results["search_legacy_read"] = await call(
                "memory_search",
                {"query": "legacy", "namespace": "mcp_unified"},
            )
            results["list"] = await call(
                "memory_list", {"namespace": "shared_tech", "limit": 10}
            )
            memory_id = (
                saved.get("id")
                if isinstance(saved, dict)
                else None
            )
            results["quantize"] = await call(
                "memory_quantize",
                {
                    "memory_id": memory_id,
                    "namespace": "shared_tech",
                    "level": "summary",
                },
            )
            results["quantize_missing"] = await call(
                "memory_quantize",
                {
                    "memory_id": memory_id,
                    "namespace": "shared_general",
                    "level": "summary",
                },
            )
            results["evaluate"] = await call(
                "memory_evaluate",
                {
                    "memory_id": memory_id,
                    "namespace": "shared_tech",
                    "status": "verified",
                },
            )
            results["evaluate_missing"] = await call(
                "memory_evaluate",
                {
                    "memory_id": memory_id,
                    "namespace": "shared_general",
                    "status": "verified",
                },
            )
            results["delete_wrong_ns"] = await call(
                "memory_delete", {"key": "decision-1", "namespace": "shared_general"}
            )
            results["delete"] = await call(
                "memory_delete", {"key": "decision-1", "namespace": "shared_tech"}
            )
            results["list_after_delete"] = await call(
                "memory_list", {"namespace": "shared_tech", "limit": 10}
            )
            results["invalid_namespace"] = await call(
                "memory_save",
                {"key": "x", "content": "y", "namespace": "default"},
            )
            results["legacy_write"] = await call(
                "memory_save",
                {"key": "x", "content": "y", "namespace": "mcp_unified"},
            )
            results["principal_mismatch"] = await call(
                "memory_save",
                {
                    "key": "x",
                    "content": "y",
                    "namespace": "puu:a:b",
                    "principal": "puu:c:d",
                },
            )
            results["manual_embedding"] = await call(
                "memory_save",
                {
                    "key": "x",
                    "content": "y",
                    "namespace": "shared_tech",
                    "embedding": [0.1, 0.2],
                },
            )
            results["strategy_semantic"] = await call(
                "memory_search",
                {"query": "x", "namespace": "shared_tech", "strategy": "semantic"},
            )
            results["missing_save"] = await call("memory_save", {})
            results["missing_list"] = await call("memory_list", {})
            results["cross_domain"] = await call("read_file", {"path": "/etc/passwd"})
            return results


def test_memory_tools_list_matches_frozen_baseline():
    with tempfile.TemporaryDirectory(prefix="rust_memory_tools_") as tmp:
        db_path = Path(tmp) / "memory_v2.db"
        _create_db(db_path)
        command = [str(BIN), "--module", "memory", "--transport", "stdio"]
        run = asyncio.run(_run_memory_sequence(command, _env(db_path)))
        assert run["server_name"] == BASELINE["server_name"]
        assert run["tools"] == sorted(BASELINE["tools"], key=lambda item: item["name"])


def test_memory_sqlite_tool_payloads_match_python_server():
    with tempfile.TemporaryDirectory(prefix="rust_memory_parity_") as tmp:
        tmp_path = Path(tmp)
        rust_db = tmp_path / "rust.sqlite"
        python_db = tmp_path / "python.sqlite"
        _create_db(rust_db)
        _create_db(python_db)

        rust_command = [str(BIN), "--module", "memory", "--transport", "stdio"]
        python_command = [sys.executable, "-m", "servers.stdio_runner", "memory"]

        rust_run = asyncio.run(_run_memory_sequence(rust_command, _env(rust_db)))
        python_run = asyncio.run(_run_memory_sequence(python_command, _env(python_db)))

        assert rust_run == python_run


class _FakeEmbeddingHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        if self.path == "/api/embeddings":
            payload = {"embedding": [0.25] * 384}
        elif self.path == "/api/embed":
            texts = body.get("input") or []
            payload = {"embeddings": [[0.25] * 384 for _ in texts]}
        else:
            self.send_response(404)
            self.end_headers()
            return
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *args):
        return


def _postgres_available() -> bool:
    try:
        import sys as _sys

        _sys.path.insert(0, str(ROOT))
        from scripts.load_env import load_env

        load_env(verbose=False)
        return bool(
            os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
        ) and os.getenv("MCP_MEMORY_POSTGRES_ENABLED", "").lower() in {"1", "true", "yes"}
    except Exception:  # noqa: BLE001
        return False


async def _run_postgres_sequence(
    command: List[str], env: Dict[str, str]
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

            async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                return _parse_result(result)

            return {
                "db_list_tables": await call("db_list_tables", {}),
                "db_describe_memories": await call(
                    "db_describe_table", {"table": "memories"}
                ),
                "db_describe_ref_pulau": await call(
                    "db_describe_table", {"table": "ref_pulau"}
                ),
                "db_describe_member": await call(
                    "db_describe_table", {"table": "member_profiles"}
                ),
                "db_select_ref_pulau": await call(
                    "db_select",
                    {"table": "ref_pulau", "columns": ["id", "nama_pulau"], "limit": 2},
                ),
                "db_select_memories": await call(
                    "db_select",
                    {
                        "table": "memories",
                        "columns": ["namespace", "key", "memory_type"],
                        "filters": {"namespace": "shared_tech"},
                        "limit": 3,
                    },
                ),
                "db_select_embedding": await call(
                    "db_select",
                    {
                        "table": "memories",
                        "columns": ["embedding"],
                        "filters": {"namespace": "shared_tech"},
                        "limit": 1,
                    },
                ),
                "db_select_duplicate": await call(
                    "db_select",
                    {
                        "table": "memories",
                        "columns": ["key", "key"],
                        "filters": {"namespace": "shared_tech"},
                        "limit": 1,
                    },
                ),
                "db_select_no_filter": await call(
                    "db_select",
                    {"table": "memories", "columns": ["key"], "limit": 1},
                ),
                "db_select_not_allowed_ns": await call(
                    "db_select",
                    {
                        "table": "memories",
                        "columns": ["key"],
                        "filters": {"namespace": "shared_docs_platform"},
                        "limit": 1,
                    },
                ),
                "db_select_missing_table": await call(
                    "db_select",
                    {
                        "table": "satria_private_correspondence",
                        "columns": ["id"],
                        "limit": 1,
                    },
                ),
                "db_select_wildcard": await call(
                    "db_select",
                    {
                        "table": "ref_pulau",
                        "columns": ["*"],
                        "limit": 1,
                    },
                ),
                "db_select_bad_limit": await call(
                    "db_select",
                    {
                        "table": "ref_pulau",
                        "columns": ["id"],
                        "limit": 0,
                    },
                ),
                "db_describe_not_string": await call("db_describe_table", {"table": 123}),
                "ltm_stats": await call("ltm_stats", {}),
                "ltm_search": await call("ltm_search", {"query": "modular memory", "limit": 3}),
                "ltm_search_bad_query": await call("ltm_search", {"query": "  "}),
                "ltm_search_bad_limit": await call("ltm_search", {"query": "x", "limit": 0}),
                "ltm_save_bad_content": await call("ltm_save", {"content": ""}),
                "ltm_save_bad_importance": await call(
                    "ltm_save", {"content": "x", "importance": 2}
                ),
                "ltm_save_bad_type": await call(
                    "ltm_save", {"content": "x", "memory_type": "other"}
                ),
            }


@pytest.mark.skipif(not _postgres_available(), reason="PostgreSQL MCP access tidak aktif")
def test_memory_postgres_readonly_parity():
    server = HTTPServer(("127.0.0.1", 0), _FakeEmbeddingHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        endpoint = f"http://127.0.0.1:{server.server_port}"
        with tempfile.TemporaryDirectory(prefix="rust_memory_pg_") as tmp:
            tmp_path = Path(tmp)
            rust_db = tmp_path / "rust.sqlite"
            python_db = tmp_path / "python.sqlite"
            _create_db(rust_db)
            _create_db(python_db)

            def env_for(db_path: Path) -> Dict[str, str]:
                env = _env(db_path)
                env.pop("MCP_MEMORY_POSTGRES_ENABLED", None)
                env["OLLAMA_URL"] = endpoint
                return env

            rust_command = [str(BIN), "--module", "memory", "--transport", "stdio"]
            python_command = [sys.executable, "-m", "servers.stdio_runner", "memory"]

            rust_run = asyncio.run(
                _run_postgres_sequence(rust_command, env_for(rust_db))
            )
            python_run = asyncio.run(
                _run_postgres_sequence(python_command, env_for(python_db))
            )

            assert rust_run == python_run
            assert rust_run["ltm_stats"]["total_memories"] >= 0
    finally:
        server.shutdown()
        server.server_close()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(url: str, payload: Dict[str, Any] | None = None, headers: Dict[str, str] | None = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request_headers = {"Content-Type": "application/json"} if data else {}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(
        url,
        data=data,
        headers=request_headers,
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def test_memory_http_endpoints_shape():
    with tempfile.TemporaryDirectory(prefix="rust_memory_http_") as tmp:
        tmp_path = Path(tmp)
        db_path = tmp_path / "memory.sqlite"
        _create_db(db_path)
        port = _free_port()
        proc = subprocess.Popen(
            [str(BIN), "--module", "memory", "--transport", "http", "--port", str(port)],
            cwd=str(ROOT),
            env=_env(db_path),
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
            assert health.get("server") == "memory"
            assert health.get("tools_available") == 12
            assert set(health.get("tools", [])) == {tool["name"] for tool in BASELINE["tools"]}

            tools = _http_json(f"http://127.0.0.1:{port}/tools")
            assert tools["count"] == 12
            for definition in tools["tools"]:
                assert {
                    "name",
                    "description",
                    "parameters",
                    "returns",
                    "examples",
                    "idempotent",
                } <= set(definition)

            saved = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {
                    "tool": "memory_save",
                    "payload": {
                        "key": "http-key",
                        "content": "HTTP memory",
                        "namespace": "shared_tech",
                    },
                },
            )
            assert saved["success"] is True
            assert saved["data"]["action"] == "created"

            stats = _http_json(f"http://127.0.0.1:{port}/stats?namespace=shared_tech")
            assert stats["success"] is True
            assert stats["total"] == 1

            cross = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {"tool": "read_file", "payload": {}},
            )
            assert cross["success"] is False
            assert cross["error_code"] == "TOOL_NOT_FOUND"
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
