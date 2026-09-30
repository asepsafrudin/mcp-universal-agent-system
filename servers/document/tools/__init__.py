"""
Document Server Tools Package

OCR & PDF processing tools. Auto-discovery via @register_tool decorator.
"""

# Import all tool modules to trigger @register_tool decorators
from . import ocr_extract_text  # noqa: F401
from . import ocr_parse_document  # noqa: F401

# Import helpers
from .ocr_client import (
    is_service_available,
    vlm_available,
    call_service,
    local_fallback_text,
    layout_to_markdown,
    count_pdf_pages,
    describe_backends,
    DOCTR_OCR_URL,
    OLLAMA_URL,
    VISION_VLM_MODEL,
    MAX_FILE_SIZE_MB,
    MODE_MAP,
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

    # Helpers
    "is_service_available",
    "vlm_available",
    "call_service",
    "local_fallback_text",
    "layout_to_markdown",
    "count_pdf_pages",
    "describe_backends",
    "DOCTR_OCR_URL",
    "OLLAMA_URL",
    "VISION_VLM_MODEL",
    "MAX_FILE_SIZE_MB",
    "MODE_MAP",
]
