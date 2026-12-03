"""
Unit dan Integration Test untuk Universal MCP Stdio Runner (servers/stdio_runner.py).
"""
from typing import Any

from mcp.types import CallToolRequest, CallToolRequestParams, ListToolsRequest
import pytest
from servers.stdio_runner import tool_to_mcp_schema, create_stdio_server
from servers.base import BaseTool, ToolDefinition, ToolResult
from servers.base import tool_registry, discover_tools


@pytest.fixture(autouse=True)
def isolate_tool_registry():
    """Mengisolasi state tool_registry agar test stdio runner tidak bocor ke test suite lain."""
    saved_tools = dict(tool_registry._tools)
    tool_registry.clear()
    yield
    tool_registry._tools.clear()
    tool_registry._tools.update(saved_tools)


def test_tool_to_mcp_schema():
    raw_defn = {
        "name": "test_tool",
        "description": "Tool pengujian skema",
        "parameters": [
            {
                "name": "param_str",
                "type": "string",
                "description": "Parameter teks",
                "required": True,
            },
            {
                "name": "param_opt",
                "type": "integer",
                "description": "Parameter opsional",
                "required": False,
                "default": 10,
            },
            {
                "name": "param_arr",
                "type": "array",
                "description": "Parameter list",
                "required": False,
            },
        ],
    }

    schema = tool_to_mcp_schema(raw_defn)
    assert schema["name"] == "test_tool"
    assert schema["description"] == "Tool pengujian skema"
    props = schema["inputSchema"]["properties"]
    assert "param_str" in props
    assert props["param_str"]["type"] == "string"
    assert props["param_opt"]["default"] == 10
    assert props["param_arr"]["type"] == "array"
    assert schema["inputSchema"]["required"] == ["param_str"]


@pytest.mark.asyncio
async def test_create_stdio_server_instances():
    """Memverifikasi bahwa seluruh server modular dapat di-instantiate ke MCP Server."""
    servers_to_test = ["core", "memory", "knowledge", "skills", "office", "document"]

    for server_name in servers_to_test:
        server = create_stdio_server(server_name)
        assert server is not None
        assert server.name == f"mcp-{server_name}-server"


@pytest.mark.asyncio
async def test_stdio_runner_tool_listing():
    """Memverifikasi bahwa tool_registry yang ter-discover dapat dilisting via stdio handler."""
    # Reset registry dan discover tools dari memory server
    from servers.memory.main import TOOL_MODULES
    await discover_tools(TOOL_MODULES)
    assert len(tool_registry.list_tools()) >= 5

    server = create_stdio_server("memory")
    await server._tool_manager.list_tools() if hasattr(server, "_tool_manager") else []
    # Server memiliki registered handlers
    assert server.name == "mcp-memory-server"


@pytest.mark.asyncio
async def test_stdio_runner_lists_only_tools_owned_by_each_server():
    from servers.core.main import TOOL_MODULES as CORE_MODULES
    from servers.memory.main import TOOL_MODULES as MEMORY_MODULES

    await discover_tools(CORE_MODULES)
    await discover_tools(MEMORY_MODULES)

    core_server = create_stdio_server("core")
    memory_server = create_stdio_server("memory")
    core_result = await core_server.request_handlers[ListToolsRequest](
        ListToolsRequest(method="tools/list")
    )
    memory_result = await memory_server.request_handlers[ListToolsRequest](
        ListToolsRequest(method="tools/list")
    )

    import json
    from pathlib import Path

    manifest = json.loads(
        (Path(__file__).resolve().parents[2] / "config" / "modular-servers.json").read_text(encoding="utf-8")
    )
    expected = {s["id"]: s["expected_tools"] for s in manifest["servers"]}
    core_names = {tool.name for tool in core_result.root.tools}
    memory_names = {tool.name for tool in memory_result.root.tools}
    assert len(core_names) == expected["core"]
    assert len(memory_names) == expected["memory"]
    assert core_names.isdisjoint(memory_names)


