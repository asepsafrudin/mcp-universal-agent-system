#!/usr/bin/env python3
"""
Pre-indexing script for Core Python Libraries into Redis 3-Layer Symbol Cache (TASK-125).
Indexes pydantic, mcp, fastapi, asyncpg, httpx to enable ultra-low token lookup for AI coding agents.
"""

import sys
import os
import asyncio
import importlib
import importlib.metadata
import inspect
from pathlib import Path
from datetime import datetime

# Set up project path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from memory.working import working_memory
from memory.symbol_indexer.schema import LibraryMetaIndex, SnippetItem, UsagePatternItem, SnippetReference
from memory.symbol_indexer.extractor import SymbolExtractor
from memory.symbol_indexer.redis_cache import symbol_redis_cache


CORE_LIBRARIES = [
    "pydantic",
    "mcp",
    "fastapi",
    "httpx",
    "asyncpg",
    "langgraph",
    "fitz",
    "openpyxl",
    "docx",
    "structlog",
    "redis",
    "tiktoken"
]

# Standard curated usage patterns for popular core symbols to boost agent precision
CURATED_PATTERNS = {
    "pydantic.BaseModel.model_validate": {
        "patterns": [
            ("parsing dictionary into typed schema", "snippet:pydantic:core:001", 1),
            ("deserializing API payload with strict validation", "snippet:pydantic:core:002", 2)
        ],
        "snippets": [
            ("snippet:pydantic:core:001", "class UserModel(BaseModel):\n    id: int\n    name: str\n\nuser = UserModel.model_validate(raw_dict)"),
            ("snippet:pydantic:core:002", "model_obj = MySchema.model_validate(data, strict=True)")
        ],
        "related": ["pydantic.BaseModel.model_dump", "pydantic.ValidationError"]
    },
    "mcp.server.Server": {
        "patterns": [
            ("initializing MCP server instance", "snippet:mcp:core:001", 1)
        ],
        "snippets": [
            ("snippet:mcp:core:001", "from mcp.server import Server\n\nserver = Server('my-mcp-service')")
        ],
        "related": ["mcp.server.stdio.stdio_server", "mcp.types.Tool"]
    },
    "fastapi.FastAPI": {
        "patterns": [
            ("instantiating FastAPI application", "snippet:fastapi:core:001", 1)
        ],
        "snippets": [
            ("snippet:fastapi:core:001", "from fastapi import FastAPI\n\napp = FastAPI(title='My API', version='1.0')")
        ],
        "related": ["fastapi.APIRouter", "fastapi.Depends"]
    },
    "langgraph.graph.StateGraph": {
        "patterns": [
            ("defining agent state workflow graph", "snippet:langgraph:core:001", 1)
        ],
        "snippets": [
            ("snippet:langgraph:core:001", "from langgraph.graph import StateGraph, START, END\n\nworkflow = StateGraph(MyState)\nworkflow.add_node('step_1', step_fn)\nworkflow.add_edge(START, 'step_1')\napp = workflow.compile()")
        ],
        "related": ["langgraph.graph.START", "langgraph.graph.END"]
    },
    "fitz.open": {
        "patterns": [
            ("opening PDF file for text extraction", "snippet:fitz:core:001", 1)
        ],
        "snippets": [
            ("snippet:fitz:core:001", "import fitz\n\ndoc = fitz.open(pdf_path)\nfor page in doc:\n    text = page.get_text()")
        ],
        "related": ["fitz.Document", "fitz.Page"]
    },
    "redis.asyncio.Redis": {
        "patterns": [
            ("connecting to async Redis server", "snippet:redis:core:001", 1)
        ],
        "snippets": [
            ("snippet:redis:core:001", "import redis.asyncio as redis\n\nr = redis.from_url('redis://localhost:6379/0', decode_responses=True)\nawait r.set('my_key', 'val', ex=3600)")
        ],
        "related": ["redis.asyncio.from_url"]
    }
}


