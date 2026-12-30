"""Integrasi Hindsight — Fase D Proposal 42 (Gate 0 D1–D4, 2026-12-30).

Cakupan:
1. Route `POST /hindsight/experience` hanya ada di modul `memory` (modul `fs` 404);
   payload `{tool, path, root, result, action_taken}` → `{"status":"retained", ...}`;
   hasil gagal → `learning_id` + `reflection:"learned"`; JSON invalid → 400.
2. Skema SQLite terpisah `hindsight_v2.db` (override `MEMORY_HINDSIGHT_DB_PATH`):
   `hindsight_experiences`, `hindsight_learnings` (embedding BLOB 768*4 byte),
   `hindsight_fts` terisi; tabel memory (`memories`) tidak berubah.
3. Hook modul `fs`: `octofs_edit`/`octofs_patch` (sukses & gagal) membawa field
   `hindsight`; server Hindsight mati/timeout tidak menggagalkan edit/patch;
   `FS_MCP_HINDSIGHT_ENABLED=false` → `disabled`; tanpa URL → `skipped`;
   `--read-only` → `skipped`; audit JSONL tetap ditulis.
4. Retensi (Gate 0 D5): `HINDSIGHT_MAX_ROWS=1` memangkas experience/learning/FTS
   tersisa 1 baris setelah retain berikutnya.

Test embedding di-skip bila Ollama (`nomic-embed-text`) tidak menjawab.
"""
from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "target" / "release" / "mcp-rust-hub"

pytestmark = pytest.mark.skipif(
    not BIN.is_file(),
    reason="binary mcp-rust-hub belum dibangun (cargo build -p mcp-rust-hub --release)",
)

