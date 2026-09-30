"""
Core Server Tools Package

Tools for filesystem, shell, web, and security operations.
Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import file_read  # noqa: F401
from . import file_write  # noqa: F401
from . import file_list  # noqa: F401
from . import file_ops  # noqa: F401
from . import shell  # noqa: F401
from . import security  # noqa: F401
from . import web  # noqa: F401
from . import path_security  # noqa: F401

# Re-export for convenience
from .file_read import read_file
from .file_write import write_file
from .file_list import list_dir
from .file_ops import copy_file, move_file, delete_file, grep_files
from .shell import run_shell, run_shell_sync, ALLOWED_COMMANDS, DANGEROUS_PATTERNS
from .security import validate_path, validate_command, check_rate_limit
from .web import http_request
from .path_security import is_safe_path, validate_file_extension, ALLOWED_PATH_PREFIXES, ALWAYS_REJECT_PREFIXES

# Import base classes
from .base import (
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
    
    # File tools
    "read_file",
    "write_file",
    "list_dir",
    "copy_file",
    "move_file",
    "delete_file",
    "grep_files",
    
    # Shell tools
    "run_shell",
    "run_shell_sync",
    "ALLOWED_COMMANDS",
    "DANGEROUS_PATTERNS",
    
    # Security tools
    "validate_path",
    "validate_command",
    "check_rate_limit",
    
    # Web tools
    "http_request",
    
    # Path security
    "is_safe_path",
    "validate_file_extension",
    "ALLOWED_PATH_PREFIXES",
    "ALWAYS_REJECT_PREFIXES",
]