@pytest.mark.asyncio
async def test_stdio_runner_rejects_call_to_tool_owned_by_another_server():
    from servers.core.main import TOOL_MODULES as CORE_MODULES
    from servers.memory.main import TOOL_MODULES as MEMORY_MODULES

    called = False

    class ForeignProbeTool(BaseTool):
        @property
        def tool_definition(self):
            return ToolDefinition(
                name="memory_scope_probe",
                description="Probe registry scope",
                parameters=[],
                returns="string",
            )

        async def execute(self, payload: dict[str, Any]) -> ToolResult:
            nonlocal called
            called = True
            return ToolResult.success("executed")

    ForeignProbeTool.__module__ = MEMORY_MODULES[0]

    await discover_tools(CORE_MODULES)
    tool_registry.register(ForeignProbeTool())
    core_server = create_stdio_server("core")
    result = await core_server.request_handlers[CallToolRequest](
        CallToolRequest(
            method="tools/call",
            params=CallToolRequestParams(name="memory_scope_probe", arguments={}),
        )
    )

    assert called is False
    assert "not found" in result.root.content[0].text.lower()


@pytest.mark.asyncio
async def test_stdio_runner_rejects_invalid_tool_arguments():
    from servers.core.main import TOOL_MODULES as CORE_MODULES

    await discover_tools(CORE_MODULES)
    core_server = create_stdio_server("core")
    result = await core_server.request_handlers[CallToolRequest](
        CallToolRequest(
            method="tools/call",
            params=CallToolRequestParams(name="read_file", arguments={}),
        )
    )

    assert result.root.isError is True
    assert "validation error" in result.root.content[0].text.lower()


@pytest.mark.asyncio
async def test_stdio_runner_returns_tool_failures_as_mcp_errors():
    class FailingProbeTool(BaseTool):
        @property
        def tool_definition(self):
            return ToolDefinition(
                name="stdio_error_probe",
                description="Probe error response",
                parameters=[],
                returns="string",
            )

        async def execute(self, payload: dict[str, Any]) -> ToolResult:
            return ToolResult.failure(
                "Rejected token=abc123secret",
                "TEST_FAILURE",
            )

    FailingProbeTool.__module__ = "servers.core.tools.file_read"
    tool_registry.register(FailingProbeTool())
    core_server = create_stdio_server("core")
    result = await core_server.request_handlers[CallToolRequest](
        CallToolRequest(
            method="tools/call",
            params=CallToolRequestParams(name="stdio_error_probe", arguments={}),
        )
    )

    error_text = result.root.content[0].text
    assert result.root.isError is True
    assert "<REDACTED>" in error_text
    assert "abc123secret" not in error_text


@pytest.mark.asyncio
async def test_stdio_runner_redacts_unhandled_exception_from_response_and_log(caplog):
    class ExplodingProbeTool(BaseTool):
        @property
        def tool_definition(self):
            return ToolDefinition(
                name="stdio_exception_probe",
                description="Probe exception response",
                parameters=[],
                returns="string",
            )

        async def execute(self, payload: dict[str, Any]) -> ToolResult:
            return ToolResult.success()

        async def __call__(self, payload: dict[str, Any]) -> ToolResult:
            raise RuntimeError("token=abc123secret")

    ExplodingProbeTool.__module__ = "servers.core.tools.file_read"
    tool_registry.register(ExplodingProbeTool())
    core_server = create_stdio_server("core")
    result = await core_server.request_handlers[CallToolRequest](
        CallToolRequest(
            method="tools/call",
            params=CallToolRequestParams(name="stdio_exception_probe", arguments={}),
        )
    )

    error_text = result.root.content[0].text
    assert result.root.isError is True
    assert "<REDACTED>" in error_text
    assert "abc123secret" not in error_text
    assert "abc123secret" not in caplog.text
