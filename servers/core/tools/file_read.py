"""
File Read Tool - Core Server

Read file contents from the filesystem with path validation.
"""
import asyncio
import os
import logging
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.security_primitives import AccessMode, resolve_safe_path, scrub_sensitive_data

logger = logging.getLogger(__name__)


MAX_READ_BYTES = 5 * 1024 * 1024


def _read_sync(resolved) -> str:
    with open(resolved, "r", encoding="utf-8") as f:
        return f.read()


async def read_file_impl(path: str) -> Dict[str, Any]:
    """Read file content (implementation)."""
    try:
        resolved, code = resolve_safe_path(path, AccessMode.READ)
        if resolved is None:
            return {"success": False, "error": f"Path not allowed ({code})", "error_code": code}
        if not resolved.exists():
            return {"success": False, "error": "File not found", "error_code": "FILE_NOT_FOUND"}
        if not resolved.is_file():
            return {"success": False, "error": "Path is not a file", "error_code": "NOT_A_FILE"}
        if os.stat(resolved).st_size > MAX_READ_BYTES:
            return {"success": False, "error": "File too large (max 5 MiB)", "error_code": "FILE_TOO_LARGE"}

        content = await asyncio.to_thread(_read_sync, resolved)
        logger.info("file_read: path=%s size=%d", resolved, len(content))
        return {"success": True, "content": content, "path": str(resolved), "size": len(content)}
    except Exception as e:  # noqa: BLE001
        logger.error("read_file_failed: error=%s", str(e)[:200])
        return {"success": False, "error": scrub_sensitive_data(str(e))[:300], "error_code": "READ_FILE_ERROR"}


@register_tool
class ReadFileTool(BaseTool):
    """Tool to read file contents."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="read_file",
            description="Read file contents from the filesystem",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Absolute path to the file to read",
                    required=True
                )
            ],
            returns="Dict with content, path, and size",
            idempotent=True,
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path")
        
        if not path:
            return ToolResult.failure(
                "Missing required parameter: path",
                "MISSING_PARAMETERS"
            )
        
        result = await read_file_impl(path)
        
        if result.get("success"):
            return ToolResult.success(result)
        else:
            return ToolResult.failure(
                result.get("error", "Unknown error"),
                "READ_FILE_ERROR"
            )


# Backward compatibility
read_file = read_file_impl