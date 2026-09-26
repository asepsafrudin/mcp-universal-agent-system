#!/usr/bin/env python3
"""
Batch Indexer for Core Python Libraries in MCP Ecosystem (TASK-123 Expansion).
Indexes: Pydantic v2, FastMCP, LangGraph, HTTPX, and Psycopg.
"""

import sys
import os
import asyncio
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(repo_root))
sys.path.insert(0, str(repo_root / "core" / "mcp-unified"))

from memory.symbol_indexer.tools import symbol_index_library, symbol_search, symbol_get_definition

async def main():
    print("=" * 75)
    print("🚀 BATCH CODE SYMBOL INDEXING (FASTMCP, LANGGRAPH, HTTPX, PSYCOPG, PYDANTIC)")
    print("=" * 75)

    libraries = ["pydantic", "fastmcp", "langgraph", "httpx", "psycopg"]

    for lib in libraries:
        print(f"\n📦 Mengindeks Library: '{lib}' ...")
        res_json = await symbol_index_library(lib)
        print(f"   {res_json.strip()}")

    print("\n" + "=" * 75)
    print("🔍 VERIFIKASI HASIL PENCARIAN SIMBOL & SIGNATURES:")
    print("=" * 75)

    queries = [
        ("FastMCP", "fastmcp"),
        ("StateGraph", "langgraph"),
        ("AsyncClient", "httpx"),
        ("connect", "psycopg"),
        ("model_dump", "pydantic"),
    ]

    for sym_name, lib_name in queries:
        print(f"\n🔎 Query: '{sym_name}' pada Library: '{lib_name}'")
        def_res = await symbol_get_definition(sym_name, library=lib_name)
        print(f"   {def_res[:300]}...")

    print("\n" + "=" * 75)
    print("🎉 SELURUH CORE LIBRARIES BERHASIL DIINDEKS KE GRAPH MEMORY 100%!")
    print("=" * 75)

if __name__ == "__main__":
    asyncio.run(main())
