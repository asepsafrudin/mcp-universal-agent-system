"""
File Read Tool - Core Server

Read file contents from the filesystem with path validation.
"""
import os
import logging
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.core.tools.path_security import is_safe_path

logger = logging.getLogger(__name__)


async def read_file_impl(path: str) -> Dict[str, Any]:
    """Read file content (implementation)."""
    try:
        # Validate path safety
        if not is_safe_path(path):
            return {
                "success": False,
                "error": f"Path '{path}' is not safe or not allowed"
            }
        
        if not os.path.exists(path):
            return {"success": False, "error": "File not found"}
            
        if not os.path.isfile(path):
            return {"success": False, "error": "Path is not a file"}
            
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
            
        logger.info("file_read: path=%s size=%d", path, len(content))
        return {
            "success": True,
            "content": content,
            "path": path,
            "size": len(content)
        }
    except Exception as e:
        logger.error("read_file_failed: error=%s path=%s", str(e), path)
        return {"success": False, "error": str(e)}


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
            returns="Dict with content, path, and size"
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