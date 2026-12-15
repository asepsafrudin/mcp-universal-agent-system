"""Spike FastMCP untuk `mcp-document-server` (PRD v3.1 Fase 2 / TASK-358).

Mengimplementasikan ulang lapisan server MCP `document` (2 tool: `ocr_extract_text`
dan `ocr_parse_document`) menggunakan `fastmcp.FastMCP` tanpa memodifikasi daemon
produksi `servers/document/main.py` (`:8007`) dan tanpa mencemari global
`servers.base.tool_registry`.

Fitur paritas yang dijaga dan diuji pada spike ini:
1. Kontrak MCP (`initialize`, `tools/list`, `tools/call`) 100% identik dengan
   `servers/tests/baselines/document.json` melalui penyelarasan `parameters` kanonik
   (mengatasi drift bawaan Pydantic/FastMCP pada `additionalProperties` & `anyOf/null`).
2. Paritas keamanan penuh:
   - `install_http_hardening` (TrustedHost, CORS ketat, Bearer token `MCP_API_TOKEN`,
     termasuk proteksi pada endpoint FastMCP `/mcp` bila token aktif).
   - `enforce_capability` (`servers.capability_guard`) berbasis `X-User-Email` pada
     endpoint HTTP (`/tools/call` dan `/messages/`).
   - `scrub_sensitive_data` pada seluruh pesan galat dan exception.
   - Delegasi ke kelas tool domain (`OcrExtractTextTool`, `OcrParseDocumentTool`)
     sehingga `path_guard`, `tag_untrusted` (Invariant #2), dan telemetri JSONL
     `append_tool_call_log` tetap berjalan identik tanpa duplikasi logika bisnis.
3. Transport ganda:
   - Stdio murni FastMCP: `python -m servers.document.fastmcp_spike --transport stdio`
   - HTTP/ASGI + Streamable HTTP (`/mcp`) di port staging terdaftar (`127.0.0.1:8027`):
     `python -m servers.document.fastmcp_spike --transport http --port 8027`
"""
from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
import hmac
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

import fastmcp
from fastmcp.exceptions import ToolError
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from servers.base import BaseTool, ToolResult
from servers.capability_guard import enforce_capability
from servers.document.tools.ocr_client import describe_backends
from servers.document.tools.ocr_extract_text import OcrExtractTextTool
from servers.document.tools.ocr_parse_document import OcrParseDocumentTool
from servers.security_primitives import (
    append_tool_call_log,
    current_transport,
    install_http_hardening,
    reset_invocation_context,
    scrub_sensitive_data,
    set_invocation_context,
)

logger = logging.getLogger(__name__)

STAGING_DEFAULT_PORT = 8027
SERVER_ID = "document"
SERVER_NAME = "mcp-document-server"
SERVER_INSTRUCTIONS = "OCR & PDF processing with structure-aware extraction"

# Instance domain tool terisolasi (tanpa menyentuh tool_registry global saat runtime).
_EXTRACT_TOOL = OcrExtractTextTool()
_PARSE_TOOL = OcrParseDocumentTool()
_DOMAIN_TOOLS: Dict[str, BaseTool] = {
    _EXTRACT_TOOL.name: _EXTRACT_TOOL,
    _PARSE_TOOL.name: _PARSE_TOOL,
}

# Pemetaan kapabilitas per-tool untuk jalur HTTP (kosong secara default seperti
# servers/document/main.py, namun mendukung konfigurasi/kebijakan RBAC ketat).
TOOL_REQUIRED_CAPABILITY: Dict[str, str] = {}
FALLBACK_ALLOWLIST_EMAILS: tuple[str, ...] = ()


def _canonical_input_schema(defn: Dict[str, Any]) -> Dict[str, Any]:
    """Konversi ToolDefinition ke JSON Schema MCP kanonik tanpa mengimpor stdio_runner
    (yang mengalihkan sys.stdout -> sys.stderr saat import).
    """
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
    schema: Dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _format_tool_output(result: ToolResult, tool_name: str) -> str:
    """Konversi ToolResult menjadi teks JSON MCP atau lempar ToolError ter-scrub."""
    if not result.success:
        clean_err = scrub_sensitive_data(f"Error executing tool '{tool_name}': {result.error}")
        raise ToolError(clean_err)
    if isinstance(result.data, (dict, list)):
        return json.dumps(result.data, ensure_ascii=False, indent=2)
    return str(result.data)


