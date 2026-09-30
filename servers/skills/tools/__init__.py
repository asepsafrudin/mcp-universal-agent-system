"""
Skills Server Tools Package

Tools for the procedural memory / skill registry.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import skill_register  # noqa: F401
from . import skill_recall  # noqa: F401
from . import skill_list  # noqa: F401
from . import skill_load  # noqa: F401
from . import skill_update  # noqa: F401
from . import skill_delete  # noqa: F401
from . import skill_load_registry  # noqa: F401

# Import database functions
from .database import (
    init_database,
    get_stats,
    register_skill,
    recall_skills,
    list_skills,
    load_skill,
    update_skill,
    delete_skill,
    load_registry,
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
    "register_skill",
    "recall_skills",
    "list_skills",
    "load_skill",
    "update_skill",
    "delete_skill",
    "load_registry",
]
