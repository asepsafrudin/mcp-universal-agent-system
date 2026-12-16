"""
Bridge to convert Modular MCP Server tools (`servers/`) into MAF / LangChain dynamic tools.

Phase 2 Upgrade (Modular Suite Alignment):
- Auto-discovers tools directly from modular `servers/` (`servers.legal`, `servers.office`, `servers.ula`, `servers.memory`, `servers.knowledge`)
- Role-aware dynamic tool loading per `user_segment` (`superadmin`, `kantor`, `keluarga`, `ghs`, `default`)
- Exposes Vane v1.12.2 + Lightpanda V8 tools (`vane_search`, `vane_legal_search`, `vane_deep_research`, `vane_scrape_url`, `vane_7pillars_analyze`) dynamically to Satria Bot and specialist agents
- Thread-safe TTL cache (15 minutes)
"""
from __future__ import annotations

import asyncio
import importlib
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import Field, create_model
REPO_ROOT = Path("/home/aseps/MCP")
ORCH_ROOT = Path(__file__).resolve().parent
# Hanya tambahkan REPO_ROOT di akhir sys.path agar package `shared/` milik ai-orchestrator tidak tertimpa `core/shared`
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))
if str(ORCH_ROOT) not in sys.path:
    sys.path.insert(0, str(ORCH_ROOT))

from shared.tool_adapter import HybridFunctionTool

try:
    from servers.base import BaseTool, ToolDefinition, tool_registry
except ImportError:
    tool_registry = None
    print("[MCP Bridge] Warning: Could not import servers.base.tool_registry")

# Modul tool kanonik dari suite modular `servers/`
MODULAR_TOOL_MODULES = [
    "servers.legal.tools.research_tools",
    "servers.legal.tools.verification_tools",
    "servers.legal.tools.bphn_tools",
    "servers.legal.tools.dim_audit_tools",
    "servers.ula.tools.intake_tools",
    "servers.ula.tools.sla_tools",
]

_discovery_lock = threading.Lock()
_discovered_once = False


def _ensure_modular_tools_discovered() -> None:
    """Import modul tool modular agar terdaftar di `tool_registry`."""
    global _discovered_once
    if tool_registry is None:
        return
    with _discovery_lock:
        if _discovered_once and len(tool_registry._tools) > 0:
            return
        for mod_path in MODULAR_TOOL_MODULES:
            try:
                if mod_path in sys.modules:
                    importlib.reload(sys.modules[mod_path])
                else:
                    importlib.import_module(mod_path)
            except Exception as exc:
                print(f"[MCP Bridge] Skip module {mod_path}: {exc}")
        _discovered_once = True


def get_registered_tool_count() -> int:
    """Jumlah tool modular yang sudah ter-discovery di `tool_registry` (untuk /health)."""
    _ensure_modular_tools_discovered()
    if tool_registry is None:
        return 0
    try:
        return len(tool_registry.list_tools())
    except Exception:
        return len(getattr(tool_registry, "_tools", {}) or {})


