"""
services/ai-orchestrator/memory/__init__.py
TASK-116 Epic 2 (116-F): Inisialisasi package memory.

Package ini menyediakan lapisan MemForge Native Integration
untuk services/ai-orchestrator (LangGraph Orchestrator).

Modul yang tersedia:
- namespace_map   : Pemetaan agen → namespace puu:{domain}:{agent}
- native_memory_client : Wrapper AsyncClient untuk tool agent_remember/recall/forget
- hooks           : Hook LangGraph untuk recall (awal sesi) & remember (akhir sesi)
"""

__version__ = "1.0.0"
__author__ = "TASK-116 — Antigravity"

from .namespace_map import (
    NAMESPACE_MAP,
    get_namespace,
    get_agent_from_namespace,
    list_all_namespaces,
    list_registered_agents,
)
from .native_memory_client import NativeMemoryClient
from .metrics import memforge_metrics, MemForgeMetricsTracker
from .hooks import (
    recall_context_hook,
    remember_result_hook,
    recall_context_sync,
    remember_result_background,
)

__all__ = [
    "NAMESPACE_MAP",
    "get_namespace",
    "get_agent_from_namespace",
    "list_all_namespaces",
    "list_registered_agents",
    "NativeMemoryClient",
    "memforge_metrics",
    "MemForgeMetricsTracker",
    "recall_context_hook",
    "remember_result_hook",
    "recall_context_sync",
    "remember_result_background",
]

# Compatibility bridge ke core/mcp-unified/memory (token_tracker, token_manager, dll)
import os as _os
import sys as _sys
import importlib.util as _importlib_util

_mcp_mem_path = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "../../../core/mcp-unified/memory"))
if _os.path.exists(_mcp_mem_path):
    if _mcp_mem_path not in __path__:
        __path__.append(_mcp_mem_path)
    for _sub in ["token_tracker", "token_manager", "longterm", "working", "vision_repository"]:
        _mod_name = f"memory.{_sub}"
        if _mod_name not in _sys.modules:
            _target = _os.path.join(_mcp_mem_path, f"{_sub}.py")
            if _os.path.exists(_target):
                try:
                    _spec = _importlib_util.spec_from_file_location(_mod_name, _target)
                    if _spec and _spec.loader:
                        _mod = _importlib_util.module_from_spec(_spec)
                        _sys.modules[_mod_name] = _mod
                        _spec.loader.exec_module(_mod)
                except Exception:
                    pass
