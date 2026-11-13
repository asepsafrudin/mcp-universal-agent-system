"""
MCP Office Server - Stdio Protocol Runner.

Menyediakan antarmuka Stdio (standar Model Context Protocol) untuk
mcp-office-server agar dapat diintegrasikan langsung dengan client
lokal seperti Antigravity IDE, Claude Code, Cline, dan agent runner.
"""
from __future__ import annotations

import asyncio
import builtins
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

# 1. Alihkan stdout ke stderr segera agar stream stdout bersih dari log/print sebelum handshake MCP
_original_stdout = sys.stdout
_original_stdin = sys.stdin
sys.stdout = sys.stderr

_original_print = builtins.print


def _stderr_print(*args: Any, **kwargs: Any) -> Any:
    kwargs.setdefault("file", sys.stderr)
    return _original_print(*args, **kwargs)


builtins.print = _stderr_print

# 2. Setup path dan logging ke stderr
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("mcp-office-stdio")

from mcp.server import Server  # noqa: E402
from mcp.server.stdio import stdio_server  # noqa: E402
from mcp.types import EmbeddedResource, ImageContent, TextContent, Tool  # noqa: E402

from servers.base import discover_tools, tool_registry  # noqa: E402
from servers.office.main import TOOL_MODULES, _tool_to_mcp_schema  # noqa: E402

INSTRUCTIONS = (
    "SOP mcp-office-server (Ditjen Bina Pembangunan Daerah): "
    "1) Gunakan query_preseden_naskah_dinas dan lookup_taksonomi_nota_dinas untuk memeriksa contoh naskah dinas masa lalu, aturan emas terpelajari, sekuens butir a-d, dan kode klasifikasi otomatis sebelum menyusun naskah. "
    "2) Gunakan lookup_struktur_bangda dan lookup_kode_klasifikasi_surat untuk memastikan nama jabatan, unit, dan nomor klasifikasi resmi. "
    "3) Gunakan allocate_nomor_puu untuk mengalokasikan nomor register digital resmi (Blok 501+) dan mencegah nomor ganda dengan register manual. "
    "4) WAJIB PRA-CETAK MARKDOWN: DILARANG langsung mencetak ke generate_nota_dinas tanpa persetujuan pengguna. Gunakan preview_nota_dinas_markdown untuk menyajikan pratinjau teks lengkap dalam format Markdown di chat/editor. "
    "5) INTERAKTIF PILIHAN PARAGRAF: Jika agen kurang yakin terhadap formulasi kalimat, tawarkan pilihan variasi redaksional (Opsi A / Opsi B) pada butir telaah atau pembuka kepada pengguna. "
    "6) Aturan redaksional wajib: dilarang memakai sapaan Bapak/Ibu/Saudara, dilarang memakai tanda kurung (...) dalam butir isi, hindari pola 'Judul: Penjelasan' di awal butir bernomor, dan cegah duplikasi substansi lintas-tier. "
    "7) Setelah disetujui, panggil generate_nota_dinas (Tier 1/2) atau generate_surat_dinas (Tier 3) dengan simpan ke /home/aseps/MCP/storage/naskah_dinas_output/<nama_file>.docx."
)

server = Server("mcp-office-server", instructions=INSTRUCTIONS)


@server.list_tools()
async def handle_list_tools() -> List[Tool]:
    """Mengembalikan seluruh tool yang terdaftar di mcp-office-server."""
    definitions = tool_registry.get_all_definitions()
    tools: List[Tool] = []
    for defn in definitions:
        schema = _tool_to_mcp_schema(defn)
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
) -> List[TextContent | ImageContent | EmbeddedResource]:
    """Mengeksekusi tool yang dipanggil melalui protokol MCP stdio."""
    try:
        result = await tool_registry.execute_tool(name, arguments or {})
        if not result.success:
            err_msg = f"Error executing tool '{name}': {result.error}"
            logger.error(err_msg)
            return [TextContent(type="text", text=err_msg)]

        if isinstance(result.data, (dict, list)):
            text = json.dumps(result.data, ensure_ascii=False, indent=2)
        else:
            text = str(result.data)

        return [TextContent(type="text", text=text)]
    except Exception as exc:
        err_msg = f"Unhandled exception in tool '{name}': {exc}"
        logger.exception(err_msg)
        return [TextContent(type="text", text=err_msg)]


async def main() -> None:
    """Entry point stdio runner."""
    logger.info("Initializing MCP Office Server (stdio mode)...")
    discovered = await discover_tools(TOOL_MODULES)
    logger.info(
        "Discovered %d tools: %s", discovered, tool_registry.list_tools()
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


if __name__ == "__main__":
    asyncio.run(main())
