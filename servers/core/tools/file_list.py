"""
List Directory Tool - Core Server

List directory contents (files and subdirectories) with path validation.
"""
import os
import logging
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers import security_primitives as _sp
from servers.security_primitives import AccessMode, resolve_safe_path, scrub_sensitive_data

logger = logging.getLogger(__name__)


async def list_dir_impl(path: str = "") -> Dict[str, Any]:
    """List directory contents (implementation)."""
    try:
        if not path or path == ".":
            path = str(_sp.WORKSPACE_ROOT)
        resolved, code = resolve_safe_path(path, AccessMode.READ)
        if resolved is None:
            return {"success": False, "error": f"Path not allowed ({code})", "error_code": code}
        if not resolved.exists():
            return {"success": False, "error": "Directory not found", "error_code": "NOT_FOUND"}
        if not resolved.is_dir():
            return {"success": False, "error": "Path is not a directory", "error_code": "NOT_A_DIRECTORY"}

        items = sorted(os.listdir(resolved))
        dirs = [i for i in items if (resolved / i).is_dir()]
        files = [i for i in items if (resolved / i).is_file()]
        logger.info("directory_listed: path=%s dirs=%d files=%d", resolved, len(dirs), len(files))
        return {"success": True, "path": str(resolved), "directories": dirs, "files": files, "total_items": len(items)}
    except Exception as e:  # noqa: BLE001
        logger.error("list_dir_failed: error=%s", str(e)[:200])
        return {"success": False, "error": scrub_sensitive_data(str(e))[:300], "error_code": "LIST_DIR_ERROR"}


@register_tool
class ListDirTool(BaseTool):
    """Tool to list directory contents."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="list_dir",
            description="List directory contents (files and subdirectories)",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Absolute path to directory (default: current directory)",
                    required=False,
                    default=""
                )
            ],
            returns="Dict with directories, files, and total_items",
            idempotent=True,
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path") or ""
        
        result = await list_dir_impl(path)
        
        if result.get("success"):
            return ToolResult.success(result)
        else:
            return ToolResult.failure(
                result.get("error", "Unknown error"),
                result.get("error_code", "LIST_DIR_ERROR")
            )


# Backward compatibility
list_dir = list_dir_impl