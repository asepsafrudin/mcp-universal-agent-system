"""
Tests for the Orchestrator Server (TASK-143 fail-fast + multi-server execution).

These tests run WITHOUT any live server: the HTTP layer is patched with
deterministic stubs. What they guard is the *behaviour contract*:

  * planning must fail loudly when the Decision Server is unreachable
  * execution must record every attempt (no silent partial failures)
  * retries + fallback chain must behave as specified
  * no mock/sleep deception anywhere in the execution path
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from servers.orchestrator import config, executor
from servers.orchestrator.client import ServerUnreachable

ORCH_DIR = Path(__file__).resolve().parents[1]


def _ok(result=None):
    """A normalised successful call-tool envelope."""
    return {
        "server": "memory", "tool": "memory_save", "ok": True,
        "data": result or {"success": True}, "error": None,
        "error_code": None, "http_status": 200,
    }


def _fail(server="memory", code="TOOL_NOT_FOUND", error="nope"):
    return {
        "server": server, "tool": "memory_save", "ok": False,
        "data": None, "error": error, "error_code": code,
        "http_status": 404,
    }


# --------------------------------------------------------------------------- #
# Planning (TASK-143: fail-fast, never invent a plan)
# --------------------------------------------------------------------------- #
class TestPlanningFailFast:
    def test_missing_decision_server_raises(self):
        with patch(
            "servers.orchestrator.client.route_task",
            side_effect=ServerUnreachable("decision server unavailable (network_error)"),
        ):
            with pytest.raises(ServerUnreachable):
                executor.build_plan("simpan fakta ini ke memori")

    def test_plan_uses_decision_routing(self):
        decision = {
            "routing": {
                "target_server": "document",
                "confidence": 0.9,
                "low_confidence": False,
                "engine": "ml",
                "degraded": False,
            },
            "suggested_tools": ["ocr_extract_text"],
            "fallback_chain": [{"server": "document"}, {"server": "core"}],
            "risk_level": "low",
            "requires_human_review": False,
            "priority_band": "P3-low",
            "review_reasons": [],
        }
        with patch("servers.orchestrator.client.route_task", return_value=decision):
            plan = executor.build_plan("ekstrak teks dari pdf")

        assert plan["success"] is True
        assert plan["steps"][0]["server"] == "document"
        assert plan["steps"][0]["tool"] == "ocr_extract_text"
        assert plan["steps"][0]["fallback_chain"] == ["document", "core"]
        assert plan["planning_source"] == "decision_server:decision_classify"
        assert plan["decision"]["confidence"] == 0.9

    def test_plan_without_suggested_tool_is_noted_not_fabricated(self):
        decision = {
            "routing": {"target_server": "core", "confidence": 0.5},
            "suggested_tools": [],
            "fallback_chain": [{"server": "core"}],
            "risk_level": "medium",
            "requires_human_review": True,
            "priority_band": "P2-normal",
            "review_reasons": ["router confidence below threshold"],
        }
        with patch("servers.orchestrator.client.route_task", return_value=decision):
            plan = executor.build_plan("sesuatu yang ambigu")

        assert plan["steps"] == []
        assert any("no tool suggested" in n for n in plan["notes"])


# --------------------------------------------------------------------------- #
# Execution: retries, fallback, full transparency of attempts
# --------------------------------------------------------------------------- #
class TestExecution:
    def test_success_on_first_try(self):
        with patch("servers.orchestrator.client.call_tool", return_value=_ok()):
            result = executor.execute_step(
                {"id": "s1", "server": "memory", "tool": "memory_save",
                 "payload": {}, "fallback_chain": ["memory"]}
            )
        assert result["ok"] is True
        assert result["used_fallback"] is False
        assert len(result["attempts"]) == 1

    def test_tool_not_found_does_not_waste_retries(self):
        calls = []

        def fake(server, tool, payload):
            calls.append(server)
            return _fail(server=server)

        with patch("servers.orchestrator.client.call_tool", side_effect=fake):
            result = executor.execute_step(
                {"id": "s1", "server": "memory", "tool": "memory_save",
                 "payload": {}, "fallback_chain": ["memory"]}
            )
        assert result["ok"] is False
        assert result["error_code"] == "EXECUTION_FAILED"
        assert calls == ["memory"], "a validation error must not be retried"

    def test_retry_then_success(self):
        results = [_fail(code="network_error"), _ok()]
        with patch("servers.orchestrator.client.is_idempotent", return_value=True), \
             patch("servers.orchestrator.client.call_tool", side_effect=results):
            result = executor.execute_step(
                {"id": "s1", "server": "core", "tool": "list_dir",
                 "payload": {}, "fallback_chain": ["core"]}
            )
        assert result["ok"] is True
        assert len(result["attempts"]) == 2

    def test_fallback_to_secondary_server(self):
        # primary always fails, fallback succeeds
        def fake(server, tool, payload):
            if server == "document":
                return _fail(server="document", code="network_error")
            return _ok(result={"on": server})

        with patch("servers.orchestrator.client.is_idempotent", return_value=True), \
             patch("servers.orchestrator.client.call_tool", side_effect=fake):
            result = executor.execute_step(
                {"id": "s1", "server": "document", "tool": "ocr_extract_text",
                 "payload": {}, "fallback_chain": ["document", "core"]}
            )
        assert result["ok"] is True
        assert result["used_fallback"] is True
        assert result["server"] == "core"
        servers = [a["server"] for a in result["attempts"]]
        assert servers == ["document", "document", "core"]

    def test_all_attempts_recorded_on_total_failure(self):
        # network errors ARE retried: MAX_RETRIES on primary, then 1 fallback
        def fail(*a, **k):
            return _fail(code="network_error")

        with patch("servers.orchestrator.client.is_idempotent", return_value=True), \
             patch("servers.orchestrator.client.call_tool", side_effect=fail):
            result = executor.execute_step(
                {"id": "s1", "server": "document", "tool": "ocr_extract_text",
                 "payload": {}, "fallback_chain": ["document", "core"]}
            )
        assert result["ok"] is False
        # MAX_RETRIES attempts on primary + 1 fallback attempt, all recorded
        assert len(result["attempts"]) == config.MAX_RETRIES + 1

    def test_non_idempotent_tool_is_not_retried_or_fallback(self):
        calls = []

        def fake(server, tool, payload):
            calls.append(server)
            return _fail(server=server, code="network_error")

        with patch("servers.orchestrator.client.is_idempotent", return_value=False), \
             patch("servers.orchestrator.client.call_tool", side_effect=fake):
            result = executor.execute_step(
                {"id": "s1", "server": "memory", "tool": "memory_save",
                 "payload": {}, "fallback_chain": ["memory", "core"]}
            )

        assert result["ok"] is False
        assert calls == ["memory"]
        assert result["attempts"][0]["error_code"] == "network_error"

    def test_fallback_requires_idempotent_tool_definition(self):
        calls = []

        def fake(server, tool, payload):
            calls.append(server)
            return _fail(server=server, code="network_error")

        with patch(
            "servers.orchestrator.client.is_idempotent",
            side_effect=[True, False],
        ), patch("servers.orchestrator.client.call_tool", side_effect=fake):
            result = executor.execute_step(
                {"id": "s1", "server": "memory", "tool": "list_dir",
                 "payload": {}, "fallback_chain": ["memory", "core"]}
            )

        assert result["ok"] is False
        assert calls == ["memory"] * config.MAX_RETRIES

    def test_stop_on_failure_aborts_remaining_steps(self):
        results = [_fail(), _ok()]
        with patch("servers.orchestrator.client.call_tool", side_effect=results):
            out = executor.execute_steps(
                [
                    {"id": "a", "server": "core", "tool": "x", "payload": {}, "fallback_chain": ["core"]},
                    {"id": "b", "server": "core", "tool": "y", "payload": {}, "fallback_chain": ["core"]},
                ],
                stop_on_failure=True,
            )
        assert out["steps_executed"] == 1
        assert out["success"] is False

    def test_missing_tool_is_an_explicit_error(self):
        result = executor.execute_step({"id": "s1", "server": "core", "tool": None})
        assert result["ok"] is False
        assert result["error_code"] == "missing_tool"


def test_idempotency_metadata_request_propagates_request_id(monkeypatch):
    from servers.orchestrator import client as orchestrator_client

    request = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"idempotent": True}

    def fake_get(url, **kwargs):
        request["url"] = url
        request.update(kwargs)
        return Response()

    monkeypatch.setattr(orchestrator_client, "get_request_id", lambda: "trace-456")
    monkeypatch.setattr(orchestrator_client.httpx, "get", fake_get)

    assert orchestrator_client.is_idempotent("core", "list_dir") is True
    assert request["url"].endswith("/tools/list_dir")
    assert request["headers"] == {"X-Request-ID": "trace-456"}


def test_idempotency_metadata_failure_fails_closed(monkeypatch):
    from servers.orchestrator import client as orchestrator_client

    def fail_get(*args, **kwargs):
        raise RuntimeError("downstream unavailable")

    monkeypatch.setattr(orchestrator_client.httpx, "get", fail_get)

    assert orchestrator_client.is_idempotent("core", "list_dir") is False


def test_tool_call_propagates_request_id(monkeypatch):
    from servers.orchestrator import client as orchestrator_client

    request = {}

    class Response:
        status_code = 200

        def json(self):
            return {"success": True, "data": {"items": []}}

    def fake_post(url, **kwargs):
        request["url"] = url
        request.update(kwargs)
        return Response()

    monkeypatch.setattr(orchestrator_client, "get_request_id", lambda: "trace-789")
    monkeypatch.setattr(orchestrator_client.httpx, "post", fake_post)

    result = orchestrator_client.call_tool("core", "list_dir", {})

    assert result["ok"] is True
    assert request["headers"] == {"X-Request-ID": "trace-789"}


def test_readiness_probes_only_the_hard_dependency(monkeypatch):
    from servers.orchestrator import client as orchestrator_client
    from servers.orchestrator.main import _hard_dependency_ready

    probes = []

    def fake_health(server):
        probes.append(server)
        return {"reachable": True}

    monkeypatch.setattr(orchestrator_client, "health", fake_health)

    assert _hard_dependency_ready() is True
    assert probes == [config.PLANNING_DEPENDENCY]


def test_downstream_timeout_is_reported_explicitly(monkeypatch):
    import httpx

    from servers.orchestrator import client as orchestrator_client

    def timeout_post(*args, **kwargs):
        raise httpx.TimeoutException("read timed out")

    monkeypatch.setattr(orchestrator_client.httpx, "post", timeout_post)

    result = orchestrator_client.call_tool("core", "list_dir", {})

    assert result["ok"] is False
    assert result["error_code"] == "timeout"


def test_health_probe_timeout_is_reported_explicitly(monkeypatch):
    import httpx

    from servers.orchestrator import client as orchestrator_client

    def timeout_get(*args, **kwargs):
        raise httpx.TimeoutException("connect timed out")

    monkeypatch.setattr(orchestrator_client.httpx, "get", timeout_get)

    health = orchestrator_client.health("core")

    assert health["reachable"] is False
    assert health["error_code"] == "timeout"


def test_planning_dependency_matches_manifest():
    manifest_path = ORCH_DIR.parents[1] / "config" / "modular-servers.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    orchestrator = next(
        server for server in manifest["servers"] if server["id"] == "orchestrator"
    )

    assert orchestrator["depends_on"] == [config.PLANNING_DEPENDENCY]


# --------------------------------------------------------------------------- #
# run_task end-to-end (planning + execution, dependencies mocked)
# --------------------------------------------------------------------------- #
class TestRunTask:
    def test_delegation_success(self):
        decision = {
            "routing": {"target_server": "memory", "confidence": 0.88,
                        "low_confidence": False, "engine": "ml", "degraded": False},
            "suggested_tools": ["memory_save"],
            "fallback_chain": [{"server": "memory"}],
            "risk_level": "low",
            "requires_human_review": False,
            "priority_band": "P3-low",
            "review_reasons": [],
        }
        with patch("servers.orchestrator.client.route_task", return_value=decision), \
             patch("servers.orchestrator.client.call_tool", return_value=_ok()):
            out = executor.run_task("simpan fakta ini", payload={"key": "k"})

        assert out["success"] is True
        assert out["execution"]["steps_succeeded"] == 1
        assert out["plan"]["decision"]["target_server"] == "memory"

    def test_delegation_planning_failure_propagates_as_error_dict(self):
        with patch(
            "servers.orchestrator.client.route_task",
            side_effect=ServerUnreachable("decision down"),
        ):
            # run_task wraps build_plan; the ServerUnreachable surfaces to the
            # caller, who must present it as an explicit failure.
            with pytest.raises(ServerUnreachable):
                executor.run_task("simpan fakta ini")


# --------------------------------------------------------------------------- #
# Preflight
# --------------------------------------------------------------------------- #
class TestPreflight:
    def test_report_shape_and_dependency(self):
        statuses = [
            {"server": "decision", "reachable": True, "status": "ok"},
            {"server": "core", "reachable": True, "status": "ok"},
            {"server": "bridge", "reachable": False, "status": "unreachable"},
        ]
        with patch("servers.orchestrator.client.all_status", return_value=statuses):
            report = executor.preflight()
        assert report["ok"] is True
        assert report["hard_dependency"] == "decision"
        assert report["unreachable_servers"] == ["bridge"]
        assert "decision" in report["reachable_servers"]

    def test_dependency_down_marks_not_ok(self):
        statuses = [{"server": "decision", "reachable": False, "status": "unreachable"}]
        with patch("servers.orchestrator.client.all_status", return_value=statuses):
            report = executor.preflight()
        assert report["ok"] is False
        assert report["hard_dependency_reachable"] is False


def test_all_status_does_not_probe_orchestrator(monkeypatch):
    from servers.orchestrator import client as orchestrator_client

    servers = ["decision", "core", "orchestrator"]
    probed = []

    def fake_health(server, timeout=None):
        probed.append(server)
        return {"server": server, "reachable": True}

    monkeypatch.setattr(config, "known_servers", lambda: servers)
    monkeypatch.setattr(orchestrator_client, "health", fake_health)

    statuses = orchestrator_client.all_status()

    assert [status["server"] for status in statuses] == ["decision", "core"]
    assert probed == ["decision", "core"]


def test_health_checks_only_the_hard_dependency(monkeypatch):
    from servers.orchestrator import main as orchestrator_main

    probed = []

    def fake_health(server):
        probed.append(server)
        return {"reachable": True}

    monkeypatch.setattr(orchestrator_main.client, "health", fake_health)
    monkeypatch.setattr(
        orchestrator_main.executor,
        "preflight",
        lambda: pytest.fail("/health must not run the full preflight"),
    )

    report = asyncio.run(orchestrator_main.health())

    assert probed == [config.PLANNING_DEPENDENCY]
    assert report["status"] == "ok"
    assert report["hard_dependency_reachable"] is True
    assert report["reachable_servers"] == [config.PLANNING_DEPENDENCY]
    assert report["unreachable_servers"] == []


def test_health_reports_degraded_when_hard_dependency_is_down(monkeypatch):
    from servers.orchestrator import main as orchestrator_main

    monkeypatch.setattr(
        orchestrator_main.client,
        "health",
        lambda server: {"reachable": False},
    )

    report = asyncio.run(orchestrator_main.health())

    assert report["status"] == "degraded"
    assert report["hard_dependency_reachable"] is False
    assert report["reachable_servers"] == []
    assert report["unreachable_servers"] == [config.PLANNING_DEPENDENCY]


def test_dependencies_endpoint_retains_full_preflight(monkeypatch):
    from servers.orchestrator import main as orchestrator_main

    expected = {"ok": True, "reachable_servers": ["decision"]}
    monkeypatch.setattr(orchestrator_main.executor, "preflight", lambda: expected)

    assert asyncio.run(orchestrator_main.dependencies()) == expected


# --------------------------------------------------------------------------- #
# Anti-deception guard (TASK-143: fail-fast, no silent fallback)
# --------------------------------------------------------------------------- #
class TestNoDeceptivePatterns:
    def test_no_time_sleep_in_orchestrator(self):
        offenders = []
        for path in ORCH_DIR.rglob("*.py"):
            if path.name.startswith("test_") or path.name == "conftest.py":
                continue
            if "time.sleep(" in path.read_text(encoding="utf-8"):
                offenders.append(str(path.relative_to(ORCH_DIR)))
        assert not offenders, f"time.sleep found in orchestrator: {offenders}"

    def test_no_mock_result_strings_in_client(self):
        """The HTTP client must not contain canned success payloads."""
        source = (ORCH_DIR / "client.py").read_text(encoding="utf-8")
        assert '"mock"' not in source
        assert "'mock'" not in source

    def test_unreachable_is_never_reported_as_ok(self):
        """A server-side failure envelope can never flip ok=True."""
        env = _fail(code="EXECUTION_FAILED", error="boom")
        assert env["ok"] is False
        # executor records what it is given
        with patch("servers.orchestrator.client.call_tool", return_value=env):
            result = executor.execute_step(
                {"id": "s1", "server": "core", "tool": "t", "payload": {},
                 "fallback_chain": ["core"]}
            )
        assert result["ok"] is False
