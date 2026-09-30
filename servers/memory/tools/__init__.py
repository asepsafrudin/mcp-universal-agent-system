"""
Memory Server Tools Package

Tools for long-term memory management with SQLite + sqlite-vec.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import memory_save  # noqa: F401
from . import memory_search  # noqa: F401
from . import memory_list  # noqa: F401
from . import memory_delete  # noqa: F401
from . import memory_quantize  # noqa: F401
from . import memory_evaluate  # noqa: F401

# Import database functions
from .database import (
    init_database,
    get_memory_stats,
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

# Re-export functions by accessing from the imported modules
# (these assignments must come after all imports)
memory_save = memory_save.memory_save
memory_search = memory_search.memory_search
memory_list = memory_list.memory_list
memory_delete = memory_delete.memory_delete
memory_quantize = memory_quantize.memory_quantize
memory_evaluate = memory_evaluate.memory_evaluate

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
    
    # Memory tools
    "memory_save",
    "memory_search",
    "memory_list",
    "memory_delete",
    "memory_quantize",
    "memory_evaluate",
    
    # Database
    "init_database",
    "get_memory_stats",
]