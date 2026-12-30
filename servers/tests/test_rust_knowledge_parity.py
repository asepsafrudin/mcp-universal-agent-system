"""Paritas server Rust `mcp-rust-hub` modul `knowledge` vs server Python.

Kontrak yang diuji (PRD 41 Fase 1, Gelombang 1.2):
1. `tools/list` via stdio identik dengan baseline beku `baselines/knowledge.json`.
2. Alur tool (index, stats, search keyword/hybrid degraded, path collision,
   validasi namespace/root, reindex, forget) menghasilkan payload sama antara
   Rust dan Python pada database sementara masing-masing, termasuk redaksi
   secret dan eksklusi artefak build.
3. Transport HTTP Rust menyediakan `/health`, `/tools`, `/tools/call`.

Test di-skip bila binary belum dibangun:
    cargo build -p mcp-rust-hub --release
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
    (Path(__file__).resolve().parent / "baselines" / "knowledge.json").read_text(encoding="utf-8")
)

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

CALL_TIMEOUT = 60.0


def _env(db_path: Path) -> Dict[str, str]:
    env = dict(os.environ)
    env["KNOWLEDGE_DB_PATH"] = str(db_path)
    env["MCP_WORKSPACE_ROOT"] = str(ROOT)
    env["OLLAMA_ENDPOINT"] = "http://127.0.0.1:9"
    env["OLLAMA_EMBED_TIMEOUT"] = "0.2"
    return env


def _write_corpus(root: Path) -> None:
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    long_paragraph = " ".join(f"kalimat panjang nomor {index} tentang anggaran pendidikan." for index in range(60))
    (docs / "anggaran.md").write_text(
        "# Kebijakan Anggaran\n\n"
        + long_paragraph
        + "\n\n"
        + "paragraf kedua membahas pengawasan sekolah dan madrasah.\n\n"
        + "paragraf ketiga menutup dokumen kebijakan.\n",
        encoding="utf-8",
    )
    (docs / "rahasia.md").write_text(
        "Kunci uji AIzaSyDummyKeyForRedactionTest1234567890\n"
        "konfigurasi password=hunter2 dan token: abcdef123456\n",
        encoding="utf-8",
    )
    (docs / "crlf.md").write_bytes(
        b"# Dokumen CRLF\r\n\r\nbaris satu anggaran pendidikan\r\nbaris dua\r\n"
    )
    (docs / "unicode.md").write_text(
        "# Unicode\n\nKebijakan Ñ—anggaran “pendidikan” daerah ✓\n", encoding="utf-8"
    )
    (root / "src" / "app").mkdir(parents=True, exist_ok=True)
    (root / "src" / "app" / "page.tsx").write_text(
        "export default function Page() { return <div>anggaran pendidikan</div>; }\n",
        encoding="utf-8",
    )
    for excluded, content in {
        "config/credentials/token.json": "{}",
        "config/env/.env": "SECRET=1",
        ".next/server/page.js": "export const x = 1;",
        "node_modules/pkg/index.js": "module.exports = {};",
    }.items():
        target = root / excluded
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _parse_result(result: Any) -> Dict[str, Any]:
    text = result.content[0].text
    if getattr(result, "isError", False):
        return {"__error__": text}
    return json.loads(text)


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _normalize(item)
            for key, item in value.items()
            if key not in {"timings", "mtime", "database"}
        }
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


async def _run_sequence(command: List[str], env: Dict[str, str], corpus: Path) -> Dict[str, Any]:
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

            project = "test_py_rust"
            results: Dict[str, Any] = {
                "server_name": init.serverInfo.name,
                "tools": sorted(tools, key=lambda item: item["name"]),
            }
            results["index"] = await call(
                "knowledge_index",
                {"project": project, "root": str(corpus), "use_embeddings": False},
            )
            results["index_unchanged"] = await call(
                "knowledge_index",
                {"project": project, "root": str(corpus), "use_embeddings": False},
            )
            results["stats"] = await call("knowledge_stats", {"project": project})
            results["search_hybrid"] = await call(
                "knowledge_search",
                {"query": "anggaran pendidikan", "project": project, "limit": 5},
            )
            results["search_keyword_redacted"] = await call(
                "knowledge_search",
                {
                    "query": "konfigurasi",
                    "project": project,
                    "limit": 5,
                    "mode": "keyword",
                },
            )
            results["search_semantic_degraded"] = await call(
                "knowledge_search",
                {
                    "query": "anggaran pendidikan",
                    "project": project,
                    "limit": 5,
                    "mode": "semantic",
                },
            )
            results["path_collision"] = await call(
                "knowledge_index",
                {
                    "project": "test_py_rust_other",
                    "root": str(corpus),
                    "use_embeddings": False,
                },
            )
            results["invalid_project"] = await call(
                "knowledge_index", {"project": "proyek spasi", "use_embeddings": False}
            )
            results["unregistered_project"] = await call(
                "knowledge_index",
                {"project": "shared_tidak_terdaftar", "use_embeddings": False},
            )
            results["system_root"] = await call(
                "knowledge_reindex", {"project": project, "root": "/etc", "use_embeddings": False}
            )
            results["reindex"] = await call(
                "knowledge_reindex",
                {"project": project, "root": str(corpus), "use_embeddings": False},
            )
            results["stats_after_reindex"] = await call("knowledge_stats", {"project": project})
            results["search_after_reindex"] = await call(
                "knowledge_search",
                {"query": "anggaran pendidikan", "project": project, "limit": 5},
            )
            results["forget"] = await call("knowledge_forget_project", {"project": project})
            results["stats_after_forget"] = await call("knowledge_stats", {"project": project})
            results["missing_parameter"] = await call("knowledge_index", {})
            results["cross_domain"] = await call("read_file", {"path": "/etc/passwd"})
            return results


def test_knowledge_tools_list_matches_frozen_baseline():
    with tempfile.TemporaryDirectory(prefix="rust_knowledge_tools_") as tmp:
        tmp_path = Path(tmp)
        corpus = tmp_path / "corpus"
        _write_corpus(corpus)
        env = _env(tmp_path / "knowledge.sqlite")
        command = [str(BIN), "--module", "knowledge", "--transport", "stdio"]
        run = asyncio.run(_run_sequence(command, env, corpus))
        assert run["server_name"] == BASELINE["server_name"]
        assert run["tools"] == sorted(BASELINE["tools"], key=lambda item: item["name"])


def test_knowledge_tool_payloads_match_python_server():
    with tempfile.TemporaryDirectory(prefix="rust_knowledge_parity_") as tmp:
        tmp_path = Path(tmp)
        corpus = tmp_path / "corpus"
        _write_corpus(corpus)

        rust_env = _env(tmp_path / "rust.sqlite")
        python_env = _env(tmp_path / "python.sqlite")
        rust_command = [str(BIN), "--module", "knowledge", "--transport", "stdio"]
        python_command = [sys.executable, "-m", "servers.stdio_runner", "knowledge"]

        rust_run = asyncio.run(_run_sequence(rust_command, rust_env, corpus))
        python_run = asyncio.run(_run_sequence(python_command, python_env, corpus))

        assert rust_run == python_run


class _FakeOllamaHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        if self.path == "/api/embed":
            texts = body.get("input") or []
            payload = {
                "embeddings": [[float(len(text) % 7), 1.0, 0.5] for text in texts]
            }
        elif self.path == "/api/embeddings":
            text = body.get("prompt", "")
            payload = {"embedding": [float(len(text) % 7), 1.0, 0.5]}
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

    def log_message(self, *args):  # noqa: D401
        return


async def _run_embedding_sequence(
    command: List[str], env: Dict[str, str], corpus: Path
) -> Dict[str, Any]:
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

            async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                return _normalize(_parse_result(result))

            project = "test_embed"
            return {
                "index": await call(
                    "knowledge_index",
                    {"project": project, "root": str(corpus), "use_embeddings": True},
                ),
                "stats": await call("knowledge_stats", {"project": project}),
                "search_hybrid": await call(
                    "knowledge_search",
                    {"query": "anggaran pendidikan", "project": project, "limit": 5},
                ),
                "search_semantic": await call(
                    "knowledge_search",
                    {
                        "query": "anggaran pendidikan",
                        "project": project,
                        "limit": 5,
                        "mode": "semantic",
                    },
                ),
                "search_keyword": await call(
                    "knowledge_search",
                    {
                        "query": "anggaran pendidikan",
                        "project": project,
                        "limit": 5,
                        "mode": "keyword",
                    },
                ),
                "forget": await call("knowledge_forget_project", {"project": project}),
            }


def test_knowledge_embedding_and_search_parity_with_fake_ollama():
    server = HTTPServer(("127.0.0.1", 0), _FakeOllamaHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        endpoint = f"http://127.0.0.1:{server.server_port}"
        with tempfile.TemporaryDirectory(prefix="rust_knowledge_embed_") as tmp:
            tmp_path = Path(tmp)
            corpus = tmp_path / "corpus"
            _write_corpus(corpus)

            def env_for(db_name: str) -> Dict[str, str]:
                env = _env(tmp_path / db_name)
                env["OLLAMA_ENDPOINT"] = endpoint
                env["OLLAMA_EMBED_MODEL"] = "test-embed"
                env["OLLAMA_EMBED_BATCH_SIZE"] = "2"
                return env

            rust_command = [str(BIN), "--module", "knowledge", "--transport", "stdio"]
            python_command = [sys.executable, "-m", "servers.stdio_runner", "knowledge"]

            rust_run = asyncio.run(
                _run_embedding_sequence(rust_command, env_for("rust.sqlite"), corpus)
            )
            python_run = asyncio.run(
                _run_embedding_sequence(python_command, env_for("python.sqlite"), corpus)
            )

            assert rust_run == python_run
            assert rust_run["stats"]["embedded_chunks"] == rust_run["stats"]["chunk_count"]
            assert rust_run["index"]["verification"]["complete"] is True
            assert rust_run["search_semantic"]["mode_effective"] == "semantic"
            assert rust_run["search_semantic"]["degraded_reason"] is None
    finally:
        server.shutdown()
        server.server_close()


LEGACY_CHUNKS_DDL = """
CREATE TABLE knowledge_chunks (
    id TEXT PRIMARY KEY,
    project TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_type TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    total_chunks INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""


def test_knowledge_legacy_schema_reconciliation():
    with tempfile.TemporaryDirectory(prefix="rust_knowledge_legacy_") as tmp:
        tmp_path = Path(tmp)
        db_path = tmp_path / "legacy.sqlite"
        with sqlite3.connect(db_path) as conn:
            conn.execute(LEGACY_CHUNKS_DDL)
            conn.execute(
                "INSERT INTO knowledge_chunks (id, project, file_path, file_hash, file_type, "
                "chunk_index, total_chunks, content, metadata, created_at, updated_at) VALUES "
                "('c1', 'demo', '/tmp/a.md', 'hash-a', 'md', 0, 1, 'isi penting kebijakan', '{}', "
                "'2026-01-01', '2026-01-01')"
            )

        env = _env(db_path)
        command = [str(BIN), "--module", "knowledge", "--transport", "stdio"]

        async def probe() -> Dict[str, Any]:
            params = StdioServerParameters(
                command=command[0], args=command[1:], cwd=str(ROOT), env=env
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
                    stats = await asyncio.wait_for(
                        session.call_tool("knowledge_stats", {}), CALL_TIMEOUT
                    )
                    search = await asyncio.wait_for(
                        session.call_tool(
                            "knowledge_search", {"query": "penting", "mode": "keyword"}
                        ),
                        CALL_TIMEOUT,
                    )
                    return {
                        "stats": _parse_result(stats),
                        "search": _parse_result(search),
                    }

        results = asyncio.run(probe())
        assert results["stats"]["chunk_count"] == 1
        assert results["stats"]["total_chars"] == len("isi penting kebijakan")
        assert results["search"]["results"][0]["content"] == "isi penting kebijakan"

        with sqlite3.connect(db_path) as conn:
            columns = {row[1] for row in conn.execute('PRAGMA table_info("knowledge_chunks")')}
            assert {"id", "project", "file_path", "content", "char_count", "embedding"} <= columns
            legacy_tables = [
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'knowledge_chunks_legacy_%'"
                )
            ]
            assert legacy_tables
            legacy_rows = conn.execute(
                f'SELECT COUNT(*) FROM "{legacy_tables[0]}"'
            ).fetchone()[0]
            assert legacy_rows == 1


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


def test_knowledge_http_endpoints_shape():
    with tempfile.TemporaryDirectory(prefix="rust_knowledge_http_") as tmp:
        tmp_path = Path(tmp)
        port = _free_port()
        env = _env(tmp_path / "knowledge.sqlite")
        proc = subprocess.Popen(
            [str(BIN), "--module", "knowledge", "--transport", "http", "--port", str(port)],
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
            assert health.get("server") == "knowledge"
            assert health.get("tools_available") == 5
            assert set(health.get("tools", [])) == {tool["name"] for tool in BASELINE["tools"]}

            tools = _http_json(f"http://127.0.0.1:{port}/tools")
            assert tools["count"] == 5
            for definition in tools["tools"]:
                assert {
                    "name",
                    "description",
                    "parameters",
                    "returns",
                    "examples",
                    "idempotent",
                } <= set(definition)

            stats = _http_json(
                f"http://127.0.0.1:{port}/tools/call",
                {"tool": "knowledge_stats", "payload": {}},
            )
            assert stats["success"] is True
            assert stats["data"]["chunk_count"] == 0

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
