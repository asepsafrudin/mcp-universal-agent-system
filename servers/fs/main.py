"""
MCP FS Server — toolset Octofs (8 tool) untuk AI coding agent.

Fallback Python = runtime produksi Rust (`mcp-rust-hub --module fs`).
Kontrak tool identik dengan baseline `servers/tests/baselines/fs.json`.
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from servers.base import tool_registry, discover_tools
from servers.security_primitives import install_http_hardening

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

INSTRUCTIONS = (
    "Octofs provides 8 filesystem/git tools tuned for AI coding agents: tree, read, "
    "write, edit, patch, search, find, and read-only git. Every path is sandboxed to "
    "ALLOWED_DIRECTORIES."
)

# Tool modules to auto-discover
TOOL_MODULES = [
    "servers.fs.tools.octofs",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - discover tools."""
    logger.info("Starting FS (octofs) Server...")

    discovered = await discover_tools(TOOL_MODULES)
    logger.info(f"Discovered {discovered} tools: {tool_registry.list_tools()}")

    yield

    logger.info("Shutting down FS (octofs) Server...")


app = FastAPI(
    title="MCP FS Server",
    description=INSTRUCTIONS,
    version="1.0.0",
    lifespan=lifespan
)

install_http_hardening(app, server_id="fs")


class ToolCallRequest(BaseModel):
    """Request model for tool calls."""
    tool: str
    payload: Dict[str, Any] = {}


class ToolCallResponse(BaseModel):
    """Response model for tool calls."""
    success: bool
    data: Any = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    context: Dict[str, Any] = {}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "server": "fs",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools()
    }


@app.get("/tools")
async def list_tools():
    """List all available tools with definitions."""
    return {
        "tools": tool_registry.get_all_definitions(),
        "count": len(tool_registry._tools)
    }


@app.get("/tools/{tool_name}")
async def get_tool_definition(tool_name: str):
    """Get a specific tool's definition."""
    tool = tool_registry.get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    return tool.tool_definition.to_dict()


@app.post("/tools/call", response_model=ToolCallResponse)
async def call_tool(request: ToolCallRequest):
    """Execute a tool by name with payload."""
    result = await tool_registry.execute_tool(request.tool, request.payload)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        error_code=result.error_code,
        context=result.context
    )


@app.get("/registry")
async def get_registry_info():
    """Get registry information."""
    return tool_registry.get_registry_info()


@app.post("/messages/")
async def mcp_messages(request: Dict[str, Any]):
    """MCP JSON-RPC compatible endpoint for tool calls."""
    method = request.get("method")
    params = request.get("params", {})
    request_id = request.get("id")
    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        result = await tool_registry.execute_tool(tool_name, arguments)
        if result.success:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"content": [{"type": "text", "text": str(result.data)}]}
            }
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": -32603,
                "message": result.error or "Tool execution failed",
                "data": {"error_code": result.error_code}
            }
        }
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": tool_registry.get_all_definitions()}
        }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": f"Method '{method}' not found"}
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8020)
