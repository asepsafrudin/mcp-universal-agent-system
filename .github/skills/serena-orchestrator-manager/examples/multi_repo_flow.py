#!/usr/bin/env python3
"""
Contoh Alur Pemrograman Multi-Repo Switching dengan SerenaInstancePool.
"""

import asyncio
from pathlib import Path
import sys

# Setup import path
_MCP_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_MCP_ROOT / "core" / "mcp-unified"))

from tools.serena.instance_pool import get_pool


async def example_multi_repo_workflow():
    pool = get_pool()

    print("=== 1. Acquire Instance untuk Repo 'MCP' ===")
    mcp_inst = await pool.acquire("MCP")
    print(f"✅ Repo MCP aktif di Port {mcp_inst.port} (PID: {mcp_inst.pid})")
    print(f"   SSE Endpoint: {mcp_inst.sse_url}")

    # Lakukan symbol operations di repo MCP...
    # misal: find_symbol("BaseTool")

    print("\n=== 2. Switch ke Repo 'korespondensi-server' ===")
    kor_inst = await pool.acquire("korespondensi-server")
    print(f"✅ Repo Korespondensi aktif di Port {kor_inst.port} (PID: {kor_inst.pid})")
    print(f"   SSE Endpoint: {kor_inst.sse_url}")

    # Lakukan symbol operations di repo korespondensi tanpa membuang cache MCP...
    # misal: find_symbol("SuratMasuk")

    print("\n=== 3. Cek Status Seluruh Pool ===")
    instances = pool.list_instances()
    for inst in instances:
        print(f"   • Project: {inst['project']:20} | Port: {inst['port']} | Status: {inst['status']}")

    print("\n=== 4. Release / Cleanup Instance ===")
    await pool.release(mcp_inst)
    await pool.release(kor_inst)
    print("✅ Kedua instance kembali ke status READY untuk tugas berikutnya.")


if __name__ == "__main__":
    asyncio.run(example_multi_repo_workflow())
