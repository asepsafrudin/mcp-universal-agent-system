"""
MCP ULA Server - Unit Layanan Administrasi Ditjen Bina Pembangunan Daerah.

Menyediakan perkakas modular MCP untuk intake naskah non-SRIKANDI, tracking SLA disposisi,
validasi kode klasifikasi pra-kirim, rekapitulasi harian, dan inspeksi SOP discovery.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hmac
import json
import logging
import os
from typing import Any, Dict, Optional
import uuid

from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from servers.base import discover_tools, tool_registry
from servers.ula.api import router as ula_api_router
from servers.ula.tools.supabase_realtime import (
    get_realtime_status,
    start_realtime_worker,
    stop_realtime_worker,
)
from servers.capability_guard import enforce_capability
from servers.security_primitives import install_http_hardening

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_SSE_SESSIONS: Dict[str, asyncio.Queue] = {}

TOOL_MODULES = [
    "servers.ula.tools.intake_tools",
    "servers.ula.tools.sla_tools",
    "servers.ula.tools.validation_tools",
    "servers.ula.tools.rekap_tools",
    "servers.ula.tools.discovery_tools",
    "servers.ula.tools.srikandi_tools",
    "servers.ula.tools.archive_tools",
    "servers.ula.tools.korespondensi_tools",
    "servers.ula.tools.interactive_form_tools",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle server: auto-discovery ULA tools."""
    logger.info("Starting MCP ULA Server...")
    tool_registry.clear()
    discovered = await discover_tools(TOOL_MODULES)
    logger.info("Discovered %s ULA tools: %s", discovered, tool_registry.list_tools())
    start_realtime_worker()
    yield
    logger.info("Shutting down MCP ULA Server...")
    await stop_realtime_worker()
    tool_registry.clear()


app = FastAPI(
    title="MCP ULA Server",
    description="Modular MCP server untuk operasional Unit Layanan Administrasi (ULA) Ditjen Bina Bangda",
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
    server_id="ula",
    token_env="ULA_MCP_TOKEN",  # noqa: S106 -- nama env var, bukan token/credential literal.
    cors_origins_env="ULA_CORS_ORIGINS",
    default_cors_origins=_DEFAULT_CORS_ORIGINS,
)

app.include_router(ula_api_router)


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
        "server": "ula",
        "tools_available": len(tool_registry._tools),
        "tools": tool_registry.list_tools(),
        "supabase_realtime": get_realtime_status(),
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
    _enforce_tool_access(request.tool, x_user_email)
    result = await tool_registry.execute_tool(request.tool, request.payload)
    return ToolCallResponse(
        success=result.success,
        data=result.data,
        error=result.error,
        error_code=result.error_code,
        context=result.context,
    )


def _verify_bearer_token(authorization: Optional[str]) -> None:
    """Validasi Bearer token bila ULA_MCP_TOKEN dikonfigurasi."""
    expected = os.environ.get("ULA_MCP_TOKEN", "").strip()
    if not expected:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token wajib disertakan")
    provided = authorization.split(" ", 1)[1].strip()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Bearer token tidak valid")


_ALLOWED_OPERATOR_EMAILS = {
    "agenda.ulabangda@gmail.com",
    "asepsafrudin@gmail.com",
}

# S1-2 (TASK-333): capability minimum per tool. Tool di luar peta ini tetap
# memerlukan allowlist pengguna tetapi tidak menuntut capability tambahan.
_ULA_TOOL_CAPABILITY: dict[str, str] = {
    "ula_register_intake": "ula_write_register",
    "ula_update_intake_status": "ula_write_register",
    "ula_dispatch_sla_reminder": "hitl_approve",
    "ula_search_intake": "ula_read_unit",
    "ula_check_klasifikasi_dan_pra_kirim": "ula_read_unit",
    "ula_track_disposisi_sla": "ula_read_unit",
    "ula_generate_daily_rekap": "ula_read_unit",
    "ula_get_register_status": "ula_read_unit",
    "ula_discovery_get_status": "ula_read_unit",
    "ula_search_archive": "ula_read_unit",
    "ula_search_srikandi_archive": "ula_read_unit",
    "ula_search_korespondensi_bangda": "ula_read_unit",
    "ula_track_surat_detail": "ula_read_unit",
    "display_interactive_form": "ula_read_unit",
}