async def _invoke_domain_tool(tool_name: str, payload: Dict[str, Any]) -> ToolResult:
    """Jalankan tool domain dengan konteks transport yang sesuai."""
    tool = _DOMAIN_TOOLS.get(tool_name)
    active_transport = current_transport()
    inv_tokens = None
    if active_transport is None:
        caller_id = os.environ.get("MCP_CALLER_ID", "").strip() or "stdio_client"
        inv_tokens = set_invocation_context(transport="stdio", caller=caller_id)
    try:
        if tool is None:
            append_tool_call_log(
                server=SERVER_ID,
                tool=tool_name,
                transport=current_transport() or "stdio",
                caller=os.environ.get("MCP_CALLER_ID", "").strip() or "stdio_client",
                request_id=None,
                idempotent=False,
                success=False,
                error_code="TOOL_NOT_FOUND",
                duration_ms=0.0,
            )
            return ToolResult.failure(f"Tool '{tool_name}' not found", "TOOL_NOT_FOUND")
        return await tool(payload)
    finally:
        if inv_tokens is not None:
            reset_invocation_context(inv_tokens)


def build_fastmcp_server(*, pin_baseline_schema: bool = True) -> fastmcp.FastMCP:
    """Bangun instance FastMCP untuk `mcp-document-server`.

    Bila `pin_baseline_schema=True` (default), `parameters` setiap tool diselaraskan
    dengan JSON Schema kanonik `tool_to_mcp_schema` agar 100% cocok dengan baseline
    kontrak `servers/tests/baselines/document.json`. Set `False` dalam pengujian
    audit untuk mengamati drift skema bawaan FastMCP/Pydantic.
    """
    mcp = fastmcp.FastMCP(
        name=SERVER_NAME,
        instructions=SERVER_INSTRUCTIONS,
    )

    @mcp.tool(
        name=_EXTRACT_TOOL.name,
        description=_EXTRACT_TOOL.description,
        output_schema=None,
    )
    async def ocr_extract_text(
        image_path: Optional[str] = None,
        image_base64: Optional[str] = None,
        mode: str = "standard",
        fallback: bool = True,
    ) -> str:
        payload: Dict[str, Any] = {"mode": mode, "fallback": fallback}
        if image_path is not None:
            payload["image_path"] = image_path
        if image_base64 is not None:
            payload["image_base64"] = image_base64
        result = await _invoke_domain_tool(_EXTRACT_TOOL.name, payload)
        return _format_tool_output(result, _EXTRACT_TOOL.name)

    @mcp.tool(
        name=_PARSE_TOOL.name,
        description=_PARSE_TOOL.description,
        output_schema=None,
    )
    async def ocr_parse_document(
        file_path: Optional[str] = None,
        image_base64: Optional[str] = None,
        include_geometry: bool = False,
        fallback: bool = True,
    ) -> str:
        payload: Dict[str, Any] = {
            "include_geometry": include_geometry,
            "fallback": fallback,
        }
        if file_path is not None:
            payload["file_path"] = file_path
        if image_base64 is not None:
            payload["image_base64"] = image_base64
        result = await _invoke_domain_tool(_PARSE_TOOL.name, payload)
        return _format_tool_output(result, _PARSE_TOOL.name)

    if pin_baseline_schema:
        # Penyelarasan deterministik terhadap kontrak skema yang dibekukan di Fase 0.
        provider = mcp.local_provider
        components = getattr(provider, "_components", {})
        for domain_tool in _DOMAIN_TOOLS.values():
            input_schema = _canonical_input_schema(domain_tool.tool_definition.to_dict())
            for key, comp in components.items():
                if key.startswith(f"tool:{domain_tool.name}@"):
                    comp.parameters = input_schema

    return mcp


mcp_server = build_fastmcp_server(pin_baseline_schema=True)
_fastmcp_asgi = mcp_server.http_app(path="/", stateless_http=True)


class ToolCallRequest(BaseModel):
    """Request model untuk kompatibilitas endpoint REST `/tools/call`."""

    tool: str
    payload: Dict[str, Any] = {}


class ToolCallResponse(BaseModel):
    """Response model untuk kompatibilitas endpoint REST `/tools/call`."""

    success: bool
    data: Any = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    context: Dict[str, Any] = {}


