"""
MCP Core Server - Filesystem, Shell, System, Web, Security Tools

Auto-discovery tool registry with FastAPI + MCP protocol.
"""
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

from fastapi import FastAPI, Header, HTTPException
import json
import os
from pydantic import BaseModel

from servers.base import tool_registry, discover_tools
from servers.capability_guard import enforce_capability
from servers.security_primitives import install_http_hardening, scrub_sensitive_data

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Tool modules to auto-discover
TOOL_MODULES = [
    "servers.core.tools.file_read",
    "servers.core.tools.file_write",
    "servers.core.tools.file_list",
    "servers.core.tools.file_ops",
    "servers.core.tools.shell",
    "servers.core.tools.security",
    "servers.core.tools.web",
    "servers.core.tools.dev_tasks",
    "servers.core.tools.gdrive_index",
    "servers.core.tools.gdrive_ocr",
    "servers.core.tools.gdrive_tree",
]

# Tool eksekusi berisiko pada jalur HTTP mewajibkan kapabilitas admin_system.
TOOL_REQUIRED_CAPABILITY: dict[str, str] = {
    name: "admin_system"
    for name in (
        "run_tests",
        "run_lint",
        "apply_patch",
        "git_status",
        "git_commit",
        "gdrive_index_refresh",
        "gdrive_ocr_refresh",
        "gdrive_tree_refresh",
    )
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - discover tools on startup."""
    logger.info("Starting Core Server...")
    
    # Auto-discover tools
    discovered = await discover_tools(TOOL_MODULES)
    logger.info(f"Discovered {discovered} tools: {tool_registry.list_tools()}")
    
    yield
    
    logger.info("Shutting down Core Server...")


app = FastAPI(
    title="MCP Core Server",
    description="Filesystem, Shell, System, Web, Security Tools",
    version="1.0.0",
    lifespan=lifespan
)

# MED-A04: TrustedHost (anti DNS rebinding), CORS ketat, token bearer opsional.
install_http_hardening(app, server_id="core")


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
        "server": "core",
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
async def call_tool(
    request: ToolCallRequest,
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
):
    """Execute a tool by name with payload."""
    enforce_capability(request.tool, x_user_email, TOOL_REQUIRED_CAPABILITY, server_label="mcp-core")
    result = await tool_registry.execute_tool(request.tool, request.payload)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=scrub_sensitive_data(result.error) if result.error else None,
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
@app.post("/messages")
@app.post("/messages/")
async def mcp_messages(
    request: Dict[str, Any],
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
):
    """MCP JSON-RPC compatible endpoint for tool calls."""
    try:
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        
        if method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            enforce_capability(tool_name or "", x_user_email, TOOL_REQUIRED_CAPABILITY, server_label="mcp-core")
            
            result = await tool_registry.execute_tool(tool_name, arguments)
            
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                json.dumps(scrub_sensitive_data(result.data), ensure_ascii=False, default=str)
                                if result.success else scrub_sensitive_data(result.error)
                            )
                        }
                    ]
                } if result.success else {
                    "error": {
                        "code": -32603,
                        "message": scrub_sensitive_data(result.error or "Tool execution failed"),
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
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("MCP message error")
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {
                "code": -32603,
                "message": scrub_sensitive_data(str(e))[:500]
            }
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("MCP_BIND_HOST", "127.0.0.1"), port=8002)