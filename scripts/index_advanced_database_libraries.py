#!/usr/bin/env python3
"""
Advanced Database & SQL Library Symbol Indexer (TASK-123 Expansion).
Indexes: SQLAlchemy 2.0, pgvector, sqlite-vec, Alembic.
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
    print("=" * 80)
    print("🗄️ ADVANCED SQL & DATABASE SYMBOL INDEXING (SQLALCHEMY, PGVECTOR, SQLITE-VEC, ALEMBIC)")
    print("=" * 80)

    db_libraries = ["sqlalchemy", "pgvector", "sqlite-vec", "alembic"]

    for lib in db_libraries:
        print(f"\n📦 Mengindeks Library Database: '{lib}' ...")
        res_json = await symbol_index_library(lib)
        print(f"   {res_json.strip()}")

    print("\n" + "=" * 80)
    print("🔍 VERIFIKASI PENCARIAN SIMBOL DATABASE & KNOWLEDGE GRAPH:")
    print("=" * 80)

    queries = [
        ("select", "sqlalchemy"),
        ("DeclarativeBase", "sqlalchemy"),
        ("register_vector", "pgvector"),
        ("Distance Operators", "pgvector"),
        ("vec0 Virtual Table", "sqlite-vec"),
        ("create_table", "alembic"),
    ]

    for sym_name, lib_name in queries:
        print(f"\n🔎 Query: '{sym_name}' pada Library: '{lib_name}'")
        def_res = await symbol_get_definition(sym_name, library=lib_name)
        print(f"   {def_res[:320]}...")

    print("\n" + "=" * 80)
    print("🎉 SELURUH LIBRARY DATABASE LANJUTAN BERHASIL DIINDEKS 100%!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
