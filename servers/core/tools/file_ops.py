"""
File Operations Tool - Core Server

Copy, Move, Delete files and Grep search with path validation.
"""
import os
import shutil
import re
import logging
from pathlib import Path
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.core.tools.path_security import is_safe_path

logger = logging.getLogger(__name__)


async def copy_file_impl(source: str, destination: str, overwrite: bool = False) -> Dict[str, Any]:
    """Copy file from source to destination."""
    try:
        if not is_safe_path(source) or not is_safe_path(destination):
            return {"success": False, "error": "Path is not safe or not allowed"}

        if not os.path.exists(source):
            return {"success": False, "error": f"Source not found: {source}"}

        if os.path.exists(destination) and not overwrite:
            return {"success": False, "error": f"Destination already exists: {destination} (set overwrite=True)"}

        Path(destination).parent.mkdir(parents=True, exist_ok=True)

        if os.path.isdir(source):
            shutil.copytree(source, destination, dirs_exist_ok=overwrite)
        else:
            shutil.copy2(source, destination)

        logger.info("file_copied: source=%s destination=%s", source, destination)
        return {"success": True, "source": source, "destination": destination}
    except Exception as e:
        logger.error("copy_file_failed: error=%s source=%s destination=%s", str(e), source, destination)
        return {"success": False, "error": str(e)}


async def move_file_impl(source: str, destination: str, overwrite: bool = False) -> Dict[str, Any]:
    """Move or rename file from source to destination."""
    try:
        if not is_safe_path(source) or not is_safe_path(destination):
            return {"success": False, "error": "Path is not safe or not allowed"}

        if not os.path.exists(source):
            return {"success": False, "error": f"Source not found: {source}"}

        if os.path.exists(destination) and not overwrite:
            return {"success": False, "error": f"Destination already exists: {destination} (set overwrite=True)"}

        Path(destination).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, destination)

        logger.info("file_moved: source=%s destination=%s", source, destination)
        return {"success": True, "source": source, "destination": destination}
    except Exception as e:
        logger.error("move_file_failed: error=%s source=%s destination=%s", str(e), source, destination)
        return {"success": False, "error": str(e)}


async def delete_file_impl(path: str, force: bool = False) -> Dict[str, Any]:
    """Delete a file or directory (guarded against accidental deletion)."""
    try:
        if not is_safe_path(path):
            return {"success": False, "error": "Path is not safe or not allowed"}

        if not os.path.exists(path):
            return {"success": False, "error": f"Path not found: {path}"}

        if os.path.isdir(path):
            if force:
                shutil.rmtree(path)
                logger.info("directory_deleted: path=%s", path)
            else:
                # Only delete empty directory
                if os.listdir(path):
                    return {"success": False, "error": "Directory not empty (use force=True)"}
                os.rmdir(path)
                logger.info("empty_directory_deleted: path=%s", path)
        else:
            os.remove(path)
            logger.info("file_deleted: path=%s", path)

        return {"success": True, "path": path}
    except Exception as e:
        logger.error("delete_file_failed: error=%s path=%s", str(e), path)
        return {"success": False, "error": str(e)}


async def grep_files_impl(
    directory: str,
    pattern: str,
    case_sensitive: bool = False,
    max_results: int = 50
) -> Dict[str, Any]:
    """Search for regex or text pattern inside files in a directory."""
    try:
        if not is_safe_path(directory):
            return {"success": False, "error": "Directory path is not safe or not allowed"}

        if not os.path.exists(directory) or not os.path.isdir(directory):
            return {"success": False, "error": "Directory not found"}

        flags = 0 if case_sensitive else re.IGNORECASE
        regex = re.compile(pattern, flags)

        matches = []
        count = 0

        for root, dirs, files in os.walk(directory):
            # Skip hidden directories
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                if count >= max_results:
                    break
                    
                file_path = os.path.join(root, file)
                
                # Skip binary files
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                except (UnicodeDecodeError, PermissionError):
                    continue

                for line_num, line in enumerate(content.splitlines(), 1):
                    if regex.search(line):
                        matches.append({
                            "file": file_path,
                            "line_number": line_num,
                            "line": line.strip()
                        })
                        count += 1
                        if count >= max_results:
                            break

        logger.info("grep_completed: directory=%s matches=%d", directory, len(matches))
        return {
            "success": True,
            "matches": matches,
            "total_matches": len(matches),
            "truncated": count >= max_results
        }
    except Exception as e:
        logger.error("grep_failed: error=%s directory=%s", str(e), directory)
        return {"success": False, "error": str(e)}


@register_tool
class CopyFileTool(BaseTool):
    """Tool to copy file or directory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="copy_file",
            description="Copy a file or directory from source to destination",
            parameters=[
                ToolParameter(name="source", type="string", description="Source path", required=True),
                ToolParameter(name="destination", type="string", description="Destination path", required=True),
                ToolParameter(name="overwrite", type="boolean", description="Whether to overwrite existing", required=False, default=False),
            ],
            returns="Dict with success status and paths"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await copy_file_impl(
            payload.get("source", ""),
            payload.get("destination", ""),
            payload.get("overwrite", False)
        )
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "COPY_FILE_ERROR")


@register_tool
class MoveFileTool(BaseTool):
    """Tool to move/rename file or directory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="move_file",
            description="Move or rename a file or directory",
            parameters=[
                ToolParameter(name="source", type="string", description="Source path", required=True),
                ToolParameter(name="destination", type="string", description="Destination path", required=True),
                ToolParameter(name="overwrite", type="boolean", description="Whether to overwrite existing", required=False, default=False),
            ],
            returns="Dict with success status and paths"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await move_file_impl(
            payload.get("source", ""),
            payload.get("destination", ""),
            payload.get("overwrite", False)
        )
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MOVE_FILE_ERROR")


@register_tool
class DeleteFileTool(BaseTool):
    """Tool to delete file or directory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="delete_file",
            description="Delete a file or directory",
            parameters=[
                ToolParameter(name="path", type="string", description="Path to file or directory", required=True),
                ToolParameter(name="force", type="boolean", description="Force recursive deletion for directories", required=False, default=False),
            ],
            returns="Dict with success status"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await delete_file_impl(payload.get("path", ""), payload.get("force", False))
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "DELETE_FILE_ERROR")


@register_tool
class GrepFilesTool(BaseTool):
    """Tool to search text in files."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="grep_files",
            description="Search for regex or text pattern inside files in a directory",
            parameters=[
                ToolParameter(name="directory", type="string", description="Directory to search in", required=True),
                ToolParameter(name="pattern", type="string", description="Regex or text pattern", required=True),
                ToolParameter(name="case_sensitive", type="boolean", description="Case sensitive search", required=False, default=False),
                ToolParameter(name="max_results", type="integer", description="Maximum results", required=False, default=50),
            ],
            returns="Dict with matching files and line contents"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await grep_files_impl(
            directory=payload.get("directory", "."),
            pattern=payload.get("pattern", ""),
            case_sensitive=payload.get("case_sensitive", False),
            max_results=payload.get("max_results", 50)
        )
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "GREP_FILES_ERROR")


# Backward compatibility
copy_file = copy_file_impl
move_file = move_file_impl
delete_file = delete_file_impl
grep_files = grep_files_impl