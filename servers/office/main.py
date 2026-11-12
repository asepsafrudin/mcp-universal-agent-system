"""
MCP Office Server - Administrasi Umum & Generator Naskah Dinas Bangda.

Menyediakan primitif DOCX/XLSX/PDF serta tool domain Kaskade Naskah Dinas
(Tier 1, 2, 3) secara terpisah dari modul legal_* untuk mencegah tool overload.
"""
from contextlib import asynccontextmanager
import logging
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from servers.base import discover_tools, tool_registry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOOL_MODULES = [
    "servers.office.tools.office_primitives",
    "servers.office.tools.naskah_dinas_tools",
    "servers.office.tools.reference_lookup_tools",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle server: auto-discovery office & naskah dinas tools."""
    logger.info("Starting MCP Office Server...")
    discovered = await discover_tools(TOOL_MODULES)
    logger.info("Discovered %s tools: %s", discovered, tool_registry.list_tools())
    yield
    logger.info("Shutting down MCP Office Server...")


app = FastAPI(
    title="MCP Office Server",
    description="Modular MCP server untuk administrasi perkantoran dan Naskah Dinas Ditjen Bina Bangda",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ToolCallRequest(BaseModel):
    """Payload permintaan eksekusi tool."""
    tool: str
    payload: Dict[str, Any] = {}


class ToolCallResponse(BaseModel):
    """Respons standar eksekusi tool."""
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
        "server": "office",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools(),
    }


@app.get("/tools")
async def list_tools():
    """Daftar seluruh tool beserta definisi skemanya."""
    return {
        "tools": tool_registry.get_all_definitions(),
        "count": len(tool_registry._tools),
    }


@app.get("/tools/{tool_name}")
async def get_tool_definition(tool_name: str):
    """Definisi skema untuk satu tool."""
    tool = tool_registry.get_tool(tool_name)
    if not tool:
        raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
    return tool.tool_definition.to_dict()


@app.post("/tools/call", response_model=ToolCallResponse)
async def call_tool(request: ToolCallRequest):
    """Eksekusi tool berdasarkan nama dan payload."""
    result = await tool_registry.execute_tool(request.tool, request.payload)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        error_code=result.error_code,
        context=result.context,
    )


@app.post("/messages/")
async def mcp_messages(request: Dict[str, Any]):
    """Endpoint MCP JSON-RPC kompatibel untuk multi-client."""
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
                    "content": [{"type": "text", "text": str(result.data)}]
                } if result.success else {
                    "error": {
                        "code": -32603,
                        "message": result.error or "Tool execution failed",
                        "data": {"error_code": result.error_code},
                    }
                },
            }
        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": tool_registry.get_all_definitions()},
            }
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"Method '{method}' not found"},
        }
    except Exception as exc:
        logger.error("MCP message error: %s", exc)
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32603, "message": str(exc)},
        }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8017)

