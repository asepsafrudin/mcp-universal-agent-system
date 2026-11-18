"""
MCP Decision Server — ML-based task routing & triage

Routing uses a trained TF-IDF + LogisticRegression model (measured, not faked).
Risk, priority and fallback selection are deterministic so the safety-relevant
parts stay auditable. When the model cannot be loaded the server says so
explicitly (`degraded: true`) instead of silently substituting rules.

Auto-discovery tool registry with FastAPI + MCP protocol.
"""
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from servers.decision.ml import classifier
from servers.base import tool_registry, discover_tools

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Tool modules to auto-discover
TOOL_MODULES = [
    "servers.decision.tools.decision_classify",
    "servers.decision.tools.decision_route",
    "servers.decision.tools.decision_priority",
    "servers.decision.tools.decision_fallback",
    "servers.decision.tools.decision_model",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - preflight the model, then discover tools."""
    logger.info("Starting Decision Server...")

    # Preflight: ensure a trained model exists (train on first boot if needed).
    # This is a real check — if training fails the error is logged loudly, and
    # every subsequent routing call is marked degraded.
    try:
        status = classifier.ensure_ready()
        ev = status.get("evaluation") or {}
        if status.get("ml_available"):
            logger.info(
                "Decision model ready: %s v%s | cv_accuracy=%s | latency=%sms",
                status.get("model_name"), status.get("model_version"),
                ev.get("cv_accuracy"), status.get("inference_latency_ms"),
            )
        else:
            logger.warning(
                "Decision model NOT available — routing will run degraded "
                "(rule_based_fallback). reason=%s", status.get("load_error"),
            )
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Decision model preflight failed: %s. Server will start degraded; "
            "every routing response carries degraded=true until fixed.", exc
        )

    discovered = await discover_tools(TOOL_MODULES)
    logger.info(f"Discovered {discovered} tools: {tool_registry.list_tools()}")

    yield

    logger.info("Shutting down Decision Server...")


app = FastAPI(
    title="MCP Decision Server",
    description="ML-based task routing, risk triage and fallback selection",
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
    """Health check endpoint — reports whether the ML model is actually serving."""
    status = classifier.model_status()
    return {
        "status": "ok" if status.get("ml_available") else "degraded",
        "server": "decision",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools(),
        "ml_available": status.get("ml_available"),
        "model_version": status.get("model_version"),
        "cv_accuracy": (status.get("evaluation") or {}).get("cv_accuracy"),
    }


@app.get("/model")
async def model_info():
    """Honest model metadata: identity, measured metrics, load state."""
    return classifier.model_status()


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
    uvicorn.run(app, host=os.environ.get("MCP_BIND_HOST", "127.0.0.1"), port=8009)
