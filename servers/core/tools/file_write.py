"""
File Write Tool - Core Server

Write content to a file in the filesystem with path validation.
"""
import asyncio
import os
import logging
from pathlib import Path
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.security_primitives import AccessMode, resolve_safe_path, scrub_sensitive_data

logger = logging.getLogger(__name__)


MAX_WRITE_BYTES = 5 * 1024 * 1024


def _write_sync(resolved: Path, content: str) -> int:
    resolved.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(resolved), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
    return len(content)


async def write_file_impl(path: str, content: str) -> Dict[str, Any]:
    """Write content to file (implementation)."""
    try:
        if not isinstance(content, str):
            return {"success": False, "error": "content must be a string", "error_code": "INVALID_PARAMETER"}
        if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
            return {"success": False, "error": "Content too large (max 5 MiB)", "error_code": "FILE_TOO_LARGE"}
        resolved, code = resolve_safe_path(path, AccessMode.WRITE)
        if resolved is None:
            return {"success": False, "error": f"Path not allowed ({code})", "error_code": code}
        # Parent juga harus lolos WRITE (mencegah mkdir ke jalur terlindungi).
        parent_ok, pcode = resolve_safe_path(str(resolved.parent), AccessMode.WRITE)
        if parent_ok is None:
            return {"success": False, "error": f"Parent path not allowed ({pcode})", "error_code": pcode}

        size = await asyncio.to_thread(_write_sync, resolved, content)
        logger.info("file_written: path=%s size=%d", resolved, size)
        return {"success": True, "message": f"File written to {resolved}", "path": str(resolved), "size": size}
    except Exception as e:  # noqa: BLE001
        logger.error("write_file_failed: error=%s", str(e)[:200])
        return {"success": False, "error": scrub_sensitive_data(str(e))[:300], "error_code": "WRITE_FILE_ERROR"}


@register_tool
class WriteFileTool(BaseTool):
    """Tool to write content to a file."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="write_file",
            description="Write content to a file in the filesystem",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Absolute path to the file to write",
                    required=True
                ),
                ToolParameter(
                    name="content",
                    type="string",
                    description="Content to write to the file",
                    required=True
                )
            ],
            returns="Dict with success status and file info"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path")
        content = payload.get("content")
        
        if not path or content is None:
            return ToolResult.failure(
                "Missing required parameters: path and content",
                "MISSING_PARAMETERS"
            )
        
        result = await write_file_impl(path, content)
        
        if result.get("success"):
            return ToolResult.success(result)
        else:
            return ToolResult.failure(
                result.get("error", "Unknown error"),
                result.get("error_code", "WRITE_FILE_ERROR")
            )


# Backward compatibility
write_file = write_file_impl