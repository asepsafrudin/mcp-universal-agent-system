"""
File Write Tool - Core Server

Write content to a file in the filesystem with path validation.
"""
import os
import logging
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.core.tools.path_security import is_safe_path

logger = logging.getLogger(__name__)


async def write_file_impl(path: str, content: str) -> Dict[str, Any]:
    """Write content to file (implementation)."""
    try:
        # Validate path safety
        if not is_safe_path(path):
            return {
                "success": False,
                "error": f"Path '{path}' is not safe or not allowed"
            }
        
        dir_path = os.path.dirname(path)
        
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
            
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
            
        logger.info("file_written: path=%s size=%d", path, len(content))
        return {
            "success": True,
            "message": f"File written to {path}",
            "path": path,
            "size": len(content)
        }
    except Exception as e:
        logger.error("write_file_failed: error=%s path=%s", str(e), path)
        return {"success": False, "error": str(e)}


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
                "WRITE_FILE_ERROR"
            )


# Backward compatibility
write_file = write_file_impl