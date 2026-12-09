"""
Shared Core Infrastructure untuk Unified AI Orchestrator.
Digunakan bersama oleh Sub-Modul Satria Bot dan Sub-Modul Hasanah Bot.
"""
from pathlib import Path as _Path

_core_shared = _Path("/home/aseps/MCP/core/shared")
if _core_shared.is_dir() and str(_core_shared) not in __path__:
    __path__.append(str(_core_shared))

from .llm_provider import get_llm, FRONTEND_PERSONAS  # noqa: E402
from .text_utils import (  # noqa: E402
    _sanitize_message,
    _truncate_prompt,
    is_simple_greeting,
    is_greeting,
    token_manager,
)

__all__ = [
    "get_llm",
    "FRONTEND_PERSONAS",
    "_sanitize_message",
    "_truncate_prompt",
    "is_simple_greeting",
    "is_greeting",
    "token_manager",
]