MEMORY_V2_SCHEMA = """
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
MEMORY_FTS_SCHEMA = """
CREATE VIRTUAL TABLE memory_fts USING fts5(
    memory_id UNINDEXED, namespace UNINDEXED, content, summary, category, tags,
    tokenize='trigram'
)
"""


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


def _start_server(module: str, port: int, env: Dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(
        [str(BIN), "--module", module, "--transport", "http", "--port", str(port)],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _stop_server(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def _wait_health(port: int) -> Dict[str, Any]:
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            return _http_json(f"http://127.0.0.1:{port}/health")
        except Exception:  # noqa: BLE001
            time.sleep(0.1)
    raise AssertionError(f"server port {port} tidak sehat dalam 15 detik")


def _embedding_dimension() -> int:
    endpoint = os.environ.get("OLLAMA_ENDPOINT", "http://localhost:11434").rstrip("/")
    request = urllib.request.Request(
        f"{endpoint}/api/embeddings",
        data=json.dumps({"model": "nomic-embed-text", "prompt": "dim-check"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return len(payload.get("embedding") or [])
    except Exception:  # noqa: BLE001
        return 0


def _start_mock_hindsight(delay: float = 0.0) -> Tuple[ThreadingHTTPServer, int, List[Dict[str, Any]]]:
    payloads: List[Dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            payloads.append(json.loads(self.rfile.read(length).decode("utf-8")))
            if delay:
                time.sleep(delay)
            encoded = json.dumps(
                {"status": "retained", "experience_id": "exp-mock"}
            ).encode("utf-8")
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)
            except OSError:
                return

        def log_message(self, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = int(server.server_address[1])
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port, payloads


def test_memory_hindsight_route_retain_reflect_768d(tmp_path):
    dimension = _embedding_dimension()
    if dimension != 768:
        pytest.skip(f"Ollama nomic-embed-text 768-d tidak tersedia (dim={dimension})")

    memory_db = tmp_path / "memory_v2.db"
    hindsight_db = tmp_path / "hindsight_v2.db"
    with sqlite3.connect(memory_db) as conn:
        conn.execute(MEMORY_V2_SCHEMA)
        conn.execute(MEMORY_FTS_SCHEMA)

    port = _free_port()
    env = dict(os.environ)
    env.update(
        {
            "MEMORY_DB_PATH": str(memory_db),
            "MEMORY_HINDSIGHT_DB_PATH": str(hindsight_db),
            "MCP_WORKSPACE_ROOT": str(ROOT),
            "MEMORY_ALLOW_LEGACY_NAMESPACE": "0",
            "MEMORY_REQUIRE_PRINCIPAL": "0",
        }
    )
    proc = _start_server("memory", port, env)
    try:
        health = _wait_health(port)
        assert health["server"] == "memory"
        base = f"http://127.0.0.1:{port}"

        ok = _http_json(
            f"{base}/hindsight/experience",
            {
                "tool": "octofs_edit",
                "path": "a.txt",
                "root": str(tmp_path),
                "result": {
                    "status": "ok",
                    "replacements": 1,
                    "lines_before": 3,
                    "lines_after": 3,
                },
                "action_taken": "edit a.txt: replace 4 chars with 4 chars (replace_all=False)",
            },
        )
        assert ok["status"] == "retained", ok
        assert ok["experience_id"]
        assert "learning_id" not in ok

        failed = _http_json(
            f"{base}/hindsight/experience",
            {
                "tool": "octofs_edit",
                "path": "dup.txt",
                "root": None,
                "result": {"status": "error", "error": "edit failed: old_text matched 2 times"},
                "action_taken": "",
            },
        )
        assert failed["status"] == "retained", failed
        assert failed["learning_id"]
        assert failed["reflection"] == "learned"

        invalid = urllib.request.Request(
            f"{base}/hindsight/experience",
            data=b"{not json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(invalid, timeout=10)
        assert excinfo.value.code == 400
        body = json.loads(excinfo.value.read().decode("utf-8"))
        assert body["status"] == "error"
        assert body["error"].startswith("invalid json")

        with pytest.raises(urllib.error.HTTPError) as method_err:
            urllib.request.urlopen(f"{base}/hindsight/experience", timeout=10)
        assert method_err.value.code == 405

        assert hindsight_db.is_file()
        conn = sqlite3.connect(hindsight_db)
        try:
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            assert {"hindsight_experiences", "hindsight_learnings", "hindsight_fts"} <= tables
            rows = conn.execute(
                "SELECT task_description, action_taken, outcome, success "
                "FROM hindsight_experiences ORDER BY created_at"
            ).fetchall()
            assert len(rows) == 2
            assert rows[0][3] == 1
            assert rows[0][2] == "success: replacements=1, lines_before=3, lines_after=3"
            assert rows[1][3] == 0
            assert rows[1][2].startswith("error: edit failed")
            lesson, advice, blob_len = conn.execute(
                "SELECT lesson, advice_for_future, length(embedding) FROM hindsight_learnings"
            ).fetchone()
            assert blob_len == 768 * 4
            assert "lebih dari satu kali" in lesson
            assert "replace_all" in advice
            assert conn.execute("SELECT COUNT(*) FROM hindsight_fts").fetchone()[0] == 1
        finally:
            conn.close()

        mem = sqlite3.connect(memory_db)
        try:
            assert mem.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 0
        finally:
            mem.close()
    finally:
        _stop_server(proc)


def test_memory_hindsight_retention_env_caps_rows(tmp_path):
    memory_db = tmp_path / "memory_v2.db"
    hindsight_db = tmp_path / "hindsight_v2.db"
    with sqlite3.connect(memory_db) as conn:
        conn.execute(MEMORY_V2_SCHEMA)
        conn.execute(MEMORY_FTS_SCHEMA)

    port = _free_port()
    env = dict(os.environ)
    env.update(
        {
            "MEMORY_DB_PATH": str(memory_db),
            "MEMORY_HINDSIGHT_DB_PATH": str(hindsight_db),
            "MCP_WORKSPACE_ROOT": str(ROOT),
            "MEMORY_ALLOW_LEGACY_NAMESPACE": "0",
            "MEMORY_REQUIRE_PRINCIPAL": "0",
            "HINDSIGHT_MAX_ROWS": "1",
        }
    )
    proc = _start_server("memory", port, env)
    try:
        _wait_health(port)
        base = f"http://127.0.0.1:{port}"
        payload = {
            "tool": "octofs_patch",
            "path": "a.txt",
            "result": {"status": "error", "error": "Context mismatch at line 2"},
            "action_taken": "",
        }
        first = _http_json(f"{base}/hindsight/experience", payload)
        assert first["status"] == "retained", first
        time.sleep(0.01)
        second = _http_json(f"{base}/hindsight/experience", payload)
        assert second["status"] == "retained", second

        conn = sqlite3.connect(hindsight_db)
        try:
            rows = conn.execute("SELECT id FROM hindsight_experiences").fetchall()
            assert [row[0] for row in rows] == [second["experience_id"]]
            assert conn.execute("SELECT COUNT(*) FROM hindsight_learnings").fetchone()[0] == 1
            assert conn.execute("SELECT COUNT(*) FROM hindsight_fts").fetchone()[0] == 1
        finally:
            conn.close()
    finally:
        _stop_server(proc)


def _prepare_workspace(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "a.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
    (path / "dup.txt").write_text("x x\n", encoding="utf-8")
    return path


def _fs_env(workdir: Path, mcp_root: Path, extra: Dict[str, str]) -> Dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "MCP_WORKSPACE_ROOT": str(ROOT),
            "MCP_ROOT": str(mcp_root),
            "ALLOWED_DIRECTORIES": json.dumps([str(workdir)]),
            "FS_MCP_READ_ONLY": "0",
            "FS_MODULE_READ_ONLY": "0",
        }
    )
    for key in (
        "FS_MCP_HINDSIGHT_URL",
        "FS_MCP_HINDSIGHT_ENABLED",
        "FS_MCP_HINDSIGHT_TIMEOUT_SECONDS",
        "OCTOFS_HINDSIGHT_ENABLED",
        "OCTOFS_HINDSIGHT_TIMEOUT_SECONDS",
    ):
        # Kosong (bukan dihapus) menutup fallback `config/env/.env.*` di envcfg.
        env[key] = ""
    env.update(extra)
    return env


def _call_fs_tool(
    workdir: Path,
    mcp_root: Path,
    extra: Dict[str, str],
    tool: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    port = _free_port()
    proc = _start_server("fs", port, _fs_env(workdir, mcp_root, extra))
    try:
        _wait_health(port)
        return _http_json(
            f"http://127.0.0.1:{port}/tools/call", {"tool": tool, "payload": payload}
        )
    finally:
        _stop_server(proc)


def test_fs_hook_retains_via_http_and_audits(tmp_path):
    workdir = _prepare_workspace(tmp_path / "case-a" / "work")
    mcp_root = tmp_path / "case-a" / "root"
    server, mock_port, payloads = _start_mock_hindsight()
    try:
        port = _free_port()
        env = _fs_env(
            workdir,
            mcp_root,
            {"FS_MCP_HINDSIGHT_URL": f"http://127.0.0.1:{mock_port}/hindsight/experience"},
        )
        proc = _start_server("fs", port, env)
        try:
            _wait_health(port)
            base = f"http://127.0.0.1:{port}"
            root = str(workdir)

            edit = _http_json(
                f"{base}/tools/call",
                {
                    "tool": "octofs_edit",
                    "payload": {
                        "path": "a.txt",
                        "old_text": "beta",
                        "new_text": "BETA",
                        "root": root,
                    },
                },
            )
            assert edit["success"] is True
            assert edit["data"]["status"] == "ok"
            assert edit["data"]["replacements"] == 1
            assert edit["data"]["hindsight"] == {
                "status": "retained",
                "experience_id": "exp-mock",
            }

            ambiguous = _http_json(
                f"{base}/tools/call",
                {
                    "tool": "octofs_edit",
                    "payload": {
                        "path": "dup.txt",
                        "old_text": "x",
                        "new_text": "y",
                        "root": root,
                    },
                },
            )
            assert ambiguous["success"] is True
            assert ambiguous["data"]["status"] == "error"
            assert ambiguous["data"]["hindsight"]["status"] == "retained"

            patch = _http_json(
                f"{base}/tools/call",
                {
                    "tool": "octofs_patch",
                    "payload": {
                        "path": "a.txt",
                        "patch": "@@ -2,1 +2,1 @@\n-BETA\n+BETA2\n",
                        "root": root,
                    },
                },
            )
            assert patch["data"]["status"] == "ok"
            assert patch["data"]["hindsight"]["status"] == "retained"

            assert len(payloads) == 3
            assert payloads[0]["tool"] == "octofs_edit"
            assert payloads[0]["path"] == "a.txt"
            assert payloads[0]["root"] == root
            assert payloads[0]["result"]["status"] == "ok"
            assert payloads[0]["action_taken"].startswith(
                "edit a.txt: replace 4 chars with 4 chars"
            )
            assert payloads[1]["result"]["status"] == "error"
            assert payloads[1]["action_taken"] == (
                "edit dup.txt: replace 1 chars with 1 chars (replace_all=False)"
            )
            assert payloads[2]["tool"] == "octofs_patch"
            assert payloads[2]["result"]["status"] == "ok"
            assert payloads[2]["action_taken"].startswith("patch a.txt: apply unified diff")

            route_probe = urllib.request.Request(
                f"{base}/hindsight/experience",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with pytest.raises(urllib.error.HTTPError) as route_err:
                urllib.request.urlopen(route_probe, timeout=10)
            assert route_err.value.code == 404
        finally:
            _stop_server(proc)

        audit_log = mcp_root / "logs" / "audit.log"
        entries = [
            json.loads(line)
            for line in audit_log.read_text(encoding="utf-8").splitlines()
            if line
        ]
        actions = {(entry["action"], entry["result"]) for entry in entries}
        assert ("octofs_edit", "success") in actions
        assert ("octofs_edit", "error") in actions
        assert ("octofs_patch", "success") in actions
    finally:
        server.shutdown()
        server.server_close()


def test_fs_hook_best_effort_when_hindsight_down_or_disabled(tmp_path):
    root = str(tmp_path)
    edit_payload = {"path": "a.txt", "old_text": "beta", "new_text": "BETA", "root": root}

    # Server Hindsight mati (port tidak mendengarkan) → edit tetap sukses.
    dead_port = _free_port()
    workdir = _prepare_workspace(tmp_path / "down" / "work")
    edit_payload["root"] = str(workdir)
    result = _call_fs_tool(
        workdir,
        tmp_path / "down" / "root",
        {"FS_MCP_HINDSIGHT_URL": f"http://127.0.0.1:{dead_port}/hindsight/experience"},
        "octofs_edit",
        edit_payload,
    )
    assert result["success"] is True
    assert result["data"]["status"] == "ok"
    assert result["data"]["replacements"] == 1
    assert result["data"]["hindsight"]["status"] == "error"
    assert (workdir / "a.txt").read_text(encoding="utf-8").startswith("alpha\nBETA")

    # Timeout ketat → error dilaporkan, edit tetap sukses.
    slow_server, slow_port, _ = _start_mock_hindsight(delay=2.0)
    try:
        workdir = _prepare_workspace(tmp_path / "slow" / "work")
        edit_payload["root"] = str(workdir)
        started = time.time()
        result = _call_fs_tool(
            workdir,
            tmp_path / "slow" / "root",
            {
                "FS_MCP_HINDSIGHT_URL": f"http://127.0.0.1:{slow_port}/hindsight/experience",
                "FS_MCP_HINDSIGHT_TIMEOUT_SECONDS": "0.3",
            },
            "octofs_edit",
            edit_payload,
        )
        elapsed = time.time() - started
        assert result["success"] is True
        assert result["data"]["status"] == "ok"
        assert result["data"]["hindsight"]["status"] == "error"
        assert elapsed < 2.5, elapsed
    finally:
        slow_server.shutdown()
        slow_server.server_close()

    # Flag disabled → field disabled, tidak ada HTTP call.
    workdir = _prepare_workspace(tmp_path / "disabled" / "work")
    edit_payload["root"] = str(workdir)
    result = _call_fs_tool(
        workdir,
        tmp_path / "disabled" / "root",
        {
            "FS_MCP_HINDSIGHT_ENABLED": "false",
            "FS_MCP_HINDSIGHT_URL": f"http://127.0.0.1:{dead_port}/never",
        },
        "octofs_edit",
        edit_payload,
    )
    assert result["data"]["status"] == "ok"
    assert result["data"]["hindsight"] == {"status": "disabled"}

    # Tanpa URL → skipped (perilaku default; audit saja).
    workdir = _prepare_workspace(tmp_path / "skipped" / "work")
    edit_payload["root"] = str(workdir)
    result = _call_fs_tool(
        workdir,
        tmp_path / "skipped" / "root",
        {},
        "octofs_edit",
        edit_payload,
    )
    assert result["data"]["status"] == "ok"
    assert result["data"]["hindsight"]["status"] == "skipped"

    # Mode read-only → mutasi ditolak dan hook tidak dikirim.
    workdir = _prepare_workspace(tmp_path / "readonly" / "work")
    edit_payload["root"] = str(workdir)
    result = _call_fs_tool(
        workdir,
        tmp_path / "readonly" / "root",
        {
            "FS_MCP_READ_ONLY": "true",
            "FS_MCP_HINDSIGHT_URL": f"http://127.0.0.1:{dead_port}/never",
        },
        "octofs_edit",
        edit_payload,
    )
    assert result["data"]["status"] == "error"
    assert result["data"]["error"] == "Server is in read-only mode"
    assert result["data"]["hindsight"] == {"status": "skipped", "reason": "read-only"}
