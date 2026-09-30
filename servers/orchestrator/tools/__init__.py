"""
Orchestrator Tools Package

Multi-server execution: planning (via the Decision Server), fan-out execution
with retry/fallback, and dependency preflight.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import orchestrator_status  # noqa: F401
from . import orchestrator_plan  # noqa: F401
from . import orchestrator_execute  # noqa: F401

# Logic layer
from servers.orchestrator import client, config, executor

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

    # Logic
    "client",
    "config",
    "executor",
]
