"""
Unit tests for OpenHands Antigravity Bridge (TASK-124 + hardening TASK-165).

Covers the context resolver, the markdown formatter (including the
anti-deception banner), and the Mode B fail-fast / MAF behavior introduced by
TASK-165. The Mode B tests intentionally avoid touching a real Docker daemon.
"""
import sys
import tempfile
from pathlib import Path

# Add project roots to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

import pytest

from integrations.openhands.context import get_antigravity_context
from integrations.openhands.formatter import (
    OpenHandsArtifactFormatter,
    OpenHandsTaskReport,
)
from integrations.openhands import bridge as bridge_module
from integrations.openhands.bridge import OpenHandsAntigravityBridge


@pytest.fixture
def temp_brain_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


def test_context_resolution(temp_brain_dir, monkeypatch):
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "test-conv-123")
    ctx = get_antigravity_context(workspace_dir="/home/aseps/MCP")
    assert ctx.conversation_id == "test-conv-123"
    assert ctx.workspace_dir == Path("/home/aseps/MCP")


def test_formatter_docker_success_banner():
    """A SUCCESS from the Docker sandbox may claim sandbox verification."""
    report = OpenHandsTaskReport(
        task_id="task-test01",
        title="Refactor Database Models",
        status="SUCCESS",
        prompt="Refactor User model to use UUID primary keys.",
        summary="Model updated and migrations created successfully.",
        started_at="2026-08-28T10:00:00Z",
        completed_at="2026-08-28T10:00:15Z",
        duration_seconds=15.2,
        files_created=["/home/aseps/MCP/models/user.py"],
        files_modified=["/home/aseps/MCP/database.py"],
        diff_content="--- a/database.py\n+++ b/database.py\n@@ -1,3 +1,4 @@\n+import uuid",
        steps_executed=[
            {"action": "Inspect Schema", "description": "Checked existing tables", "status": "DONE"}
        ],
        raw_logs="[OpenHands] Task completed successfully.",
        execution_mode="docker",
    )

    markdown = OpenHandsArtifactFormatter.render_markdown_artifact(report)
    assert "# 🤖 OpenHands Execution Report: Refactor Database Models" in markdown
    assert "task-test01" in markdown
    assert "[!TIP]" in markdown
    assert "OpenHands Docker sandbox" in markdown
    assert "user.py" in markdown
    assert "```diff" in markdown
    assert "flowchart TD" in markdown

    chat_summary = OpenHandsArtifactFormatter.render_chat_summary(report)
    assert "OpenHands Autonomous Coding: 🟢 **COMPLETED**" in chat_summary
    assert "user.py" in chat_summary


def test_formatter_skipped_is_not_a_success_claim():
    """TASK-165: a SKIPPED run must never render a sandbox-verified success claim."""
    report = OpenHandsTaskReport(
        task_id="task-skip",
        title="Skipped Task",
        status="SKIPPED",
        prompt="do something",
        summary="skipped",
        started_at="2026-08-28T10:00:00Z",
        execution_mode="skipped",
        error_message="Prasyarat eksekusi tidak terpenuhi: Docker daemon",
    )
    markdown = OpenHandsArtifactFormatter.render_markdown_artifact(report)
    assert "⚪ **SKIPPED**" in markdown
    assert "[!WARNING]" in markdown
    assert "Sandbox" not in markdown  # must not claim sandbox verification
    assert OpenHandsArtifactFormatter.format_status_badge("SKIPPED") == "⚪ **SKIPPED**"


@pytest.mark.asyncio
async def test_mode_b_skipped_without_prerequisites(monkeypatch):
    """TASK-165 regression: no prerequisites => SKIPPED, never a fake SUCCESS."""
    monkeypatch.setattr(bridge_module, "is_docker_running", lambda: False)
    monkeypatch.setattr(bridge_module, "pick_reachable_registry", lambda: None)
    for key in ("LLM_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(OpenHandsAntigravityBridge, "_get_maf_agent", lambda self: None)

    bridge = OpenHandsAntigravityBridge()
    result = await bridge.execute_task(
        prompt="do something",
        title="Skip Test",
        conversation_id="test-skip-conv",
    )

    assert result["status"] == "SKIPPED"
    assert result["status"] not in ("SUCCESS", "COMPLETED")
    assert "Prasyarat" in (result["report"].error_message or "")
    assert result["report"].execution_mode == "skipped"

    # The removed deception inserted two synthetic steps; ensure they are gone.
    actions = [step.get("action") for step in result["report"].steps_executed]
    assert "Context Initialization" not in actions
    assert "Task Inspection" not in actions


@pytest.mark.asyncio
async def test_mode_b_delegates_to_maf_when_available(monkeypatch):
    """TASK-165 option A: when Docker is unavailable but MAF exists, run MAF in-process."""

    class _FakeMAF:
        async def execute_task(self, prompt, title=None, timeout_seconds=300):
            return {"status": "COMPLETED", "chat_summary": "did work"}

    monkeypatch.setattr(bridge_module, "is_docker_running", lambda: False)
    monkeypatch.setattr(bridge_module, "pick_reachable_registry", lambda: None)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(OpenHandsAntigravityBridge, "_get_maf_agent", lambda self: _FakeMAF())

    bridge = OpenHandsAntigravityBridge()
    result = await bridge.execute_task(prompt="do", title="MAF Test", conversation_id="test-maf-conv")

    assert result["status"] == "SUCCESS"
    assert result["report"].execution_mode == "maf"


@pytest.mark.asyncio
async def test_mode_b_maf_failure_is_reported_failed(monkeypatch):
    """A MAF failure must surface as FAILED, not SUCCESS."""

    class _FakeMAF:
        async def execute_task(self, prompt, title=None, timeout_seconds=300):
            return {"status": "FAILED", "error": "boom"}

    monkeypatch.setattr(bridge_module, "is_docker_running", lambda: False)
    monkeypatch.setattr(bridge_module, "pick_reachable_registry", lambda: None)
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(OpenHandsAntigravityBridge, "_get_maf_agent", lambda self: _FakeMAF())

    bridge = OpenHandsAntigravityBridge()
    result = await bridge.execute_task(prompt="do", title="MAF Fail", conversation_id="test-maf-fail")

    assert result["status"] == "FAILED"
    assert "boom" in (result["report"].error_message or "")
