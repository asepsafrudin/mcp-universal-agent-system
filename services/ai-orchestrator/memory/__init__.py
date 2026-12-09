"""
services/ai-orchestrator/memory/__init__.py
TASK-116 Epic 2 (116-F): Inisialisasi package memory.

Package ini menyediakan lapisan MemForge Native Integration
untuk services/ai-orchestrator (MAF Orchestrator).

Modul yang tersedia:
- namespace_map   : Pemetaan agen → namespace puu:{domain}:{agent}
- native_memory_client : Wrapper AsyncClient untuk tool agent_remember/recall/forget
- hooks           : Hook MAF Workflow untuk recall (awal sesi) & remember (akhir sesi)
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

# (TASK-355 Fase F) Jembatan kompatibilitas ke monolit mcp-unified telah dihapus;
# `memory.token_tracker`/`memory.token_manager` kini merujuk modul lokal ai-orchestrator.