async def index_library(library_name: str, force: bool = False):
    print(f"\n[INFO] Starting index process for library: '{library_name}'...", flush=True)
    
    # 1. Detect version
    try:
        ver = importlib.metadata.version(library_name)
    except Exception:
        try:
            mod = importlib.import_module(library_name)
            ver = getattr(mod, "__version__", "1.0.0")
        except Exception as e:
            print(f"[ERROR] Could not import or find version for '{library_name}': {e}", flush=True)
            return False

    print(f"       Detected version: {ver}", flush=True)

    # 2. Check staleness in Redis
    if not force:
        is_stale = await symbol_redis_cache.is_stale(library_name, ver)
        if not is_stale:
            meta = await symbol_redis_cache.get_meta(library_name, ver)
            print(f"[SKIP] Library '{library_name}' v{ver} is already indexed and fresh ({meta.total_symbols} symbols). Use --force to re-index.", flush=True)
            return True

    # 3. Import top module & submodules
    try:
        mod = importlib.import_module(library_name)
    except Exception as e:
        print(f"[ERROR] Failed to import module '{library_name}': {e}", flush=True)
        return False

    KNOWN_SUBMODULES = {
        "mcp": [
            "mcp.server", "mcp.server.stdio", "mcp.server.sse", "mcp.server.fastmcp",
            "mcp.types", "mcp.client", "mcp.client.stdio"
        ],
        "pydantic": [],
        "fastapi": [
            "fastapi.routing", "fastapi.params", "fastapi.responses",
            "fastapi.exceptions", "fastapi.security"
        ],
        "httpx": [
            "httpx._client", "httpx._models"
        ],
        "asyncpg": [
            "asyncpg.connection", "asyncpg.pool"
        ],
        "langgraph": [
            "langgraph.graph", "langgraph.pregel"
        ],
        "fitz": [],
        "openpyxl": [
            "openpyxl.workbook", "openpyxl.worksheet"
        ],
        "docx": [],
        "structlog": [
            "structlog.stdlib"
        ],
        "redis": [
            "redis.asyncio"
        ],
        "tiktoken": []
    }



    import pkgutil
    extractor = SymbolExtractor(library_name=library_name)
    symbols, usages, snippets = extractor.extract_symbol_items_from_module(mod)

    # Safe submodule indexing
    sub_list = KNOWN_SUBMODULES.get(library_name, [])
    for submod_name in sub_list:
        try:
            submod = importlib.import_module(submod_name)
            sub_syms, sub_u, sub_s = extractor.extract_symbol_items_from_module(submod)
            symbols.extend(sub_syms)
            usages.extend(sub_u)
            snippets.extend(sub_s)
        except Exception as ex:
            print(f"       [WARN] Could not index submodule '{submod_name}': {ex}")

    # Deduplicate symbols by symbol_path
    unique_symbols = {}
    for s in symbols:
        unique_symbols[s.symbol_path] = s
    symbols = list(unique_symbols.values())


    # 4. Inject curated patterns if any

    for sym_path, cur_data in CURATED_PATTERNS.items():
        if sym_path.startswith(library_name):
            pattern_refs = [
                SnippetReference(context=ctx, snippet_ref=s_ref, frequency_rank=rank)
                for ctx, s_ref, rank in cur_data["patterns"]
            ]
            usages.append(UsagePatternItem(
                symbol_path=sym_path,
                common_patterns=pattern_refs,
                related_symbols=cur_data.get("related", [])
            ))
            for s_id, s_code in cur_data.get("snippets", []):
                snippets.append(SnippetItem(
                    snippet_id=s_id.split(":")[-1],
                    code=s_code,
                    validated=True
                ))

    # 5. Store into Redis
    total_saved = await symbol_redis_cache.batch_set_symbols(library_name, ver, symbols)
    for u in usages:
        await symbol_redis_cache.set_usage(library_name, ver, u)
    for s in snippets:
        await symbol_redis_cache.set_snippet(library_name, ver, s)

    meta = LibraryMetaIndex(
        library=library_name,
        version=ver,
        indexed_at=datetime.utcnow().isoformat(),
        indexer="serena+ast",
        total_symbols=len(symbols),
        index_status="complete",
        stale_after_days=30
    )
    await symbol_redis_cache.set_meta(meta)

    total_tokens_est = sum(s.token_cost_cached for s in symbols)
    print(f"[SUCCESS] Indexed '{library_name}' v{ver}: {len(symbols)} symbols, {len(usages)} usage patterns, {len(snippets)} snippets.")
    print(f"          Total cached symbol token payload: ~{total_tokens_est} tokens (Avg: ~{total_tokens_est // max(1, len(symbols))} tokens/symbol).")
    return True


async def main():
    force = "--force" in sys.argv
    libs = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    target_libs = libs if libs else CORE_LIBRARIES

    print("=" * 60)
    print("SERENA 3-LAYER SYMBOL CACHE PRE-INDEXER")
    print(f"Target Libraries: {target_libs}")
    print(f"Force re-index: {force}")
    print("=" * 60)

    await working_memory.connect()

    success_count = 0
    for lib in target_libs:
        ok = await index_library(lib, force=force)
        if ok:
            success_count += 1

    print("\n" + "=" * 60)
    print(f"Indexing complete! Successfully indexed {success_count}/{len(target_libs)} libraries.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
