"""
Bridge Server Tools Package

External integration adapters (Gmail, Telegram, Gemini, Vision, MikroTik)
with redaction-first credential management.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import bridge_status  # noqa: F401
from . import bridge_gemini  # noqa: F401
from . import bridge_telegram  # noqa: F401
from . import bridge_gmail  # noqa: F401
from . import bridge_vision  # noqa: F401
from . import bridge_mikrotik  # noqa: F401

# Import provider modules (logic layer)
from . import credentials
from . import gemini
from . import telegram
from . import gmail
from . import vision
from . import mikrotik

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

    # Providers
    "credentials",
    "gemini",
    "telegram",
    "gmail",
    "vision",
    "mikrotik",
]