def _operator_allowlist() -> set[str]:
    """Allowlist operator eksplisit (env ``ULA_ALLOWED_EMAILS`` menimpa default)."""
    raw = os.environ.get("ULA_ALLOWED_EMAILS", "")
    parsed = {item.strip().lower() for item in raw.split(",") if item.strip()}
    return parsed or {item.lower() for item in _ALLOWED_OPERATOR_EMAILS}


def _is_authorized_ula_user(email: Optional[str]) -> bool:
    """Periksa apakah email diizinkan mengakses perkakas ULA (DB RBAC + allowlist).

    Fail-closed: email kosong atau literal template ``{{...}}`` **bukan** pengguna sah.
    """
    if not email:
        return False
    email_clean = email.strip().lower()
    if not email_clean or email_clean.startswith("{{"):
        return False
    allowed = _operator_allowlist()
    if email_clean in allowed:
        return True
    try:
        from servers.identity_rbac import resolve_unified_profile

        profile = resolve_unified_profile(email=email_clean)
        return profile.has_capability("ula_read_unit")
    except Exception:  # noqa: BLE001
        return False


def _verify_user_access(email: Optional[str]) -> None:
    """Validasi whitelist pengguna operasional ULA & Administrator."""
    if not _is_authorized_ula_user(email):
        email_clean = (email or "").strip().lower()
        logger.warning("Akses ULA ditolak untuk user email: %s", email_clean)
        raise HTTPException(
            status_code=403,
            detail=f"Akses ULA dibatasi: Akun '{email_clean}' tidak berwenang mengakses loket ULA Ditjen Bangda.",
        )


def _enforce_tool_access(tool_name: str, email: Optional[str]) -> None:
    """Allowlist pengguna + capability minimum tool (S1-2), fail-closed."""
    _verify_user_access(email)
    enforce_capability(
        tool_name,
        email,
        _ULA_TOOL_CAPABILITY,
        fallback_allowlist=_operator_allowlist(),
        server_label="mcp-ula",
    )


def _tool_to_mcp_schema(defn: Dict[str, Any]) -> Dict[str, Any]:
    """Konversi ToolDefinition ke JSON Schema Model Context Protocol."""
    properties: Dict[str, Any] = {}
    required = []
    for param in defn.get("parameters", []):
        name = param.get("name")
        if not name:
            continue
        prop: Dict[str, Any] = {
            "type": param.get("type", "string"),
            "description": param.get("description", ""),
        }
        if prop["type"] == "array":
            prop["items"] = {"type": "string"}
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
async def mcp_sse_endpoint(
    authorization: Optional[str] = Header(default=None),
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    """SSE endpoint untuk handshake transport MCP via HTTP/SSE."""
    _verify_bearer_token(authorization)
    # Fail-closed bila identitas dikirim tetapi tidak berwenang. Sambungan tanpa
    # email tetap boleh dibuka untuk indexing, tetapi setiap tools/call akan 403.
    if x_user_email and not _is_authorized_ula_user(x_user_email):
        _verify_user_access(x_user_email)
    session_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue()
    _SSE_SESSIONS[session_id] = {
        "queue": queue,
        "email": (x_user_email or "").strip().lower(),
        "user_id": (x_user_id or "").strip(),
    }

    async def event_generator():
        try:
            yield f"event: endpoint\ndata: /messages?session_id={session_id}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: message\ndata: {json.dumps(msg, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            _SSE_SESSIONS.pop(session_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/messages")
