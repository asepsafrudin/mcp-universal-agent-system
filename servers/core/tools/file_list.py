"""
List Directory Tool - Core Server

List directory contents (files and subdirectories) with path validation.
"""
import os
import logging
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.core.tools.path_security import is_safe_path

logger = logging.getLogger(__name__)


async def list_dir_impl(path: str = ".") -> Dict[str, Any]:
    """List directory contents (implementation)."""
    try:
        # Validate path safety
        if not is_safe_path(path):
            return {
                "success": False,
                "error": f"Path '{path}' is not safe or not allowed"
            }
        
        if not os.path.exists(path):
            return {"success": False, "error": "Directory not found"}
            
        if not os.path.isdir(path):
            return {"success": False, "error": "Path is not a directory"}
            
        items = os.listdir(path)
        dirs = [i for i in items if os.path.isdir(os.path.join(path, i))]
        files = [i for i in items if os.path.isfile(os.path.join(path, i))]
        
        logger.info("directory_listed: path=%s dirs=%d files=%d", path, len(dirs), len(files))
        return {
            "success": True,
            "path": path,
            "directories": dirs,
            "files": files,
            "total_items": len(items)
        }
    except Exception as e:
        logger.error("list_dir_failed: error=%s path=%s", str(e), path)
        return {"success": False, "error": str(e)}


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
                    default="."
                )
            ],
            returns="Dict with directories, files, and total_items"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path", ".")
        
        result = await list_dir_impl(path)
        
        if result.get("success"):
            return ToolResult.success(result)
        else:
            return ToolResult.failure(
                result.get("error", "Unknown error"),
                "LIST_DIR_ERROR"
            )


# Backward compatibility
list_dir = list_dir_impl