def _all_definitions() -> List[Dict[str, Any]]:
    return [t.tool_definition.to_dict() for t in _DOMAIN_TOOLS.values()]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Jalankan siklus hidup FastAPI beserta session manager Streamable HTTP FastMCP."""
    logger.info("Starting FastMCP Spike Document Server (staging)...")
    async with _fastmcp_asgi.lifespan(app):
        yield
    logger.info("Shutting down FastMCP Spike Document Server...")


def create_http_app() -> FastAPI:
    """Bangun aplikasi FastAPI ter-hardening yang me-mount Streamable HTTP FastMCP."""
    application = FastAPI(
        title="MCP Document Server (FastMCP Spike)",
        description=SERVER_INSTRUCTIONS,
        version="1.0.0-fastmcp-spike",
        lifespan=lifespan,
    )

    install_http_hardening(application, server_id=SERVER_ID)

    # Tambahan guard Bearer token untuk mount Streamable HTTP `/mcp` bila MCP_API_TOKEN diset,
    # karena `_PROTECTED_POST_PATHS` di install_http_hardening hanya mencakup `/tools/call` & `/messages`.
    @application.middleware("http")
    async def _protect_fastmcp_mount(request: Request, call_next):
        token = os.environ.get("MCP_API_TOKEN", "").strip()
        if token and request.url.path.startswith("/mcp") and request.method != "OPTIONS":
            supplied = request.headers.get("authorization", "")
            expected = f"Bearer {token}"
            if not hmac.compare_digest(supplied.encode(), expected.encode()):
                return JSONResponse({"error": "UNAUTHORIZED"}, status_code=401)
        return await call_next(request)

    @application.get("/health")
    async def health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "server": SERVER_ID,
            "runtime": "fastmcp",
            "fastmcp_version": fastmcp.__version__,
            "tools_available": len(_DOMAIN_TOOLS),
            "tools": list(_DOMAIN_TOOLS.keys()),
        }

    @application.get("/backends")
    async def backends() -> Dict[str, Any]:
        return describe_backends()

    @application.get("/tools")
    async def list_tools() -> Dict[str, Any]:
        return {
            "tools": _all_definitions(),
            "count": len(_DOMAIN_TOOLS),
        }

    @application.get("/tools/{tool_name}")
    async def get_tool_definition(tool_name: str) -> Dict[str, Any]:
        tool = _DOMAIN_TOOLS.get(tool_name)
        if not tool:
            raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
        return tool.tool_definition.to_dict()

    @application.get("/tools/{tool_name}/stats")
    async def get_tool_stats(tool_name: str) -> Dict[str, Any]:
        tool = _DOMAIN_TOOLS.get(tool_name)
        if not tool:
            raise HTTPException(status_code=404, detail=f"Tool '{tool_name}' not found")
        return tool.get_stats()

    @application.get("/registry")
    async def get_registry_info() -> Dict[str, Any]:
        return {
            "registered_tools": len(_DOMAIN_TOOLS),
            "tool_names": list(_DOMAIN_TOOLS.keys()),
            "tools": {name: t.get_stats() for name, t in _DOMAIN_TOOLS.items()},
        }

    @application.post("/tools/call", response_model=ToolCallResponse)
    async def call_tool(
        request: ToolCallRequest,
        x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
    ) -> ToolCallResponse:
        enforce_capability(
            request.tool,
            x_user_email,
            TOOL_REQUIRED_CAPABILITY,
            fallback_allowlist=FALLBACK_ALLOWLIST_EMAILS,
            server_label="mcp-document",
        )
        result = await _invoke_domain_tool(request.tool, request.payload)
        return ToolCallResponse(
            success=result.success,
            data=result.data,
            error=scrub_sensitive_data(result.error) if result.error else None,
            error_code=result.error_code,
            context=result.context,
        )

    @application.post("/messages/")
    @application.post("/messages")
    async def mcp_messages(
        request: Dict[str, Any],
        x_user_email: Optional[str] = Header(default=None, alias="X-User-Email"),
    ) -> Dict[str, Any]:
        req_id = request.get("id")
        try:
            method = request.get("method")
            params = request.get("params") or {}
            if method == "tools/call":
                tool_name = str(params.get("name") or "")
                arguments = params.get("arguments") or {}
                enforce_capability(
                    tool_name,
                    x_user_email,
                    TOOL_REQUIRED_CAPABILITY,
                    fallback_allowlist=FALLBACK_ALLOWLIST_EMAILS,
                    server_label="mcp-document",
                )
                result = await _invoke_domain_tool(tool_name, arguments)
                if result.success:
                    text = (
                        json.dumps(result.data, ensure_ascii=False, indent=2)
                        if isinstance(result.data, (dict, list))
                        else str(result.data)
                    )
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": text}]},
                    }
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32603,
                        "message": scrub_sensitive_data(result.error or "Tool execution failed"),
                        "data": {"error_code": result.error_code},
                    },
                }
            if method == "tools/list":
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": _all_definitions()},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method '{method}' not found"},
            }
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            clean = scrub_sensitive_data(str(exc))
            logger.error("FastMCP JSON-RPC message error: %s", clean)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32603, "message": clean},
            }

    application.mount("/mcp", _fastmcp_asgi)
    return application


app = create_http_app()


def _run_stdio() -> None:
    """Jalankan protokol MCP stdio murni via FastMCP tanpa kebocoran log ke stdout."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )
    mcp_server.run(transport="stdio", show_banner=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Spike FastMCP mcp-document-server (Fase 2 PRD v3.1)")
    parser.add_argument("--transport", choices=("stdio", "http"), default="stdio")
    parser.add_argument("--host", default=os.environ.get("MCP_BIND_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=STAGING_DEFAULT_PORT)
    args = parser.parse_args()

    if args.transport == "stdio":
        _run_stdio()
    else:
        import uvicorn

        # Wajib loopback saat staging/testing sesuai pedoman keamanan.
        uvicorn.run(create_http_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
