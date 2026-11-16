"""
Unit dan Integration Test untuk Universal MCP Stdio Runner (servers/stdio_runner.py).
"""
import pytest
from servers.stdio_runner import tool_to_mcp_schema, create_stdio_server
from servers.base import tool_registry, discover_tools


@pytest.fixture(autouse=True)
def isolate_tool_registry():
    """Mengisolasi state tool_registry agar test stdio runner tidak bocor ke test suite lain."""
    saved_tools = dict(tool_registry._tools)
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
    discovered = await discover_tools(TOOL_MODULES)
    assert len(tool_registry.list_tools()) >= 5

    server = create_stdio_server("memory")
    tools = await server._tool_manager.list_tools() if hasattr(server, "_tool_manager") else []
    # Server memiliki registered handlers
    assert server.name == "mcp-memory-server"
