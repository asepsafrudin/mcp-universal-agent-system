"""
Universal MCP Stdio Protocol Runner untuk Modular MCP Servers.

Menyediakan jembatan Stdio (standar Model Context Protocol) untuk modul server apa pun
di bawah servers/ (core, memory, knowledge, skills, document, bridge, decision, orchestrator, office)
agar dapat diintegrasikan langsung dengan klien lokal seperti Antigravity IDE, Claude Code, Cline, dll.

Penggunaan:
    python -m servers.stdio_runner <server_name>
    python -m servers.stdio_runner memory
    python -m servers.stdio_runner office
"""
from __future__ import annotations

import argparse
import asyncio
import builtins
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

# 1. Helper pengalihan stdout ke stderr agar stream stdout bersih saat mode CLI stdio
_original_stdout = sys.stdout
_original_stdin = sys.stdin
_original_print = builtins.print


def _stderr_print(*args: Any, **kwargs: Any) -> Any:
    kwargs.setdefault("file", sys.stderr)
    return _original_print(*args, **kwargs)


def _redirect_stdio_to_stderr() -> None:
    """Alihkan stdout/print ke stderr hanya saat dijalankan sebagai proses stdio CLI."""
    global _original_stdout, _original_stdin, _original_print
    _original_stdout = sys.stdout
    _original_stdin = sys.stdin
    _original_print = builtins.print
    sys.stdout = sys.stderr
    builtins.print = _stderr_print

# 2. Setup path proyek ke root workspace
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("mcp-stdio-runner")

from mcp.server import Server  # noqa: E402
from mcp.server.stdio import stdio_server  # noqa: E402
from mcp.types import CallToolResult, TextContent, Tool  # noqa: E402
from servers.base import BaseTool, ToolResult, discover_tools, tool_registry  # noqa: E402
from servers.security_primitives import (  # noqa: E402
    append_tool_call_log,
    reset_invocation_context,
    scrub_sensitive_data,
    set_invocation_context,
)


def tool_to_mcp_schema(defn: Dict[str, Any]) -> Dict[str, Any]:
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


_SERVER_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


def _clean_server_name(server_name: str) -> str:
    """Normalisasi dan validasi nama server sebelum dipakai di __import__."""
    clean = server_name.replace("mcp-", "").replace("-server", "")
    if not _SERVER_NAME_RE.match(clean):
        raise ValueError(f"Nama server tidak valid: {clean[:50]!r}")
    return clean


def _get_server_tools(server_name: str) -> Dict[str, BaseTool]:
    """Ambil hanya tool yang kelasnya berasal dari paket server ini."""
    module_prefix = f"servers.{server_name}."
    tools: Dict[str, BaseTool] = {}
    for tool_name in tool_registry.list_tools():
        tool = tool_registry.get_tool(tool_name)
        if tool and tool.__class__.__module__.startswith(module_prefix):
            tools[tool_name] = tool
    return tools