@app.post("/messages/")
async def mcp_messages_endpoint(
    request_data: Dict[str, Any],
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    """Menangani permintaan pesan JSON-RPC 2.0 dari klien MCP via SSE."""
    _verify_bearer_token(authorization)
    session_data = _SSE_SESSIONS.get(session_id)
    if not session_data:
        raise HTTPException(status_code=404, detail="Sesi SSE tidak valid atau sudah kedaluwarsa")

    if isinstance(session_data, dict):
        queue = session_data["queue"]
        effective_email = (x_user_email or "").strip().lower() or session_data.get("email")
    else:
        queue = session_data
        effective_email = (x_user_email or "").strip().lower()

    has_bearer_cfg = bool(os.environ.get("ULA_MCP_TOKEN", "").strip())
    method = request_data.get("method")
    msg_id = request_data.get("id")

    if method == "notifications/initialized":
        return Response(status_code=204)

    if msg_id is None or (isinstance(method, str) and method.startswith("notifications/")):
        return Response(status_code=202)

    if method == "initialize":
        resp = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "mcp-ula-server",
                    "version": "1.0.0",
                },
                "instructions": (
                    "SOP mcp-ula-server (Loket ULA Ditjen Bina Pembangunan Daerah): "
                    "1) Gunakan ula_check_klasifikasi_dan_pra_kirim untuk memvalidasi kode klasifikasi dan kelengkapan berkas pra-kirim. "
                    "2) Gunakan ula_register_intake untuk mengekstrak (Digital Native + Auto-OCR) dan meregistrasi berkas fisik scan PDF yang masuk ke loket ULA. "
                    "Bila pengguna mengunggah berkas PDF scan di LibreChat, panggil ula_register_intake dengan lampiran_path='latest', pengirim='-', perihal='-', "
                    "dan preview_only=true terlebih dahulu untuk menampilkan Digital Twin Canvas, lalu panggil display_interactive_form(preset='ula_intake', prefill=...) "
                    "berisi hasil OCR agar operator dapat memverifikasi/mengoreksi metadata sebelum simpan final. "
                    "Jika operator ingin input surat baru manual tanpa PDF, langsung panggil display_interactive_form(preset='ula_intake'). "
                    "Setelah operator mengirim formulir (interactive_form_submission), panggil ula_register_intake dengan preview_only=false untuk menerbitkan Nomor Resi, "
                    "menyimpan ke SQLite & Tabel Supabase, serta meng-attach berkas PDF ke Supabase Storage Bucket. "
                    "Untuk koreksi metadata surat terdaftar, panggil display_interactive_form(preset='ula_koreksi', prefill=...) lalu terapkan via ula_update_intake_status. "
                    "3) Gunakan ula_search_intake untuk mencari tiket/surat masuk ULA, dan ula_update_intake_status untuk memperbarui nomor agenda/status sinkronisasi SRIKANDI. "
                    "4) Gunakan ula_track_disposisi_sla untuk memantau batas waktu disposisi 3 hari kerja dan ula_dispatch_sla_reminder (wajib HITL approved_by_operator) untuk pengingat. "
                    "5) Gunakan ula_generate_daily_rekap untuk menyusun laporan rekapitulasi harian layanan loket ULA."
                ),
            },
        }
        await queue.put(resp)
        return Response(status_code=202)

    elif method == "ping":
        resp = {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        await queue.put(resp)
        return Response(status_code=202)

    elif method == "resources/list":
        resp = {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": []}}
        await queue.put(resp)
        return Response(status_code=202)

    elif method == "prompts/list":
        resp = {"jsonrpc": "2.0", "id": msg_id, "result": {"prompts": []}}
        await queue.put(resp)
        return Response(status_code=202)

    elif method == "tools/list":
        if has_bearer_cfg and not _is_authorized_ula_user(effective_email):
            tools_mcp = []
        else:
            _verify_user_access(effective_email)
            tools_mcp = [_tool_to_mcp_schema(d) for d in tool_registry.get_all_definitions()]
        resp = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"tools": tools_mcp},
        }
        await queue.put(resp)
        return Response(status_code=202)

    elif method == "tools/call":
        params = request_data.get("params", {})
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        _enforce_tool_access(str(tool_name or ""), effective_email)

        result = await tool_registry.execute_tool(tool_name, arguments)
        if result.success:
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result.data, ensure_ascii=False, indent=2)}]
                },
            }
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Error: {result.error}"}],
                },
            }
        await queue.put(resp)
        return Response(status_code=202)

    else:
        resp = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": -32601, "message": f"Method '{method}' not found"},
        }
        await queue.put(resp)
        return Response(status_code=202)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("servers.ula.main:app", host="127.0.0.1", port=8018, reload=False)
