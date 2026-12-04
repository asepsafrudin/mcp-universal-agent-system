"""Matriks kontrak MCP — transport stdio (Fase 5 / F5.1).

Untuk **setiap** server di `config/modular-servers.json`, tes ini menjalankan
`servers.stdio_runner <id>` sebagai proses terpisah lalu memeriksa kontrak
protokol dari sisi klien MCP:

1. `initialize` mengembalikan `protocolVersion`, `serverInfo.name` yang sesuai, dan
   kapabilitas `tools`.
2. `tools/list` mengembalikan jumlah tool yang **sama dengan manifest**, nama unik,
   serta `inputSchema` berbentuk objek JSON Schema.
3. `tools/call` lintas domain **ditolak** (`isError`), membuktikan registry ber-scope
   (bukan sekadar daftar yang kebetulan cocok).

Tidak memakai kredensial, jaringan, atau layanan eksternal: seluruh server dijalankan
sebagai proses lokal dengan interpreter proyek.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "config" / "modular-servers.json").read_text(encoding="utf-8"))
SERVERS: Tuple[Tuple[str, int], ...] = tuple(
    (spec["id"], int(spec["expected_tools"])) for spec in MANIFEST["servers"]
)
CALL_TIMEOUT = 120.0
# Tool milik domain lain, dipakai untuk membuktikan penolakan lintas domain.
CROSS_TOOL = {"core": "memory_save"}
DEFAULT_CROSS_TOOL = "read_file"


async def _contract_snapshot(server_id: str) -> Dict[str, Any]:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "servers.stdio_runner", server_id],
        cwd=str(ROOT),
        env={**os.environ},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await asyncio.wait_for(session.initialize(), CALL_TIMEOUT)
            listed = await asyncio.wait_for(session.list_tools(), CALL_TIMEOUT)
            cross = await asyncio.wait_for(
                session.call_tool(CROSS_TOOL.get(server_id, DEFAULT_CROSS_TOOL), {}),
                CALL_TIMEOUT,
            )
    return {"init": init, "tools": listed.tools, "cross": cross}


# TASK-349 Fase F: DB MemForge adalah artefak data (biner, tidak di-commit).
# Tanpa DB, parameter `memory` dilewati agar job manual tidak gagal karena absen data.
_MEMORY_DB = Path(__file__).resolve().parents[2] / "storage" / "admin_data" / "memory_v2.db"
if not _MEMORY_DB.is_file():
    SERVERS = [(s, t) for s, t in SERVERS if s != "memory"]


@pytest.mark.asyncio
@pytest.mark.parametrize("server_id,expected_tools", SERVERS, ids=[s for s, _ in SERVERS])
async def test_kontrak_stdio_server(server_id, expected_tools):
    snapshot = await _contract_snapshot(server_id)

    init = snapshot["init"]
    assert init.protocolVersion, f"{server_id}: protocolVersion kosong"
    assert init.serverInfo.name == f"mcp-{server_id}-server", init.serverInfo
    assert init.capabilities.tools is not None, f"{server_id}: kapabilitas tools tidak diumumkan"

    tools = snapshot["tools"]
    nama = [tool.name for tool in tools]
    assert len(tools) == expected_tools, (
        f"{server_id}: {len(tools)} tool, manifest mengharapkan {expected_tools}"
    )
    assert len(nama) == len(set(nama)), f"{server_id}: nama tool duplikat"
    for tool in tools:
        assert tool.name and tool.description, f"{server_id}: tool tanpa nama/deskripsi"
        skema = tool.inputSchema
        assert skema.get("type") == "object", f"{server_id}/{tool.name}: inputSchema bukan object"
        assert isinstance(skema.get("properties"), dict), (
            f"{server_id}/{tool.name}: inputSchema tanpa properties"
        )

    cross = snapshot["cross"]
    assert cross.isError is True, (
        f"{server_id}: tool lintas domain dieksekusi, bukan ditolak"
    )
