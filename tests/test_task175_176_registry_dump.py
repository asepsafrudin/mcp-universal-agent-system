"""
Tests for TASK-175 (registry name consistency) & TASK-176 (tool_dump profiles).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

from execution.tool_dump import (
    CODING_DUMP_TOOLS,
    filter_dumped_tools,
    get_dump_profile,
    should_dump_tool,
)

CODE_AGENT = Path("/home/aseps/MCP/core/mcp-unified/agents/profiles/code_agent.py")


# ---------- TASK-175 ----------
def test_code_agent_no_stale_semantic_names():
    src = CODE_AGENT.read_text(encoding="utf-8")
    for stale in ('"semantic_analyze"', '"semantic_find_references"', '"semantic_get_context"'):
        assert stale not in src


def test_code_agent_uses_registered_semantic_names():
    src = CODE_AGENT.read_text(encoding="utf-8")
    for good in ('"semantic_analyze_file"', '"find_references"', '"get_code_context"'):
        assert good in src


# ---------- TASK-176 ----------
def test_coding_profile_advertises_coding_tools(monkeypatch):
    monkeypatch.setenv("MCP_TOOL_DUMP_PROFILE", "fullstack")
    assert get_dump_profile() == "coding"
    assert should_dump_tool("run_tests") is True
    assert should_dump_tool("build_and_lint") is True
    assert should_dump_tool("edit_file_patch") is True
    assert should_dump_tool("whatsapp_get_status") is False


def test_ide_core_profile_unchanged(monkeypatch):
    monkeypatch.setenv("MCP_TOOL_DUMP_PROFILE", "ide-core")
    assert get_dump_profile() == "ide-core"
    assert should_dump_tool("run_tests") is False  # not in ide-core set
    assert should_dump_tool("memory_search") is True


def test_full_profile_dumps_everything(monkeypatch):
    monkeypatch.setenv("MCP_TOOL_DUMP_PROFILE", "full")
    assert should_dump_tool("anything_at_all") is True


def test_filter_dumped_tools_coding(monkeypatch):
    monkeypatch.setenv("MCP_TOOL_DUMP_PROFILE", "coding")
    infos = [{"name": "run_tests"}, {"name": "whatsapp_get_status"}]
    kept = [i["name"] for i in filter_dumped_tools(infos)]
    assert kept == ["run_tests"]


def test_coding_set_contains_key_runners():
    for required in ("run_tests", "build_and_lint", "dependency_install", "edit_file_patch", "fullstack_run"):
        assert required in CODING_DUMP_TOOLS
