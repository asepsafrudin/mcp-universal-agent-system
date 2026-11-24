"""
MCP Legal & Research Server — Analisis Regulasi, Harmonisasi, & Riset Hukum.

Menyediakan perkakas modular MCP untuk riset hukum Indonesia (Vane AI Search),
validasi kewenangan daerah (UU 23/2014), uji kepatuhan hierarki (UU 12/2011),
matriks e-harmonisasi, dan formulasi Legal Opinion IRAC.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hmac
import json
import logging
import os
from typing import Any, Dict, List, Optional
import uuid

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from servers.base import discover_tools, tool_registry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_SSE_SESSIONS: Dict[str, asyncio.Queue] = {}

TOOL_MODULES = [
    "servers.legal.tools.research_tools",
    "servers.legal.tools.verification_tools",
    "servers.legal.tools.dim_audit_tools",
    "servers.legal.tools.bphn_tools",
]

INSTRUCTIONS = (
    "Server MCP Legal & Research Ditjen Bina Pembangunan Daerah. "
    "Menyediakan perkakas riset regulasi real-time (vane_search, vane_legal_search, vane_deep_research, "
    "vane_scrape_url via Lightpanda V8, vane_7pillars_analyze), "
    "analisis kepatuhan hukum perundang-undangan (legal_verify_jurisdiction, legal_verify_hierarchy, "
    "legal_harmonization_matrix, legal_opinion_irac), evaluasi baku 6 dimensi BPHN No. PHN-HN.01.03-07 "
    "(legal_evaluate_bphn_6d), serta audit forensik & komparasi DIM RUU "
    "(legal_audit_dim_docx, legal_compare_dim_versions)."
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle server: auto-discovery perkakas riset dan analisis hukum."""
    logger.info("Memulai MCP Legal Server...")
    tool_registry.clear()
    discovered = await discover_tools(TOOL_MODULES)
    logger.info("Berhasil mendaftarkan %d tools legal: %s", discovered, tool_registry.list_tools())
    yield
    logger.info("Menghentikan MCP Legal Server...")
    tool_registry.clear()


app = FastAPI(
    title="MCP Legal & Research Server",
    description="Modular MCP server untuk riset dan verifikasi hukum perundang-undangan Ditjen Bina Bangda",
    version="1.0.0",
    lifespan=lifespan,
)

_DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:3080",
    "http://localhost:3080",
    "http://127.0.0.1:8107",
    "http://localhost:8107",
    "https://satria.supd2.net",
]
_cors_env = os.environ.get("LEGAL_CORS_ORIGINS", "").strip()
_ALLOWED_ORIGINS = [o.strip() for o in _cors_env.split(",") if o.strip()] if _cors_env else _DEFAULT_CORS_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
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


def _verify_bearer_token(authorization: Optional[str]) -> None:
    """Validasi Bearer token bila LEGAL_MCP_TOKEN dikonfigurasi."""
    expected = os.environ.get("LEGAL_MCP_TOKEN", "").strip()
    if not expected:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token wajib disertakan")
    provided = authorization.split(" ", 1)[1].strip()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Bearer token tidak valid")


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "server": "legal",
        "port": 8019,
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
async def call_tool(
    request: ToolCallRequest,
    authorization: Optional[str] = Header(default=None),
):
    """Eksekusi tool berdasarkan nama dan payload (Direct REST format)."""
    _verify_bearer_token(authorization)
    result = await tool_registry.execute_tool(request.tool, request.payload)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        error_code=result.error_code,
        context=result.context,
    )


def _tool_to_mcp_schema(defn: Dict[str, Any]) -> Dict[str, Any]:
    """Konversi definisi tool internal menjadi format MCP Tool (inputSchema JSON Schema)."""
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for param in defn.get("parameters", []):
        name = param.get("name")
        if not name:
            continue
        prop: Dict[str, Any] = {
            "type": param.get("type", "string"),
            "description": param.get("description", ""),
        }
        if prop["type"] == "array":
            prop["items"] = param.get("items") or {"type": "string"}
        if param.get("default") is not None:
            prop["default"] = param["default"]
        properties[name] = prop
        if param.get("required"):
            required.append(name)

    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": properties,
    }
    if required:
        input_schema["required"] = required

    return {
        "name": defn["name"],
        "description": defn.get("description", ""),
        "inputSchema": input_schema,
    }


@app.get("/sse")
async def mcp_sse_endpoint(authorization: Optional[str] = Header(default=None)):
    """Endpoint MCP SSE transport untuk klien seperti LibreChat / Satria MCP (type: sse)."""
    _verify_bearer_token(authorization)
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


@app.post("/messages")
@app.post("/messages/")
async def mcp_messages(
    request: Dict[str, Any],
    session_id: Optional[str] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
):
    """Endpoint MCP JSON-RPC 2.0 (kompatibel REST langsung maupun sesi streaming SSE)."""
    _verify_bearer_token(authorization)
    try:
        method = request.get("method")
        msg_id = request.get("id")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "mcp-legal-server", "version": "1.0.0"},
                    "instructions": INSTRUCTIONS,
                },
            }
        elif method == "notifications/initialized":
            return Response(status_code=204)
        elif method == "tools/list":
            definitions = tool_registry.get_all_definitions()
            tools_list = [_tool_to_mcp_schema(d) for d in definitions]
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"tools": tools_list},
            }
        elif method == "tools/call":
            params = request.get("params", {})
            name = params.get("name")
            arguments = params.get("arguments", {})

            result = await tool_registry.execute_tool(name, arguments)
            if not result.success:
                resp = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error executing tool '{name}': {result.error}"}],
                        "isError": True,
                    },
                }
            else:
                if isinstance(result.data, (dict, list)):
                    text_content = json.dumps(result.data, ensure_ascii=False, indent=2)
                else:
                    text_content = str(result.data)

                resp = {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "content": [{"type": "text", "text": text_content}],
                        "isError": False,
                    },
                }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }

        # Jika ada sesi SSE aktif yang cocok, salurkan ke event stream
        if session_id and session_id in _SSE_SESSIONS:
            await _SSE_SESSIONS[session_id].put(resp)

        return resp
    except Exception as exc:
        logger.exception("Kesalahan pemrosesan pesan JSON-RPC: %s", exc)
        return {
            "jsonrpc": "2.0",
            "id": request.get("id"),
            "error": {"code": -32603, "message": f"Internal server error: {exc}"},
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("servers.legal.main:app", host="127.0.0.1", port=8019, reload=False)
