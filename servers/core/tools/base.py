"""
Core Server Tool Base Classes — Backward-compatibility shim.

All base classes and the global tool registry now live in ``servers.base``
so that every server in the process shares a single registry instance.
This module re-exports them for backward compatibility.
"""
from servers.base import (  # noqa: F401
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
    "BaseTool",
    "ToolDefinition",
    "ToolParameter",
    "ToolResult",
    "ToolRegistry",
    "tool_registry",
    "register_tool",
    "discover_tools",
]
