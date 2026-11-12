"""Transport resmi MCP SSE (`/sse` & `/sse/messages/`) dengan isolasi RBAC per sesi."""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Callable

import anyio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import TextContent, Tool
from starlette.responses import Response

from catalog import list_allowed_tools
from config import SatriaMcpSettings
from dispatcher import ToolDispatcher, ToolExecutionError
from rbac import UserContext
from schemas import TOOL_INPUT_SCHEMAS

logger = logging.getLogger("satria_mcp.sse")

# Konteks RBAC pengguna aktif yang terikat ke sesi koneksi SSE
active_sse_user: contextvars.ContextVar[UserContext | None] = contextvars.ContextVar(
    "active_sse_user",
    default=None,
)


class RobustSseServerTransport(SseServerTransport):
    """SSE transport dengan pembersihan sesi saat disconnect dan penanganan ClosedResourceError."""

    @asynccontextmanager
    async def connect_sse(self, scope: Any, receive: Any, send: Any):
        sessions_before = set(self._read_stream_writers.keys())
        session_id = None
        try:
            async with super().connect_sse(scope, receive, send) as streams:
                sessions_after = set(self._read_stream_writers.keys())
                new_sessions = sessions_after - sessions_before
                session_id = next(iter(new_sessions)) if new_sessions else None
                yield streams
        finally:
            if session_id is not None:
                self._read_stream_writers.pop(session_id, None)

    async def handle_post_message(self, scope: Any, receive: Any, send: Any) -> None:
        try:
            await super().handle_post_message(scope, receive, send)
        except (anyio.ClosedResourceError, anyio.BrokenResourceError) as exc:
            logger.warning("Sesi SSE sudah tertutup saat menerima POST: %s", exc)


class ResponseAlreadySent(Response):
    """Response no-op untuk endpoint ASGI yang sudah mengirim response via transport."""

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        return


def create_mcp_server(
    settings: SatriaMcpSettings,
    dispatcher: ToolDispatcher,
) -> Server:
    """Bangun instance MCP Server dengan handler list_tools & call_tool berbasis RBAC."""
    mcp_server = Server("satria-mcp", version="0.1.0")

    @mcp_server.list_tools()
    async def handle_list_tools() -> list[Tool]:
        ctx = active_sse_user.get()
        if ctx is None:
            return []
        effective_ctx = await dispatcher.resolve_context(ctx)
        allowed = list_allowed_tools(effective_ctx, settings.deployment_mode)
        return [
            Tool(
                name=meta.name,
                description=meta.description,
                inputSchema=TOOL_INPUT_SCHEMAS.get(
                    meta.name,
                    {"type": "object", "properties": {}},
                ),
            )
            for meta in allowed
        ]

    @mcp_server.call_tool()
    async def handle_call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        ctx = active_sse_user.get()
        if ctx is None:
            return [TextContent(type="text", text="Error: Sesi RBAC MCP tidak terautentikasi.")]
        try:
            output = await dispatcher.execute_tool(ctx, name, arguments or {})
            return [TextContent(type="text", text=json.dumps(output, indent=2, ensure_ascii=False))]
        except ToolExecutionError as exc:
            return [
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"error": exc.detail, "status_code": exc.status_code},
                        ensure_ascii=False,
                    ),
                )
            ]

    return mcp_server


def mount_mcp_sse(
    app: FastAPI,
    settings: SatriaMcpSettings,
    dispatcher: ToolDispatcher,
    auth_extractor: Callable[
        [str | None, str | None, str | None, str | None],
        UserContext | None,
    ],
) -> Server:
    """Pasang route `/sse` dan `/sse/messages/` pada FastAPI app."""
    mcp_server = create_mcp_server(settings, dispatcher)
    sse_transport = RobustSseServerTransport("/sse/messages/")

    def _authenticate(request: Request) -> UserContext | None:
        return auth_extractor(
            request.headers.get("authorization"),
            request.headers.get("x-user-id"),
            request.headers.get("x-tenant-id"),
            request.headers.get("x-user-email"),
        )

    @app.post("/sse/messages/")
    @app.post("/sse/messages")
    async def handle_sse_messages(request: Request) -> Response:
        if _authenticate(request) is None:
            return JSONResponse({"detail": "Bearer token wajib disertakan."}, status_code=401)
        await sse_transport.handle_post_message(request.scope, request.receive, request._send)
        return ResponseAlreadySent()

    @app.get("/sse")
    @app.post("/sse")
    async def handle_sse(request: Request) -> Response:
        if request.method == "POST":
            return await handle_sse_messages(request)

        ctx = _authenticate(request)
        if ctx is None:
            return JSONResponse({"detail": "Token akses Satria MCP tidak valid."}, status_code=401)

        token_reset = active_sse_user.set(ctx)
        try:
            async with sse_transport.connect_sse(
                request.scope, request.receive, request._send
            ) as streams:
                await mcp_server.run(
                    streams[0],
                    streams[1],
                    mcp_server.create_initialization_options(),
                )
        except asyncio.CancelledError:
            raise
        except anyio.ClosedResourceError:
            logger.info("Koneksi SSE ditutup oleh client (%s).", ctx.namespace)
        except Exception:  # noqa: BLE001
            logger.exception("Error pada koneksi SSE Satria MCP.")
        finally:
            active_sse_user.reset(token_reset)

        return ResponseAlreadySent()

    return mcp_server

