"""Matriks kontrak MCP — transport stdio & pembekuan skema tool (Fase 5 / PRD v3.1 Fase 0).

Untuk **setiap** server di `config/modular-servers.json`, tes ini menjalankan
`servers.stdio_runner <id>` sebagai proses terpisah lalu memeriksa kontrak
protokol dari sisi klien MCP:

1. `initialize` mengembalikan `protocolVersion`, `serverInfo.name` yang sesuai, dan
   kapabilitas `tools`.
2. `tools/list` mengembalikan jumlah tool yang **sama dengan manifest**, nama unik,
   serta `inputSchema` berbentuk objek JSON Schema.
3. Pembekuan skema (TASK-358 Fase 0): membandingkan `name`, `description`, dan
   `inputSchema` setiap tool terhadap snapshot kanonik di
   `servers/tests/baselines/<id>.json` (set `MCP_UPDATE_CONTRACT_BASELINES=1` hanya
   ketika memperbarui baseline atas perubahan kontrak yang disetujui).
4. `tools/call` lintas domain **ditolak** (`isError`), membuktikan registry ber-scope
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
from typing import Any, Dict, List, Tuple

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BASELINES_DIR = Path(__file__).resolve().parent / "baselines"
MANIFEST = json.loads((ROOT / "config" / "modular-servers.json").read_text(encoding="utf-8"))
SERVERS: Tuple[Tuple[str, int], ...] = tuple(
    (spec["id"], int(spec["expected_tools"])) for spec in MANIFEST["servers"]
)
CALL_TIMEOUT = 120.0
# Tool milik domain lain, dipakai untuk membuktikan penolakan lintas domain.
CROSS_TOOL = {"core": "memory_save"}
DEFAULT_CROSS_TOOL = "read_file"


def _serialize_tools_baseline(server_id: str, server_name: str, tools: List[Any]) -> Dict[str, Any]:
    """Bentuk representasi JSON deterministik untuk baseline kontrak tool."""
    items = sorted(
        [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema,
            }
            for tool in tools
        ],
        key=lambda item: item["name"],
    )
    return {
        "server_id": server_id,
        "server_name": server_name,
        "tool_count": len(items),
        "tools": items,
    }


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
    expected_server_name = f"mcp-{server_id}-server"
    assert init.protocolVersion, f"{server_id}: protocolVersion kosong"
    assert init.serverInfo.name == expected_server_name, init.serverInfo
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

    # Pembekuan & perbandingan skema tool per server (TASK-358 Fase 0).
    actual_baseline = _serialize_tools_baseline(server_id, expected_server_name, tools)
    baseline_path = BASELINES_DIR / f"{server_id}.json"
    if os.environ.get("MCP_UPDATE_CONTRACT_BASELINES") == "1":
        BASELINES_DIR.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(actual_baseline, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    assert baseline_path.is_file(), (
        f"{server_id}: baseline skema belum ada di {baseline_path} "
        "(jalankan dengan MCP_UPDATE_CONTRACT_BASELINES=1 setelah persetujuan kontrak)"
    )
    expected_baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    expected_names = [t["name"] for t in expected_baseline.get("tools", [])]
    actual_names = [t["name"] for t in actual_baseline["tools"]]
    assert actual_names == expected_names, (
        f"{server_id}: daftar nama tool berubah dari baseline "
        f"(hilang={sorted(set(expected_names) - set(actual_names))}, "
        f"baru={sorted(set(actual_names) - set(expected_names))})"
    )
    for exp_tool, act_tool in zip(expected_baseline["tools"], actual_baseline["tools"]):
        tname = act_tool["name"]
        assert act_tool["description"] == exp_tool["description"], (
            f"{server_id}/{tname}: description berubah dari baseline"
        )
        assert act_tool["inputSchema"] == exp_tool["inputSchema"], (
            f"{server_id}/{tname}: inputSchema berubah dari baseline"
        )

    cross = snapshot["cross"]
    assert cross.isError is True, (
        f"{server_id}: tool lintas domain dieksekusi, bukan ditolak"
    )
