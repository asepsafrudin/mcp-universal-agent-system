"""
Decision Server Tools Package

ML-based routing plus deterministic risk/priority/fallback tools.
Auto-discovery via @register_tool decorator.

Note: importing this package does NOT import scikit-learn — the ML dependency is
loaded lazily inside the classifier, so the server starts fast and can still
serve (degraded, explicitly flagged) if the model is unavailable.
"""

# Import all tool modules to trigger @register_tool decorators
from . import decision_classify  # noqa: F401
from . import decision_route  # noqa: F401
from . import decision_priority  # noqa: F401
from . import decision_fallback  # noqa: F401
from . import decision_model  # noqa: F401

# Import logic layer
from servers.decision.ml import classifier, rules, trainer
from servers.decision.ml.labels import CLASSES, SERVER_TARGETS, priority_band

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
    "classifier",
    "rules",
    "trainer",
    "CLASSES",
    "SERVER_TARGETS",
    "priority_band",
]
