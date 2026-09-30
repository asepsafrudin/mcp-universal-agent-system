"""
Knowledge Server Tools Package

Tools for workspace RAG with hybrid semantic + keyword search.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import knowledge_index  # noqa: F401
from . import knowledge_search  # noqa: F401
from . import knowledge_reindex  # noqa: F401
from . import knowledge_forget  # noqa: F401
from . import knowledge_stats  # noqa: F401

# Import database functions
from .database import (
    init_database,
    get_stats,
    search_chunks,
    forget_project,
    discover_files,
    index_file,
    chunk_text,
)

# Import base classes
from servers.base import (
    BaseTool,
    ToolDefinition,
    ToolParameter,
    ToolResult,
    ToolRegistry,
    tool_registry,
    register_tool,
    discover_tools,
)

__all__ = [
    # Base
    "BaseTool",
    "ToolDefinition",
    "ToolParameter",
    "ToolResult",
    "ToolRegistry",
    "tool_registry",
    "register_tool",
    "discover_tools",

    # Database
    "init_database",
    "get_stats",
    "search_chunks",
    "forget_project",
    "discover_files",
    "index_file",
    "chunk_text",
]
