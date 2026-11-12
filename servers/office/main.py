"""
MCP Office Server - Administrasi Umum & Generator Naskah Dinas Bangda.

Menyediakan primitif DOCX/XLSX/PDF serta tool domain Kaskade Naskah Dinas
(Tier 1, 2, 3) secara terpisah dari modul legal_* untuk mencegah tool overload.
"""
import asyncio
from contextlib import asynccontextmanager
import json
import logging
import pathlib
from typing import Any, Dict, Optional
import uuid

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from servers.base import discover_tools, tool_registry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_OUTPUT_DIR = (_ROOT / "storage" / "naskah_dinas_output").resolve()
_SSE_SESSIONS: Dict[str, asyncio.Queue] = {}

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


@app.get("/files/{filename}")
async def download_output_file(filename: str):
    """Mengunduh berkas .docx atau .pdf hasil generasi di storage/naskah_dinas_output/."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Nama berkas tidak valid")
    target = (_OUTPUT_DIR / filename).resolve()
    if target.parent != _OUTPUT_DIR or not target.is_file():
        raise HTTPException(status_code=404, detail="Berkas tidak ditemukan")
    if target.suffix.lower() not in {".docx", ".pdf"}:
        raise HTTPException(status_code=403, detail="Tipe berkas tidak diizinkan")
    return FileResponse(path=str(target), filename=target.name)


@app.get("/sse")
async def mcp_sse_endpoint():
    """Endpoint MCP SSE transport untuk client seperti LibreChat (type: sse)."""
    session_id = uuid.uuid4().hex
    queue: asyncio.Queue = asyncio.Queue()
    _SSE_SESSIONS[session_id] = queue

    async def event_stream():
        try:
            yield f"event: endpoint\ndata: /messages/?session_id={session_id}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: message\ndata: {json.dumps(msg, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _SSE_SESSIONS.pop(session_id, None)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/messages/")
async def mcp_messages(request: Dict[str, Any], session_id: Optional[str] = Query(default=None)):
    """Endpoint MCP JSON-RPC (kompatibel REST langsung maupun SSE session)."""
    try:
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mcp-office-server", "version": "1.0.0"},
                },
            }
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            result = await tool_registry.execute_tool(tool_name, arguments)
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result.data, ensure_ascii=False)}]
                } if result.success else {
                    "error": {
                        "code": -32603,
                        "message": result.error or "Tool execution failed",
                        "data": {"error_code": result.error_code},
                    }
                },
            }
        elif method == "tools/list":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": tool_registry.get_all_definitions()},
            }
        else:
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }
    except Exception as exc:
        logger.error("MCP message error: %s", exc)
        response = {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32603, "message": str(exc)},
        }

    if session_id and session_id in _SSE_SESSIONS:
        await _SSE_SESSIONS[session_id].put(response)
    return response


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8017)

