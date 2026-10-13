"""
Bridge to convert MCP Unified tools into LangChain tools.

Phase 1 Upgrade (Roadmap Modernisasi):
- Role-aware dynamic tool loading (per user_segment)
- TTL-based cache instead of lru_cache(maxsize=1)
- Domain-scoped tool filtering (mencegah overfitting tools ke semua user)
- Thread-safe cache invalidation
"""
import sys
import time
import asyncio
import inspect
import threading
from typing import List, Any, Optional, Tuple
from langchain_core.tools import StructuredTool, ToolException
from pydantic import create_model

mcp_unified_path = "/home/aseps/MCP/core/mcp-unified"
if mcp_unified_path not in sys.path:
    sys.path.insert(0, mcp_unified_path)

try:
    from execution.registry import registry, ALLOWED_CATEGORIES
except ImportError:
    registry = None
    ALLOWED_CATEGORIES = []
    print("[MCP Bridge] Warning: Could not import registry from mcp-unified")

# =============================================================================
# DOMAIN → ALLOWED_CATEGORIES PREFIX MAP
# Maps user_segment to which MCP tool category prefixes are accessible.
# Prinsip Least Privilege: setiap segment hanya mendapat tools yang relevan.
# =============================================================================
DOMAIN_CATEGORY_MAP = {
    "superadmin": [
        "memory", "knowledge", "legal", "browser", "research",
        "docai", "scheduler", "gdrive", "gmail", "whatsapp",
        "sql", "vision", "file", "graph", "srikandi",
    ],
    "kantor": [
        "memory", "knowledge", "legal", "research",
        "docai", "scheduler", "vision",
    ],
    "keluarga": [
        "memory", "research",
    ],
    "ghs": [
        "memory", "research",
    ],
    "default": [
        "research",
    ],
}

# =============================================================================
# TTL-BASED TOOL CACHE (Thread-Safe)
# Refresh setiap 15 menit untuk pick up tool registrations baru.
# =============================================================================
_CACHE_TTL_SECONDS = 900  # 15 menit
_cache_lock = threading.Lock()
_tool_cache: dict = {}  # key: (user_segment, extra_domains_tuple) → (tools_list, expiry_ts)


def invalidate_tool_cache():
    """Force-invalidate tool cache. Dipanggil saat ada update tool registry."""
    with _cache_lock:
        _tool_cache.clear()
    print("[MCP Bridge] Tool cache di-invalidate.")


def _create_safe_args_schema(func: Any, model_name: str):
    """Creates a Pydantic model with primitive types to avoid JSON Schema generation errors."""
    sig = inspect.signature(func)
    fields = {}
    for param_name, param in sig.parameters.items():
        if param_name in ("self", "args", "kwargs"):
            continue

        field_type = str
        if param.annotation != inspect.Parameter.empty:
            if param.annotation == str:
                field_type = str
            elif param.annotation == int:
                field_type = int
            elif param.annotation == float:
                field_type = float
            elif param.annotation == bool:
                field_type = bool
            elif param.annotation == list:
                field_type = list
            elif param.annotation == dict:
                field_type = dict
            else:
                field_type = Any

        if param.default == inspect.Parameter.empty:
            fields[param_name] = (field_type, ...)
        else:
            fields[param_name] = (field_type, param.default)

    return create_model(model_name, **fields)


def _build_allowed_prefixes(user_segment: str, extra_domains: Optional[Tuple[str, ...]] = None) -> List[str]:
    """Menggabungkan prefix dari DOMAIN_CATEGORY_MAP + ALLOWED_CATEGORIES global + extra_domains."""
    segment_prefixes = DOMAIN_CATEGORY_MAP.get(user_segment, DOMAIN_CATEGORY_MAP["default"])
    base = list(ALLOWED_CATEGORIES) if ALLOWED_CATEGORIES else []

    combined = list(set(segment_prefixes + base))
    if extra_domains:
        combined = list(set(combined + list(extra_domains)))

    return combined


def _wrap_tool_func(tool_name: str):
    """Membuat sync wrapper yang aman untuk async MCP tool execution."""
    def sync_wrapper(*args, **kwargs) -> Any:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                result = [None]
                err = [None]

                def run_in_thread():
                    new_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(new_loop)
                    try:
                        result[0] = new_loop.run_until_complete(
                            registry.execute(tool_name, kwargs)
                        )
                    except Exception as e:
                        err[0] = e
                    finally:
                        new_loop.close()

                t = threading.Thread(target=run_in_thread)
                t.start()
                t.join(timeout=60)  # 60-detik timeout per tool call
                if err[0]:
                    raise err[0]
                return result[0]
            else:
                return loop.run_until_complete(registry.execute(tool_name, kwargs))
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(registry.execute(tool_name, kwargs))
        except Exception as e:
            raise ToolException(f"Error calling MCP tool '{tool_name}': {e}")

    return sync_wrapper


def get_dynamic_mcp_tools(
    user_segment: str = "default",
    extra_domains: Optional[Tuple[str, ...]] = None,
    max_tools: int = 64,
) -> List[StructuredTool]:
    """
    Mengambil tools dari MCP Unified Registry sesuai hak akses user_segment.

    Args:
        user_segment: Role pengguna ('superadmin', 'kantor', 'keluarga', 'ghs', 'default').
        extra_domains: Tuple of additional category prefixes to include (optional).
        max_tools: Batas maksimum tools yang di-load (default 64, kurangi context window pollution).

    Returns:
        List of LangChain StructuredTool objects.
    """
    if not registry:
        return []

    cache_key = (user_segment, extra_domains or ())
    now = time.time()

    # Cek cache
    with _cache_lock:
        if cache_key in _tool_cache:
            cached_tools, expiry = _tool_cache[cache_key]
            if now < expiry:
                print(f"[MCP Bridge] Cache HIT for segment='{user_segment}' ({len(cached_tools)} tools)")
                return cached_tools

    allowed_prefixes = _build_allowed_prefixes(user_segment, extra_domains)
    print(f"[MCP Bridge] Building tools for segment='{user_segment}', prefixes={allowed_prefixes[:5]}...")

    mcp_tools = []
    registered_tools = registry.list_tools()

    for t in registered_tools:
        if len(mcp_tools) >= max_tools:
            print(f"[MCP Bridge] Limit {max_tools} tools tercapai untuk segment '{user_segment}'.")
            break

        tool_name = t["name"]

        # Filter berdasarkan allowed prefixes
        if not any(tool_name.lower().startswith(p.lower()) for p in allowed_prefixes):
            continue

        tool_desc = t.get("description", "MCP Tool")
        tool_func = registry.get_tool(tool_name)

        if tool_func:
            try:
                safe_schema = _create_safe_args_schema(tool_func, f"{tool_name}_schema")
                langchain_tool = StructuredTool(
                    name=tool_name,
                    description=tool_desc,
                    func=_wrap_tool_func(tool_name),
                    args_schema=safe_schema,
                    handle_tool_error=True,
                )

                # Patch arun untuk native async support
                async def patched_arun(_name=tool_name, **kwargs):
                    return await registry.execute(_name, kwargs)

                langchain_tool._arun = patched_arun
                mcp_tools.append(langchain_tool)
            except Exception as e:
                print(f"[MCP Bridge] Gagal membungkus tool '{tool_name}': {e}")

    # Simpan ke cache
    with _cache_lock:
        _tool_cache[cache_key] = (mcp_tools, now + _CACHE_TTL_SECONDS)

    print(f"[MCP Bridge] Loaded {len(mcp_tools)} tools for segment='{user_segment}'")
    return mcp_tools
