"""
E2E tests for TASK-172: FullstackAgenticWorkflow wiring + `fullstack_run` MCP tool.

LLM calls are avoided by patching the four agent factories with deterministic fakes.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from servers.orchestrator.workflows import fullstack_graph as fg
from servers.orchestrator.workflows.fullstack_agents import semif_validation_gate
from execution.tools.fullstack_tools import fullstack_run


class _FakeAgent:
    def __init__(self, out: str):
        self._out = out

    def run(self, prompt):  # noqa: ANN001
        return self._out


def _patch_agents(monkeypatch):
    monkeypatch.setattr(fg, "create_architect_agent", lambda model=None: _FakeAgent("BLUEPRINT " + "x" * 120))
    monkeypatch.setattr(fg, "create_backend_agent", lambda model=None: _FakeAgent("backend files created"))
    monkeypatch.setattr(fg, "create_frontend_agent", lambda model=None: _FakeAgent("frontend files created"))
    monkeypatch.setattr(fg, "create_qa_agent", lambda model=None: _FakeAgent("QA passed"))


def test_semif_validation_gate():
    assert semif_validation_gate("too short") is False
    assert semif_validation_gate("A" * 60) is True
    assert semif_validation_gate("THIS CONTAINS <placeholder> " + "y" * 60) is False


def test_workflow_runs_all_phases(monkeypatch):
    _patch_agents(monkeypatch)
    wf = fg.FullstackAgenticWorkflow(model=object())
    state = wf.execute_workflow("Build a demo app with a user CRUD API")
    assert state.current_phase == "DONE"
    assert state.blueprint.startswith("BLUEPRINT")
    assert state.recent_errors == []
    for phase in ("ARCHITECT", "BACKEND", "FRONTEND", "QA"):
        assert phase in state.phase_metrics


def test_fullstack_run_tool_dry_run():
    res = json.loads(fullstack_run(task_description="Build a demo app with a user API", dry_run=True))
    assert res["status"] == "dry_run"
    assert res["phases"][0] == "ARCHITECT"


def test_fullstack_run_tool_rejects_short_task():
    res = json.loads(fullstack_run(task_description="hi"))
    assert res["status"] == "rejected"


def test_fullstack_run_tool_executes_with_patched_agents(monkeypatch):
    _patch_agents(monkeypatch)
    res = json.loads(fullstack_run(task_description="Build a demo app with a user CRUD API"))
    assert res["status"] == "ok"
    assert res["current_phase"] == "DONE"
    assert res["errors"] == []


def test_qa_phase_wired_to_run_tests():
    # 172-D: fase QA memakai tool Wave 1 `run_tests`
    from servers.orchestrator.workflows import tool_bindings as tb

    assert hasattr(tb, "run_tests")
    agents_src = Path("/home/aseps/MCP/servers/orchestrator/workflows/fullstack_agents.py").read_text(encoding="utf-8")
    graph_src = Path("/home/aseps/MCP/servers/orchestrator/workflows/fullstack_graph.py").read_text(encoding="utf-8")
    assert "run_tests" in agents_src  # agent QA memakai run_tests
    assert "run_tests" in graph_src   # prompt fase QA menyebut run_tests
