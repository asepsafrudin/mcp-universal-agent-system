"""
MCP Office Server - Administrasi Umum & Generator Naskah Dinas Bangda.

Menyediakan primitif DOCX/XLSX/PDF serta tool domain Kaskade Naskah Dinas
(Tier 1, 2, 3) secara terpisah dari modul legal_* untuk mencegah tool overload.
"""
import asyncio
from contextlib import asynccontextmanager
import hmac
import json
import logging
import os
from typing import Any, Dict, Optional
import uuid

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from servers.base import discover_tools, tool_registry
from servers.capability_guard import enforce_capability
from servers.identity_rbac import resolve_unified_profile
from servers.office import path_scope
from servers.office.tools.download_signer import OUTPUT_DIR as _OUTPUT_DIR, verify_download_signature
from servers.security_primitives import install_http_hardening

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_SSE_SESSIONS: Dict[str, asyncio.Queue] = {}

TOOL_MODULES = [
    "servers.office.tools.office_primitives",
    "servers.office.tools.docx_tools",
    "servers.office.tools.naskah_dinas_tools",
    "servers.office.tools.naskah_draft_canvas",
    "servers.office.tools.reference_lookup_tools",
    "servers.office.tools.puu_register_tools",
    "servers.office.tools.slide_tools",
    "servers.office.tools.gov_canvas_tools",
    "servers.office.tools.interactive_form_tools",
    "servers.office.tools.sakip_mr_validators",
]

# S1-3 (TASK-333): capability minimum per tool yang menyentuh aset internal.
# Tool yang tidak terdaftar di sini bersifat read-only/utilitas dan tetap terbuka.
TOOL_REQUIRED_CAPABILITY: dict[str, str] = {
    # Penomoran resmi & audit trail
    "allocate_nomor_puu": "office_nomor_puu",
    # Arsip internal (register PUU & preseden SRIKANDI)
    "query_register_puu": "office_arsip_internal",
    "query_preseden_naskah_dinas": "office_arsip_internal",
    # Primitif baca berkas: path_guard mengizinkan seluruh workspace & OneDrive
    # PUU, sehingga ini adalah jalur baca data internal, bukan utilitas publik.
    "read_docx": "office_arsip_internal",
    "docx_inspect": "office_arsip_internal",
    "docx_diff": "office_arsip_internal",
    "pdf_geometry": "office_arsip_internal",
    "read_xlsx": "office_arsip_internal",
    "extract_text_pdf": "office_arsip_internal",
    "compress_pdf": "office_arsip_internal",
    # Produksi naskah dinas
    "write_docx": "office_naskah",
    "render_docx_template": "office_naskah",
    "convert_to_pdf": "office_naskah",
    "compose_naskah_dinas_skeleton": "office_naskah",
    "validate_naskah_dinas_text": "office_naskah",
    "generate_nota_dinas": "office_naskah",
    "generate_surat_dinas": "office_naskah",
    "preview_nota_dinas_markdown": "office_naskah",
    "draft_naskah_canvas": "office_naskah",
}


def _resolve_scope_context(email: str | None) -> path_scope.CallerContext:
    """Bangun konteks cakupan path dari email yang sudah diverifikasi server-side."""
    clean = (email or "").strip().lower()
    if not clean or clean.startswith("{{"):
        return path_scope.CallerContext()
    try:
        profile = resolve_unified_profile(email=clean)
    except Exception:  # noqa: BLE001
        logger.warning("office_path_scope_profile_unresolved")
        return path_scope.CallerContext(email_hash=path_scope.hash_email(clean))
    return path_scope.CallerContext.from_profile(profile)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle server: auto-discovery office & naskah dinas tools."""
    logger.info("Starting MCP Office Server...")
    tool_registry.clear()
    discovered = await discover_tools(TOOL_MODULES)
    logger.info("Discovered %s tools: %s", discovered, tool_registry.list_tools())
    yield
    logger.info("Shutting down MCP Office Server...")
    tool_registry.clear()


app = FastAPI(
    title="MCP Office Server",
    description="Modular MCP server untuk administrasi perkantoran dan Naskah Dinas Ditjen Bina Bangda",
    version="1.0.0",
    lifespan=lifespan,
)

_DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:3080",
    "http://localhost:3080",
    "https://satria.supd2.net",
]
install_http_hardening(
    app,
    server_id="office",
    token_env="OFFICE_MCP_TOKEN",
    cors_origins_env="OFFICE_CORS_ORIGINS",
    default_cors_origins=_DEFAULT_CORS_ORIGINS,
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
async def call_tool(
    request: ToolCallRequest,
    authorization: Optional[str] = Header(default=None),
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
):
    """Eksekusi tool berdasarkan nama dan payload."""
    _verify_bearer_token(authorization)
    enforce_capability(
        request.tool,
        x_user_email,
        TOOL_REQUIRED_CAPABILITY,
        server_label="mcp-office",
    )
    scope_token = path_scope.set_caller(_resolve_scope_context(x_user_email))
    try:
        result = await tool_registry.execute_tool(request.tool, request.payload)
    finally:
        path_scope.reset_caller(scope_token)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        error_code=result.error_code,
        context=result.context,
    )


def _serve_output_file(
    filename: str,
    exp: Optional[int] = None,
    sig: Optional[str] = None,
) -> FileResponse:
    """Validasi jalur, ekstensi, serta signature unduhan berkas .docx/.pdf."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Nama berkas tidak valid")
    ok, reason = verify_download_signature(filename, exp, sig)
    if not ok:
        raise HTTPException(status_code=403, detail=reason)
    target = (_OUTPUT_DIR / filename).resolve()
    if target.parent != _OUTPUT_DIR or not target.is_file():
        raise HTTPException(status_code=404, detail="Berkas tidak ditemukan")
    if target.suffix.lower() not in {".docx", ".pdf"}:
        raise HTTPException(status_code=403, detail="Tipe berkas tidak diizinkan")
    return FileResponse(path=str(target), filename=target.name)


