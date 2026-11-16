#!/usr/bin/env python3
"""
Benchmark script for TASK-111: Meta-Tool Discovery
Measures:
1. Output character size of handle_list_tools() for Full, Slim, and Meta modes.
2. Latency of direct tool call vs. 2 round-trips (search + call).
"""
import sys
import os
from pathlib import Path
import asyncio
import time
import json
import contextvars

# Setup path
project_root = Path(__file__).parent.parent / "core" / "mcp-unified"
sys.path.insert(0, str(project_root))
os.environ.setdefault("PYTHONPATH", str(project_root))

from mcp_server_sse import is_slim_mode, is_meta_mode, handle_list_tools, handle_call_tool
from execution.registry import registry

# Mock a fast tool for benchmarking
@registry.register(name="benchmark_dummy", description_short="A fast dummy tool", category="test")
async def benchmark_dummy(text: str) -> str:
    return f"echo {text}"

async def run_benchmarks():
    print("=== TASK-111 Meta Mode Benchmark ===")
    
    # 1. Measure handle_list_tools size
    print("\n--- Output Size Measurement (characters) ---")
    
    # Full mode
    is_slim_mode.set(False)
    is_meta_mode.set(False)
    full_tools = await handle_list_tools()
    # Serialize similar to MCP transport
    full_json = json.dumps([t.model_dump() if hasattr(t, "model_dump") else t.dict() for t in full_tools])
    print(f"Full mode chars: {len(full_json)}")
    
    # Slim mode
    is_slim_mode.set(True)
    is_meta_mode.set(False)
    slim_tools = await handle_list_tools()
    slim_json = json.dumps([t.model_dump() if hasattr(t, "model_dump") else t.dict() for t in slim_tools])
    print(f"Slim mode chars: {len(slim_json)}")
    
    # Meta mode
    is_slim_mode.set(False)
    is_meta_mode.set(True)
    meta_tools = await handle_list_tools()
    meta_json = json.dumps([t.model_dump() if hasattr(t, "model_dump") else t.dict() for t in meta_tools])
    print(f"Meta mode chars: {len(meta_json)}")
    
    # 2. Measure Latency
    print("\n--- Latency Measurement (ms) ---")
    ITERATIONS = 100
    
    # Direct Call (Meta=False)
    is_meta_mode.set(False)
    start_time = time.perf_counter()
    for _ in range(ITERATIONS):
        await handle_call_tool("benchmark_dummy", {"text": "hello"})
    direct_latency = (time.perf_counter() - start_time) / ITERATIONS * 1000
    
    # Meta Mode (Search + Call)
    is_meta_mode.set(True)
    start_time = time.perf_counter()
    for _ in range(ITERATIONS):
        # Round 1: Search
        await handle_call_tool("search_tools", {"query": "benchmark"})
        # Round 2: Call
        await handle_call_tool("call_tool", {"name": "benchmark_dummy", "arguments": {"text": "hello"}})
    meta_latency = (time.perf_counter() - start_time) / ITERATIONS * 1000
    
    print(f"Direct call avg latency: {direct_latency:.2f} ms")
    print(f"Meta mode (search + call) avg latency: {meta_latency:.2f} ms")
    print(f"Overhead: {meta_latency - direct_latency:.2f} ms")

if __name__ == "__main__":
    asyncio.run(run_benchmarks())
