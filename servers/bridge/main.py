"""
MCP Bridge Server - External integrations

Gmail, Telegram, Gemini, Vision and MikroTik adapters with redaction-first
credential management. Secrets are never logged or returned.

Auto-discovery tool registry with FastAPI + MCP protocol.
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from servers.bridge.tools.bridge_status import _static_status
from servers.bridge.tools import credentials as creds
from servers.base import tool_registry, discover_tools

# Configure logging
logging.basicConfig(level=logging.INFO)

# Redact credential material from ALL log records (root + handlers) and quiet
# noisy HTTP loggers, which would otherwise print token-bearing URLs.
creds.install_log_redaction()

logger = logging.getLogger(__name__)

# Tool modules to auto-discover
TOOL_MODULES = [
    "servers.bridge.tools.bridge_status",
    "servers.bridge.tools.bridge_gemini",
    "servers.bridge.tools.bridge_telegram",
    "servers.bridge.tools.bridge_gmail",
    "servers.bridge.tools.bridge_vision",
    "servers.bridge.tools.bridge_mikrotik",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - discover tools and report provider readiness."""
    logger.info("Starting Bridge Server...")

    status = _static_status()
    ready = [p for p, s in status["providers"].items() if s["configured"]]
    logger.info("Configured providers: %s", ready)
    if status["conflicts"]:
        logger.warning("Credential conflicts detected (highest-precedence wins): %s", status["conflicts"])

    discovered = await discover_tools(TOOL_MODULES)
    logger.info(f"Discovered {discovered} tools: {tool_registry.list_tools()}")

    yield

    logger.info("Shutting down Bridge Server...")


app = FastAPI(
    title="MCP Bridge Server",
    description="External integrations: Gmail, Telegram, Gemini, Vision, MikroTik",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        "server": "bridge",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools()
    }


@app.get("/providers")
async def providers():
    """Report masked credential status for every provider (no secret values)."""
    return _static_status()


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


@app.get("/tools/{tool_name}/stats")
async def get_tool_stats(tool_name: str):
    """Get execution statistics for a tool."""
    tool = tool_registry.get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    return tool.get_stats()


@app.get("/registry")
async def get_registry_info():
    """Get registry information."""
    return tool_registry.get_registry_info()


# MCP Protocol compatible endpoints
@app.post("/messages/")
async def mcp_messages(request: Dict[str, Any]):
    """MCP JSON-RPC compatible endpoint for tool calls."""
    try:
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})

            result = await tool_registry.execute_tool(tool_name, arguments)

            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": str(result.data) if result.success else result.error
                        }
                    ]
                } if result.success else {
                    "error": {
                        "code": -32603,
                        "message": result.error or "Tool execution failed",
                        "data": {"error_code": result.error_code}
                    }
                }
            }
        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "tools": tool_registry.get_all_definitions()
                }
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32601,
                    "message": f"Method '{method}' not found"
                }
            }
    except Exception as e:
        logger.error(f"MCP message error: {e}")
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {
                "code": -32603,
                "message": str(e)
            }
        }


if __name__ == "__main__":
    import os

    import uvicorn
    uvicorn.run(app, host=os.environ.get("MCP_BIND_HOST", "127.0.0.1"), port=8008)