# =============================================================================
# DOMAIN → ALLOWED_CATEGORIES PREFIX MAP
# Maps user_segment to which MCP tool prefixes are accessible.
# Prinsip Least Privilege: setiap segment hanya mendapat tools yang relevan.
# =============================================================================
DOMAIN_CATEGORY_MAP = {
    "superadmin": [
        "vane_", "legal_", "ula_", "memory", "knowledge", "browser", "research",
        "docai", "scheduler", "gdrive", "gmail", "whatsapp",
        "sql", "vision", "file", "graph", "srikandi",
    ],
    "kantor": [
        "vane_", "legal_", "ula_", "memory", "knowledge", "research",
        "docai", "scheduler", "vision",
    ],
    "keluarga": [
        "vane_search", "vane_scrape_url", "memory", "research",
    ],
    "ghs": [
        "vane_search", "memory", "research",
    ],
    "default": [
        "vane_search", "vane_scrape_url", "research",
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
    global _discovered_once
    with _cache_lock:
        _tool_cache.clear()
        _discovered_once = False
    print("[MCP Bridge] Tool cache di-invalidate.")


_JSON_TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": float,
    "boolean": bool,
    "array": list,
    "object": dict,
}


def _create_schema_from_tool_definition(defn: ToolDefinition, model_name: str):
    """Bangun Pydantic input_model dari `ToolDefinition` modular server."""
    fields: Dict[str, Any] = {}
    for param in defn.parameters:
        py_type = _JSON_TYPE_MAP.get(param.type, Any)
        if param.required and param.default is None:
            fields[param.name] = (py_type, Field(..., description=param.description))
        else:
            default_val = param.default
            fields[param.name] = (Optional[py_type], Field(default=default_val, description=param.description))
    return create_model(model_name, **fields)


def _build_allowed_prefixes(user_segment: str, extra_domains: Optional[Tuple[str, ...]] = None) -> List[str]:
    """Menggabungkan prefix dari DOMAIN_CATEGORY_MAP + extra_domains."""
    segment_prefixes = DOMAIN_CATEGORY_MAP.get(user_segment, DOMAIN_CATEGORY_MAP["default"])
    combined = list(set(segment_prefixes))
    if extra_domains:
        combined = list(set(combined + list(extra_domains)))
    return combined


# =============================================================================
# TASK-355 Fase C: transport MCP native (MCPStdioTool) dengan fallback in-process.
# ORCHESTRATOR_MCP_TRANSPORT=inprocess (default) | mcp. Hanya kernel chat SATRIA
# (lewat get_dynamic_mcp_tools) yang mengkonsumsi jalur ini; HASANAH tetap
# zero-leakage (tool lokal GHS, tanpa tool modular).
# =============================================================================
MCP_TRANSPORT_DOMAINS = ("knowledge", "legal", "ula")

DOMAIN_PREFIX_MAP: Dict[str, Tuple[str, ...]] = {
    "knowledge": ("knowledge",),
    "legal": ("vane_", "legal_"),
    "ula": ("ula_",),
}

MCP_DOMAIN_PREFIXES = frozenset(p for ps in DOMAIN_PREFIX_MAP.values() for p in ps)


def get_transport_mode() -> str:
    """Mode transport tool orkestrator: 'inprocess' (default) atau 'mcp'."""
    return os.environ.get("ORCHESTRATOR_MCP_TRANSPORT", "inprocess").strip().lower()


# Allowlist statis per domain (deny-by-default). Diambil dari registry aktual:
# legal=12 (7 legal_* + 5 vane_*), ula=6, knowledge=5 (RAG read-only).
# Subset konservatif sengaja: hanya tool yang diverifikasi namanya, bukan import runtime.
DOMAIN_TOOL_SETS: Dict[str, Tuple[str, ...]] = {
    "knowledge": (
        "knowledge_index",
        "knowledge_search",
        "knowledge_reindex",
        "knowledge_forget_project",
        "knowledge_stats",
    ),
    "legal": (
        "vane_search",
        "vane_legal_search",
        "vane_deep_research",
        "vane_scrape_url",
        "vane_7pillars_analyze",
        "legal_verify_jurisdiction",
        "legal_verify_hierarchy",
        "legal_harmonization_matrix",
        "legal_opinion_irac",
        "legal_evaluate_bphn_6d",
        "legal_audit_dim_docx",
        "legal_compare_dim_versions",
    ),
    "ula": (
        "ula_register_intake",
        "ula_search_intake",
        "ula_update_intake_status",
        "ula_get_register_status",
        "ula_track_disposisi_sla",
        "ula_dispatch_sla_reminder",
    ),
}


def get_mcp_transport_tools(user_segment: str) -> List[Any]:
    """Bangun `MCPStdioTool` untuk domain eligible bila `ORCHESTRATOR_MCP_TRANSPORT='mcp'`.

    RBAC tetap ditegakkan: `allowed_tools` per domain dipotong oleh prefix yang diizinkan
    segmen, sehingga tool di luar segmen tetap tidak bisa dipanggil. Kembali `[]`
    (fallback in-process) bila mode non-mcp atau pembangunan gagal — tidak pernah
    menggagalkan sesi chat.
    """
    if get_transport_mode() != "mcp":
        return []

    prefixes = _build_allowed_prefixes(user_segment)
    tools: List[Any] = []
    try:
        from core.agent_framework.mcp_registry import DynamicMCPRegistry

        registry = DynamicMCPRegistry()
        for domain in MCP_TRANSPORT_DOMAINS:
            allowed = [
                name
                for name in DOMAIN_TOOL_SETS.get(domain, ())
                if any(name.lower().startswith(p.lower()) for p in prefixes)
            ]
            if not allowed:
                continue
            tools.append(registry.get_modular_stdio_tool(domain, allowed_tools=allowed))
    except Exception as exc:  # noqa: BLE001
        print(f"[MCP Transport] Gagal membangun tool MCP stdio; fallback in-process: {exc}")
        return []
    return tools


def _make_async_tool_runner(tool_obj: BaseTool):
    """Buat async runner untuk `BaseTool` modular yang mengembalikan JSON/teks bersih."""
    async def _runner(**kwargs) -> str:
        clean_payload = {k: v for k, v in kwargs.items() if v is not None}
        res = await tool_obj(clean_payload)
        if not res.success:
            return f"[ERROR {res.error_code or 'TOOL_ERROR'}] {res.error}"
        if isinstance(res.data, (dict, list)):
            return json.dumps(res.data, ensure_ascii=False, indent=2)
        return str(res.data)

    return _runner


def get_dynamic_mcp_tools(
    user_segment: str = "default",
    extra_domains: Optional[Tuple[str, ...]] = None,
    max_tools: int = 64,
    exclude_prefixes: Tuple[str, ...] = (),
) -> List[HybridFunctionTool]:
    """
    Mengambil tools dinamis dari Modular MCP Server Registry (`servers/`) sesuai hak akses `user_segment`.

    Args:
        user_segment: Role pengguna ('superadmin', 'kantor', 'keluarga', 'ghs', 'default').
        extra_domains: Tuple of additional category prefixes to include (optional).
        max_tools: Batas maksimum tools yang di-load (default 64).

    Returns:
        List of MAF HybridFunctionTool objects.
    """
    _ensure_modular_tools_discovered()
    if tool_registry is None:
        return []

    cache_key = (user_segment, extra_domains or (), tuple(exclude_prefixes))
    now = time.time()

    with _cache_lock:
        if cache_key in _tool_cache:
            cached_tools, expiry = _tool_cache[cache_key]
            if now < expiry:
                print(f"[MCP Bridge] Cache HIT for segment='{user_segment}' ({len(cached_tools)} tools)")
                return cached_tools

    allowed_prefixes = [
        p
        for p in _build_allowed_prefixes(user_segment, extra_domains)
        if not any(p.lower().startswith(ex.lower()) for ex in exclude_prefixes)
    ]
    print(f"[MCP Bridge] Building modular tools for segment='{user_segment}', prefixes={allowed_prefixes[:6]}...")

    mcp_tools: List[HybridFunctionTool] = []
    for tool_name in tool_registry.list_tools():
        if len(mcp_tools) >= max_tools:
            break

        if not any(tool_name.lower().startswith(p.lower()) for p in allowed_prefixes):
            continue

        tool_obj = tool_registry.get_tool(tool_name)
        if not tool_obj:
            continue

        try:
            defn = tool_obj.tool_definition
            safe_schema = _create_schema_from_tool_definition(defn, f"{tool_name}_schema")
            maf_tool = HybridFunctionTool(
                name=tool_name,
                description=defn.description,
                func=_make_async_tool_runner(tool_obj),
                input_model=safe_schema,
            )
            mcp_tools.append(maf_tool)
        except Exception as e:
            print(f"[MCP Bridge] Gagal membungkus modular tool '{tool_name}': {e}")

    with _cache_lock:
        _tool_cache[cache_key] = (mcp_tools, now + _CACHE_TTL_SECONDS)

    print(f"[MCP Bridge] Loaded {len(mcp_tools)} modular tools for segment='{user_segment}'")
    return mcp_tools