@app.get("/files/{filename}")
async def download_output_file(
    filename: str,
    exp: Optional[int] = Query(default=None),
    sig: Optional[str] = Query(default=None),
):
    """Mengunduh berkas .docx atau .pdf hasil generasi di storage/naskah_dinas_output/."""
    return _serve_output_file(filename, exp=exp, sig=sig)


@app.get("/office-files/{filename}")
async def download_office_file(
    filename: str,
    exp: Optional[int] = Query(default=None),
    sig: Optional[str] = Query(default=None),
):
    """Alias publik untuk unduhan berkas via reverse proxy / Cloudflare Tunnel."""
    return _serve_output_file(filename, exp=exp, sig=sig)


def _verify_bearer_token(authorization: Optional[str]) -> None:
    """Validasi Bearer token bila OFFICE_MCP_TOKEN dikonfigurasi."""
    expected = os.environ.get("OFFICE_MCP_TOKEN", "").strip()
    if not expected:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token wajib disertakan")
    provided = authorization.split(" ", 1)[1].strip()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Bearer token tidak valid")


@app.get("/sse")
async def mcp_sse_endpoint(authorization: Optional[str] = Header(default=None)):
    """Endpoint MCP SSE transport untuk client seperti LibreChat (type: sse)."""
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


def _tool_to_mcp_schema(defn: Dict[str, Any]) -> Dict[str, Any]:
    """Konversi definisi tool internal menjadi format MCP Tool (inputSchema JSON Schema)."""
    properties: Dict[str, Any] = {}
    required: list[str] = []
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


@app.post("/messages")
@app.post("/messages/")
async def mcp_messages(
    request: Dict[str, Any],
    session_id: Optional[str] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
):
    """Endpoint MCP JSON-RPC (kompatibel REST langsung maupun SSE session)."""
    _verify_bearer_token(authorization)
    try:
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        # JSON-RPC notifications (tanpa id atau prefix notifications/) tidak boleh dibalas ke SSE
        if request_id is None or (isinstance(method, str) and method.startswith("notifications/")):
            return Response(status_code=202)

        if method == "initialize":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mcp-office-server", "version": "1.0.0"},
                    "instructions": (
                        "SOP mcp-office-server (Ditjen Bina Pembangunan Daerah): "
                        "1) Gunakan lookup_struktur_bangda dan lookup_kode_klasifikasi_surat untuk memastikan nama jabatan, unit, dan nomor klasifikasi resmi. "
                        "2) Gunakan compose_naskah_dinas_skeleton lalu validasi teks dengan validate_naskah_dinas_text sebelum memanggil generate_nota_dinas (Tier 1/2) atau generate_surat_dinas (Tier 3). "
                        "3) Aturan redaksional wajib: dilarang memakai sapaan Bapak/Ibu/Saudara, dilarang memakai tanda kurung (...) dalam butir isi, hindari pola 'Judul: Penjelasan' di awal butir bernomor, dan cegah duplikasi substansi lintas-tier. "
                        "4) Simpan output ke /home/aseps/MCP/storage/naskah_dinas_output/<nama_file>.docx agar server menghasilkan download_url (dan pdf_download_url bila export_pdf=true), lalu selalu sertakan tautan unduhan tersebut dalam jawaban ke pengguna."
                    ),
                },
            }
        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            enforce_capability(
                str(tool_name or ""),
                x_user_email,
                TOOL_REQUIRED_CAPABILITY,
                server_label="mcp-office",
            )
            scope_token = path_scope.set_caller(_resolve_scope_context(x_user_email))
            try:
                result = await tool_registry.execute_tool(tool_name, arguments)
            finally:
                path_scope.reset_caller(scope_token)
            if result.success:
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result.data, ensure_ascii=False)}]
                    },
                }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [{"type": "text", "text": result.error or "Tool execution failed"}],
                        "isError": True,
                    },
                }
        elif method == "tools/list":
            mcp_tools = [_tool_to_mcp_schema(d) for d in tool_registry.get_all_definitions()]
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"tools": mcp_tools},
            }
        elif method == "ping":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {},
            }
        elif method == "resources/list":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"resources": []},
            }
        elif method == "prompts/list":
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"prompts": []},
            }
        else:
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }
    except HTTPException:
        raise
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

    uvicorn.run(app, host="127.0.0.1", port=8017)

