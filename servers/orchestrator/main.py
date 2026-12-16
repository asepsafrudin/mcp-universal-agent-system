"""
MCP Orchestrator Server — multi-server task execution

Plans tasks with the Decision Server's ML router, then executes them across the
modular servers with retries and the decision layer's fallback chain.

Fail-fast philosophy (TASK-143): there are no mock objects and no silent
fallbacks. A missing dependency is reported through /health and through every
planning call — never replaced by an empty result that could pass for success.

Auto-discovery tool registry with FastAPI + MCP protocol.
"""
import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from servers.orchestrator import client, config, executor
from servers.base import tool_registry, discover_tools
from servers.security_primitives import install_http_hardening

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Tool modules to auto-discover
TOOL_MODULES = [
    "servers.orchestrator.tools.orchestrator_status",
    "servers.orchestrator.tools.orchestrator_plan",
    "servers.orchestrator.tools.orchestrator_execute",
    "servers.orchestrator.tools.task_manager_tools",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - dependency preflight, then tool discovery."""
    logger.info("Starting Orchestrator Server...")

    try:
        report = await asyncio.to_thread(executor.preflight)
        if report.get("ok"):
            logger.info(
                "Preflight OK — hard dependency '%s' reachable; %d/%d servers up",
                report.get("hard_dependency"),
                len(report.get("reachable_servers", [])),
                len(report.get("reachable_servers", [])) + len(report.get("unreachable_servers", [])),
            )
        else:
            unreachable = report.get("unreachable_servers", [])
            logger.critical(
                "Preflight FAILED — hard dependency '%s' unreachable. Planning will "
                "return an explicit error. Unreachable: %s",
                report.get("hard_dependency"), unreachable,
            )
            if config.REQUIRE_DEPS:
                raise RuntimeError(
                    f"ORCH_REQUIRE_DEPS is set and hard dependency "
                    f"'{report.get('hard_dependency')}' is unreachable"
                )
    except RuntimeError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("Preflight check errored: %s", exc)

    discovered = await discover_tools(TOOL_MODULES)
    logger.info(f"Discovered {discovered} tools: {tool_registry.list_tools()}")

    yield

    logger.info("Shutting down Orchestrator Server...")


def _hard_dependency_ready() -> bool:
    """Check only the Decision dependency required for orchestrator planning."""
    return bool(client.health(config.PLANNING_DEPENDENCY).get("reachable"))


app = FastAPI(
    title="MCP Orchestrator Server",
    description="Multi-server task execution with planning, retry and fallback",
    version="1.0.0",
    lifespan=lifespan
)

install_http_hardening(
    app,
    server_id="orchestrator",
    readiness_check=_hard_dependency_ready,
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
    """Lightweight health check for the hard dependency required by planning."""
    dependency = config.PLANNING_DEPENDENCY
    report = await asyncio.to_thread(client.health, dependency)
    reachable = bool(report.get("reachable"))
    return {
        "status": "ok" if reachable else "degraded",
        "server": "orchestrator",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools(),
        "hard_dependency": dependency,
        "hard_dependency_reachable": reachable,
        "reachable_servers": [dependency] if reachable else [],
        "unreachable_servers": [] if reachable else [dependency],
    }


@app.get("/dependencies")
async def dependencies():
    """Full dependency preflight report."""
    return await asyncio.to_thread(executor.preflight)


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
    uvicorn.run(app, host=os.environ.get("MCP_BIND_HOST", "127.0.0.1"), port=8010)
