"""
MCP ULA Server - Stdio Protocol Runner.

Menyediakan antarmuka Stdio (standar Model Context Protocol) untuk
mcp-ula-server agar dapat diintegrasikan langsung dengan client
lokal seperti Antigravity IDE, Claude Code, Cline, dan agent runner.
"""
from __future__ import annotations

import asyncio
import builtins
import json
import logging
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
logger = logging.getLogger("mcp-ula-stdio")

from mcp.server import Server  # noqa: E402
from mcp.server.stdio import stdio_server  # noqa: E402
from mcp.types import TextContent, Tool  # noqa: E402

from servers.base import discover_tools, tool_registry  # noqa: E402
from servers.ula.main import TOOL_MODULES, _tool_to_mcp_schema  # noqa: E402

INSTRUCTIONS = (
    "SOP mcp-ula-server (Unit Layanan Administrasi Ditjen Bina Pembangunan Daerah): "
    "1) Gunakan ula_register_intake untuk mencatat penerimaan berkas dari luar SRIKANDI (loket fisik, kurir, WA) "
    "dan menerbitkan nomor resi sementara tanda terima. Jika ada lampiran PDF, sertakan lampiran_path agar metadata "
    "dapat diekstrak otomatis. Untuk input/verifikasi metadata terstruktur di LibreChat, gunakan display_interactive_form "
    "dengan preset='ula_intake' (atau preset='ula_koreksi' untuk koreksi pasca-registrasi). "
    "2) Gunakan ula_track_disposisi_sla untuk memantau status disposisi yang mendekati atau melewati batas SLA 3 hari. "
    "3) Gunakan ula_check_klasifikasi_dan_pra_kirim sebelum naskah diajukan ke pimpinan atau diunggah ke SRIKANDI "
    "untuk memverifikasi kelengkapan kode klasifikasi kearsipan (Permendagri 83/2022) dan lampiran. "
    "4) PENGINGAT TERKONTROL: ula_dispatch_sla_reminder bersifat HITL (Human-in-the-Loop). Jangan set approved_by_operator=True "
    "tanpa persetujuan eksplisit dari operator/pengguna. "
    "5) Gunakan ula_generate_daily_rekap untuk rekapitulasi harian operasional persuratan dan disposisi ULA. "
    "6) Gunakan ula_discovery_get_status untuk memeriksa progres dan data wawancara penemuan SOP operasional ULA. "
    "7) Gunakan ula_search_archive untuk mencari arsip surat korespondensi secara realtime di Supabase (ula_archive_correspondence) beserta tautan Google Drive berkas asli. "
    "8) Gunakan ula_search_srikandi_archive untuk mencari arsip naskah SRIKANDI (surat_masuk, verifikasi_naskah, lampiran PDF/DOCX, verifikator, penandatangan, dan linimasa disposisi). "
    "9) Gunakan ula_search_korespondensi_bangda dan ula_track_surat_detail untuk pencarian dan tracking real-time surat masuk internal (Nota Dinas), eksternal, dan surat keluar lintas seluruh unit Ditjen Bangda (tidak terbatas pada PUU)."
)


def create_ula_stdio_server() -> Server:
    server = Server("mcp-ula-server")

    @server.list_tools()
    async def handle_list_tools() -> List[Tool]:
        tools: List[Tool] = []
        for defn in tool_registry.get_all_definitions():
            mcp_def = _tool_to_mcp_schema(defn)
            tools.append(
                Tool(
                    name=mcp_def["name"],
                    description=mcp_def.get("description", ""),
                    inputSchema=mcp_def.get("inputSchema", {}),
                )
            )
        return tools

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: Dict[str, Any] | None) -> List[TextContent]:
        args = arguments or {}
        result = await tool_registry.execute_tool(name, args)
        if result.success:
            return [
                TextContent(
                    type="text",
                    text=json.dumps(result.data, ensure_ascii=False, indent=2),
                )
            ]
        else:
            return [
                TextContent(
                    type="text",
                    text=f"ERROR [{result.error_code}]: {result.error}",
                )
            ]

    return server


async def run():
    logger.info("Initializing ULA Tools...")
    discovered = await discover_tools(TOOL_MODULES)
    logger.info("Discovered %d ULA tools: %s", discovered, tool_registry.list_tools())

    sys.stdout = _original_stdout
    sys.stdin = _original_stdin

    server = create_ula_stdio_server()
    async with stdio_server() as (read_stream, write_stream):
        logger.info("MCP ULA stdio transport connected.")
        init_options = server.create_initialization_options()
        init_options.instructions = INSTRUCTIONS
        await server.run(read_stream, write_stream, init_options)


def main():
    try:
        asyncio.run(run())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass


if __name__ == "__main__":
    main()
