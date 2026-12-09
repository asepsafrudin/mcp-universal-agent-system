"""Tes TASK-355 Fase C: ORCHESTRATOR_MCP_TRANSPORT + fallback in-process + RBAC domain."""
from __future__ import annotations

import os
import sys
from unittest.mock import patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from mcp_bridge import (  # noqa: E402
    MCP_DOMAIN_PREFIXES,
    get_dynamic_mcp_tools,
    get_mcp_transport_tools,
    get_transport_mode,
)


def test_transport_mode_default_inprocess():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("ORCHESTRATOR_MCP_TRANSPORT", None)
        assert get_transport_mode() == "inprocess"


def test_transport_mode_parses_mcp():
    with patch.dict(os.environ, {"ORCHESTRATOR_MCP_TRANSPORT": "mcp"}):
        assert get_transport_mode() == "mcp"


def test_mcp_transport_tools_empty_when_inprocess():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("ORCHESTRATOR_MCP_TRANSPORT", None)
        assert get_mcp_transport_tools("superadmin") == []


def test_mcp_transport_tools_built_for_mcp_mode():
    with patch.dict(os.environ, {"ORCHESTRATOR_MCP_TRANSPORT": "mcp"}):
        tools = get_mcp_transport_tools("superadmin")
    names = {getattr(tool, "name", "") for tool in tools}
    assert {"mcp-knowledge", "mcp-legal", "mcp-ula"}.issubset(names)


def test_mcp_transport_rbac_narrows_segment():
    # keluarga hanya boleh vane_search / vane_scrape_url (domain legal), bukan ula/knowledge.
    with patch.dict(os.environ, {"ORCHESTRATOR_MCP_TRANSPORT": "mcp"}):
        tools = get_mcp_transport_tools("keluarga")
    names = {getattr(tool, "name", "") for tool in tools}
    assert "mcp-legal" in names
    assert "mcp-ula" not in names
    assert "mcp-knowledge" not in names


def test_rbac_exclude_prefixes_narrows_inprocess_tools():
    before = {tool.name for tool in get_dynamic_mcp_tools("superadmin")}
    assert any(name.startswith(("legal_", "vane_", "ula_")) for name in before)

    after = {tool.name for tool in get_dynamic_mcp_tools("superadmin", exclude_prefixes=MCP_DOMAIN_PREFIXES)}
    assert not any(name.startswith(("legal_", "vane_", "ula_", "knowledge")) for name in after)