"""Paritas server Rust `mcp-rust-hub` modul `orchestrator` vs server Python.

Kontrak yang diuji (PRD 41 Fase 1, Gelombang 1.4 & hardening lanjutan):
1. `tools/list` via stdio identik dengan baseline beku `baselines/orchestrator.json`.
2. Alur tool orchestrator menghasilkan payload yang konsisten antara Rust dan Python.
3. Siklus Task Manager (`goal_capture` -> `goal_plan` -> `task_approve` -> `goal_dispatch`
   -> `task_resume`) bekerja end-to-end dengan tabel `tm_*` kompatibel Web Task Board.
4. `orchestrator_execute` menjalankan anti-AI slop `quality_gate` (ID + EN).
5. `orchestrator_status` mengenali server `fs` (`:8020`).

Test di-skip bila binary belum dibangun:
    cargo build -p mcp-rust-hub --release
"""
from __future__ import annotations

import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
from typing import Any, Dict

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


def _start_mock_downstream():
    """Jalankan mock HTTP server lokal yang meniru kontrak /health, /tools/{name}, dan /tools/call."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {"status": "ok", "tools_available": 1})
                return
            if self.path.startswith("/tools/"):
                self._send_json(200, {"name": self.path.split("/")[-1], "idempotent": True})
                return
            self._send_json(404, {"detail": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/tools/call":
                self._send_json(404, {"detail": "not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
            tool = body.get("tool")
            payload = body.get("payload") or {}

            if tool == "decision_classify":
                self._send_json(
                    200,
                    {
                        "success": True,
                        "data": {
                            "routing": {"target_server": "office", "confidence": 0.91},
                            "suggested_tools": ["preview_nota_dinas_markdown"],
                            "risk_level": "medium",
                            "priority_band": "high",
                            "requires_human_review": False,
                        },
                    },
                )
                return

            if tool == "slop_text":
                self._send_json(
                    200,
                    {
                        "success": True,
                        "data": {
                            "text": (
                                "Tentu, berikut adalah laporan Anda. Sebagai model bahasa, "
                                "semoga informasi ini bermanfaat."
                            )
                        },
                    },
                )
                return

            if tool == "advisory_slop_text":
                self._send_json(
                    200,
                    {
                        "success": True,
                        "data": {
                            "draft": (
                                "Di era digital yang terus berkembang, langkah ini "
                                "sesuai peraturan yang berlaku."
                            )
                        },
                    },
                )
                return

            if tool == "grounded_text":
                self._send_json(
                    200,
                    {
                        "success": True,
                        "data": {
                            "markdown": (
                                "Berdasarkan Pasal 12 Peraturan Pemerintah Nomor 12 Tahun 2017, "
                                "pemantauan posko terpadu dilaksanakan di 38 provinsi."
                            )
                        },
                    },
                )
                return

            self._send_json(200, {"success": True, "data": {"tool": tool, "echo": payload}})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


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


def test_orchestrator_tool_payloads_and_fs_registration():
    """Test tool payloads and verify `fs` server is known by Rust orchestrator."""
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

                # Test orchestrator_status includes fs (:8020)
                status = await call("orchestrator_status", {})
                assert status.get("success") is True
                known = set(status.get("reachable", [])) | set(status.get("unreachable", []))
                assert "fs" in known
                assert "decision" in known

                # Test orchestrator_preflight returns ok or explicit PREFLIGHT_FAILED error
                preflight = await call("orchestrator_preflight", {})
                assert "ok" in preflight or "__error__" in preflight

    asyncio.run(run())


def test_orchestrator_task_manager_lifecycle_and_tm_schema_compatibility(tmp_path: Path):
    """Uji siklus Task Manager penuh di Rust & kompatibilitas DB dengan apps.task_manager."""
    mock = _start_mock_downstream()
    base_url = f"http://127.0.0.1:{mock.server_port}"
    db_path = tmp_path / "shared_tm.db"

    env = _env()
    env["ORCH_TASK_DB_PATH"] = str(db_path)
    for srv in ("KNOWLEDGE", "MEMORY", "SKILLS", "DECISION", "LEGAL", "OFFICE", "CORE", "FS"):
        env[f"ORCH_{srv}_URL"] = base_url

    command = [str(BIN), "--module", "orchestrator", "--transport", "stdio"]
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)

    async def run() -> str:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                    result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                    return _parse_result(result)

                captured = await call(
                    "goal_capture",
                    {
                        "title": "Nota Dinas Evaluasi Perda",
                        "raw_idea": "Susun telaahan peraturan perundang-undangan tentang pajak daerah",
                        "owner_id": "tester",
                        "namespace": "shared_tech",
                    },
                )
                assert "__error__" not in captured
                goal_id = captured["id"]
                assert goal_id.startswith("goal_")

                planned = await call("goal_plan", {"goal_id": goal_id, "actor": "tester"})
                assert planned["goal"]["status"] == "awaiting_approval"
                assert planned["goal"]["grounding_summary"]["fully_grounded"] is True
                tasks = planned["tasks"]
                assert len(tasks) == 4
                assert tasks[1]["depends_on"] == [tasks[0]["id"]]
                assert tasks[2]["category"] == "hitl"
                assert tasks[2]["depends_on"] == [tasks[1]["id"]]

                approved = await call(
                    "task_approve",
                    {"goal_id": goal_id, "decision": "approve", "decided_by": "pimpinan"},
                )
                assert approved["goal"]["status"] == "running"

                # Cycle 1: step 1 (legal) selesai, membuka step 2
                c1 = await call("goal_dispatch", {"max_dispatches": 4})
                assert len(c1["dispatched"]) == 1
                assert c1["dispatched"][0]["status"] == "done"

                # Cycle 2: step 2 (knowledge) selesai, membuka step 3 (hitl)
                c2 = await call("goal_dispatch", {"max_dispatches": 4})
                assert len(c2["dispatched"]) == 1
                assert c2["dispatched"][0]["status"] == "done"

                # Cycle 3: step 3 (hitl) berhenti di waiting_human
                c3 = await call("goal_dispatch", {"max_dispatches": 4})
                assert len(c3["dispatched"]) == 1
                assert c3["dispatched"][0]["status"] == "waiting_human"
                assert c3["goal_states"][goal_id] == "waiting_human"

                # Resume human_approval -> step 3 done
                resumed = await call(
                    "task_resume",
                    {"event_type": "human_approval", "goal_id": goal_id, "actor": "pimpinan"},
                )
                assert resumed["count"] == 1
                assert resumed["resumed"][0]["status"] == "done"

                # Cycle 4: step 4 (office, requires_human_review=true) menunggu approval atau lanjut setelah event;
                # cek task_list dan sinkronisasi dengan SQLiteTaskStore Python
                listed = await call("task_list", {"goal_id": goal_id, "kind": "tasks"})
                assert listed["count"] == 4
                return goal_id

    try:
        goal_id = asyncio.run(run())
        from apps.task_manager.store import SQLiteTaskStore

        py_store = SQLiteTaskStore(db_path=str(db_path))
        py_goal = py_store.get_goal(goal_id)
        assert py_goal is not None
        assert py_goal.title == "Nota Dinas Evaluasi Perda"
        py_tasks = py_store.list_tasks(goal_id=goal_id)
        assert len(py_tasks) == 4
    finally:
        mock.shutdown()


def test_orchestrator_quality_gate_rust_parity():
    """Uji anti-AI slop quality_gate pada Rust orchestrator_execute."""
    mock = _start_mock_downstream()
    base_url = f"http://127.0.0.1:{mock.server_port}"

    env = _env()
    env["ORCH_OFFICE_URL"] = base_url

    command = [str(BIN), "--module", "orchestrator", "--transport", "stdio"]
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(ROOT), env=env)

    async def run() -> None:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)

                async def call(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
                    result = await asyncio.wait_for(session.call_tool(name, arguments), CALL_TIMEOUT)
                    return _parse_result(result)

                # 1) Advisory: slop terdeteksi tetapi step tetap ok=True
                advisory = await call(
                    "orchestrator_execute",
                    {
                        "steps": [
                            {
                                "id": "s-adv",
                                "server": "office",
                                "tool": "advisory_slop_text",
                                "payload": {},
                                "quality_gate": {"enforce": False, "min_score": 80},
                            }
                        ]
                    },
                )
                assert advisory["success"] is True
                gate = advisory["results"][0]["quality_gate"]
                assert gate["checked"] is True
                assert gate["passed"] is False
                assert gate["quality_score"] < 80

                # 2) Enforce gagal pada AI slop Bahasa Indonesia
                enforced_fail = await call(
                    "orchestrator_execute",
                    {
                        "steps": [
                            {
                                "id": "s-fail",
                                "server": "office",
                                "tool": "slop_text",
                                "payload": {},
                                "quality_gate": {"enforce": True, "min_score": 70},
                            }
                        ]
                    },
                )
                assert "__error__" in enforced_fail

                # 3) Enforce lolos pada teks berdasar Pasal/PP
                enforced_pass = await call(
                    "orchestrator_execute",
                    {
                        "steps": [
                            {
                                "id": "s-pass",
                                "server": "office",
                                "tool": "grounded_text",
                                "payload": {},
                                "quality_gate": {"enforce": True, "min_score": 70},
                            }
                        ]
                    },
                )
                assert enforced_pass["success"] is True
                assert enforced_pass["results"][0]["quality_gate"]["passed"] is True
                assert enforced_pass["results"][0]["quality_gate"]["quality_score"] == 100

    try:
        asyncio.run(run())
    finally:
        mock.shutdown()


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