def create_stdio_server(server_name: str) -> Server:
    """Membuat instance MCP Server dengan handler tools untuk server_name."""
    clean_name = _clean_server_name(server_name)
    module_path = f"servers.{clean_name}.main"

    try:
        mod = __import__(module_path, fromlist=["app", "TOOL_MODULES", "INSTRUCTIONS"])
    except ImportError as e:
        logger.error("Gagal mengimpor modul server '%s': %s", module_path, e)
        raise

    app = getattr(mod, "app", None)
    instructions = getattr(mod, "INSTRUCTIONS", None) or (
        app.description if app else f"MCP Server for {clean_name}"
    )

    server = Server(f"mcp-{clean_name}-server", instructions=instructions)

    @server.list_tools()
    async def handle_list_tools() -> List[Tool]:
        """Mengembalikan seluruh tool yang terdaftar di server ini."""
        definitions = [
            tool.tool_definition.to_dict()
            for tool in _get_server_tools(clean_name).values()
        ]
        tools: List[Tool] = []
        for defn in definitions:
            schema = tool_to_mcp_schema(defn)
            tools.append(
                Tool(
                    name=schema["name"],
                    description=schema["description"],
                    inputSchema=schema["inputSchema"],
                )
            )
        return tools

    @server.call_tool()
    async def handle_call_tool(
        name: str, arguments: Dict[str, Any]
    ) -> CallToolResult:
        """Mengeksekusi tool yang dipanggil melalui protokol MCP stdio."""
        caller_id = os.environ.get("MCP_CALLER_ID", "").strip() or "stdio_client"
        inv_tokens = set_invocation_context(transport="stdio", caller=caller_id)
        try:
            tool = _get_server_tools(clean_name).get(name)
            payload = dict(arguments or {})
            principal = os.environ.get("MCP_PRINCIPAL_NAMESPACE", "").strip()
            if principal and clean_name == "memory" and "principal" not in payload:
                # S2-5: teruskan principal proses agar otorisasi namespace berlaku
                # juga pada transport stdio (bukan hanya HTTP).
                payload["principal"] = principal
            result: Any
            if tool is not None:
                result = await tool(payload)
            else:
                result = ToolResult.failure(f"Tool '{name}' not found", "TOOL_NOT_FOUND")
                append_tool_call_log(
                    server=clean_name,
                    tool=name,
                    transport="stdio",
                    caller=caller_id,
                    request_id=None,
                    idempotent=False,
                    success=False,
                    error_code="TOOL_NOT_FOUND",
                    duration_ms=0.0,
                )
            if not result.success:
                err_msg = scrub_sensitive_data(f"Error executing tool '{name}': {result.error}")
                logger.error(err_msg)
                return CallToolResult(
                    content=[TextContent(type="text", text=err_msg)],
                    isError=True,
                )

            if isinstance(result.data, (dict, list)):
                text = json.dumps(result.data, ensure_ascii=False, indent=2)
            else:
                text = str(result.data)

            return CallToolResult(
                content=[TextContent(type="text", text=text)],
                isError=False,
            )
        except Exception as exc:
            err_msg = scrub_sensitive_data(f"Unhandled exception in tool '{name}': {exc}")
            logger.error(err_msg)
            return CallToolResult(
                content=[TextContent(type="text", text=err_msg)],
                isError=True,
            )
        finally:
            reset_invocation_context(inv_tokens)

    return server


async def run_server(server_name: str) -> None:
    """Menjalankan siklus hidup server modular via transport stdio."""
    clean_name = _clean_server_name(server_name)
    logger.info("Initializing MCP Server '%s' in stdio mode...", clean_name)

    module_path = f"servers.{clean_name}.main"
    mod = __import__(module_path, fromlist=["app", "TOOL_MODULES"])
    app = getattr(mod, "app", None)
    tool_modules = getattr(mod, "TOOL_MODULES", [])

    server = create_stdio_server(clean_name)

    # 1. Jalankan lifespan context app (inisialisasi DB, preflight model, dsb.)
    lifespan_cm = (
        app.router.lifespan_context(app) if (app and hasattr(app, "router")) else None
    )

    async def _start_mcp_loop():
        # Pastikan tools ter-discover jika lifespan tidak melakukannya
        if not _get_server_tools(clean_name) and tool_modules:
            await discover_tools(tool_modules)

        server_tool_names = list(_get_server_tools(clean_name))
        logger.info(
            "Server '%s' ready with %d tools: %s",
            clean_name,
            len(server_tool_names),
            server_tool_names,
        )

        # Pulihkan stdout dan stdin asli tepat sebelum loop stdio dimulai
        sys.stdout = _original_stdout
        sys.stdin = _original_stdin

        async with stdio_server() as (read_stream, write_stream):
            logger.info("MCP stdio transport connected. Running server loop...")
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )

    if lifespan_cm:
        async with lifespan_cm:
            await _start_mcp_loop()
    else:
        await _start_mcp_loop()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Universal MCP Stdio Runner untuk Modular MCP Servers"
    )
    parser.add_argument(
        "server_name",
        type=str,
        help="Nama server modular (misal: core, memory, knowledge, skills, office)",
    )
    args = parser.parse_args()

    _redirect_stdio_to_stderr()
    try:
        asyncio.run(run_server(args.server_name))
    except (KeyboardInterrupt, asyncio.CancelledError):
        logger.info("Server dihentikan oleh sinyal penghentian.")
    except Exception as exc:
        logger.exception("Fatal error pada stdio runner: %s", exc)
        sys.exit(1)
    finally:
        sys.stdout = _original_stdout
        sys.stdin = _original_stdin
        builtins.print = _original_print


if __name__ == "__main__":
    main()
