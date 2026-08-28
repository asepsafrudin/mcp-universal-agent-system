"""
Unit tests for OpenHands Antigravity Bridge (TASK-124).
Tests context resolver, markdown artifact formatter, bridge execution, and MCP tools.
"""
import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Add project roots to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

import pytest

from integrations.openhands.context import (
    AntigravityContext,
    get_antigravity_context,
)
from integrations.openhands.formatter import (
    OpenHandsArtifactFormatter,
    OpenHandsTaskReport,
)
from integrations.openhands.bridge import (
    OpenHandsAntigravityBridge,
)
from integrations.openhands.tools import (
    openhands_run_task,
    openhands_get_artifact,
    openhands_list_runs,
)


@pytest.fixture
def temp_brain_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


def test_context_resolution(temp_brain_dir, monkeypatch):
    monkeypatch.setenv("ANTIGRAVITY_CONVERSATION_ID", "test-conv-123")
    ctx = get_antigravity_context(workspace_dir="/home/aseps/MCP")
    assert ctx.conversation_id == "test-conv-123"
    assert ctx.workspace_dir == Path("/home/aseps/MCP")


def test_formatter_markdown_output():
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
    )

    markdown = OpenHandsArtifactFormatter.render_markdown_artifact(report)
    assert "# 🤖 OpenHands Execution Report: Refactor Database Models" in markdown
    assert "task-test01" in markdown
    assert "[!TIP]" in markdown
    assert "user.py" in markdown
    assert "```diff" in markdown
    assert "flowchart TD" in markdown

    chat_summary = OpenHandsArtifactFormatter.render_chat_summary(report)
    assert "OpenHands Autonomous Coding: 🟢 **COMPLETED**" in chat_summary
    assert "user.py" in chat_summary


@pytest.mark.asyncio
async def test_bridge_execution_and_tools():
    conv_id = "test-bridge-session-999"
    result = await openhands_run_task(
        prompt="Audit dependencies in core/mcp-unified",
        title="Dependency Audit Task",
        conversation_id=conv_id,
        sync_to_walkthrough=True,
    )

    assert result["status"] in ("SUCCESS", "COMPLETED")
    assert result["task_id"].startswith("task-")
    assert Path(result["artifact_path"]).exists()

    # Test artifact retrieval tool
    artifact_res = await openhands_get_artifact(
        task_id=result["task_id"],
        conversation_id=conv_id,
    )
    assert artifact_res["found"] is True
    assert "Dependency Audit Task" in artifact_res["content"]

    # Test list runs tool
    runs = await openhands_list_runs()
    assert len(runs) >= 1
    assert any(r["task_id"] == result["task_id"] for r in runs)
