"""
File Operations Tool - Core Server

Copy, Move, Delete files and Grep search with path validation.
"""
import asyncio
import os
import shutil
import re
import time
import logging
from pathlib import Path
from typing import Dict, Any

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.security_primitives import (
    AccessMode,
    coerce_bool,
    coerce_int,
    is_recursive_delete_allowed,
    resolve_safe_path,
    scrub_sensitive_data,
)

logger = logging.getLogger(__name__)


MAX_COPY_BYTES = 200 * 1024 * 1024
MAX_COPY_FILES = 10_000
MAX_GREP_FILE_BYTES = 2 * 1024 * 1024
MAX_GREP_LINE = 10_000
GREP_DEADLINE_S = 10.0
_GREP_SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__"}


def _fail(error: str, code: str) -> Dict[str, Any]:
    return {"success": False, "error": error, "error_code": code}


def _bool(value: Any, name: str):
    try:
        return coerce_bool(value, default=False), None
    except ValueError:
        return None, _fail(f"Parameter '{name}' must be a boolean", "INVALID_PARAMETER")


def _secret_ignore(directory, names):
    """Lewati berkas secret saat menyalin pohon direktori."""
    skipped = []
    for n in names:
        resolved, code = resolve_safe_path(os.path.join(directory, n), AccessMode.READ)
        if resolved is None and code == "SECRET_PATH":
            skipped.append(n)
    return skipped


def _tree_stats(src: Path):
    total, files = 0, 0
    for root, _dirs, fnames in os.walk(src, followlinks=False):
        for f in fnames:
            files += 1
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
            if total > MAX_COPY_BYTES or files > MAX_COPY_FILES:
                return total, files
    return total, files


def _copy_sync(src: Path, dst: Path, overwrite: bool) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, symlinks=True, dirs_exist_ok=overwrite, ignore=_secret_ignore)
    else:
        shutil.copy2(src, dst, follow_symlinks=False)


async def copy_file_impl(source: str, destination: str, overwrite: Any = False) -> Dict[str, Any]:
    """Copy file from source to destination."""
    try:
        overwrite, bad = _bool(overwrite, "overwrite")
        if bad:
            return bad
        src, c1 = resolve_safe_path(source, AccessMode.READ)
        if src is None:
            return _fail(f"Source not allowed ({c1})", c1)
        dst, c2 = resolve_safe_path(destination, AccessMode.WRITE)
        if dst is None:
            return _fail(f"Destination not allowed ({c2})", c2)
        if not src.exists():
            return _fail(f"Source not found: {src}", "NOT_FOUND")
        if dst == src or dst.is_relative_to(src):
            return _fail("Destination inside source", "INVALID_PARAMETER")
        if dst.exists() and not overwrite:
            return _fail(f"Destination already exists: {dst} (set overwrite=True)", "EXISTS")
        if src.is_dir():
            total, files = await asyncio.to_thread(_tree_stats, src)
            if total > MAX_COPY_BYTES or files > MAX_COPY_FILES:
                return _fail("Copy exceeds 200 MiB / 10000 files", "COPY_TOO_LARGE")
        await asyncio.to_thread(_copy_sync, src, dst, overwrite)
        logger.info("file_copied: source=%s destination=%s", src, dst)
        return {"success": True, "source": str(src), "destination": str(dst)}
    except Exception as e:  # noqa: BLE001
        logger.error("copy_file_failed: error=%s", str(e)[:200])
        return _fail(scrub_sensitive_data(str(e))[:300], "COPY_FILE_ERROR")


async def move_file_impl(source: str, destination: str, overwrite: Any = False) -> Dict[str, Any]:
    """Move or rename file from source to destination."""
    try:
        overwrite, bad = _bool(overwrite, "overwrite")
        if bad:
            return bad
        src, c1 = resolve_safe_path(source, AccessMode.DELETE)
        if src is None:
            return _fail(f"Source not allowed ({c1})", c1)
        dst, c2 = resolve_safe_path(destination, AccessMode.WRITE)
        if dst is None:
            return _fail(f"Destination not allowed ({c2})", c2)
        if not src.exists():
            return _fail(f"Source not found: {src}", "NOT_FOUND")
        if dst == src or dst.is_relative_to(src):
            return _fail("Destination inside source", "INVALID_PARAMETER")
        if dst.exists() and not overwrite:
            return _fail(f"Destination already exists: {dst} (set overwrite=True)", "EXISTS")
        dst.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(shutil.move, str(src), str(dst))
        logger.info("file_moved: source=%s destination=%s", src, dst)
        return {"success": True, "source": str(src), "destination": str(dst)}
    except Exception as e:  # noqa: BLE001
        logger.error("move_file_failed: error=%s", str(e)[:200])
        return _fail(scrub_sensitive_data(str(e))[:300], "MOVE_FILE_ERROR")


async def delete_file_impl(path: str, force: Any = False) -> Dict[str, Any]:
    """Delete a file or directory (guarded against accidental deletion)."""
    try:
        force, bad = _bool(force, "force")
        if bad:
            return bad
        # Symlink: hapus tautannya saja (parent harus lolos WRITE), jangan target.
        if isinstance(path, str) and os.path.isabs(path) and os.path.islink(path):
            parent, pc = resolve_safe_path(str(Path(path).parent), AccessMode.WRITE)
            if parent is None:
                return _fail(f"Path not allowed ({pc})", pc)
            os.unlink(path)
            return {"success": True, "path": path}

        resolved, code = resolve_safe_path(path, AccessMode.DELETE)
        if resolved is None:
            return _fail(f"Path not allowed ({code})", code)
        if not resolved.exists():
            return _fail(f"Path not found: {resolved}", "NOT_FOUND")

        if resolved.is_dir():
            if force:
                if not is_recursive_delete_allowed(resolved):
                    return _fail(
                        "Recursive delete only allowed for cache/tmp locations; operator must delete manually",
                        "DESTRUCTIVE_OP_REQUIRES_CONFIRMATION",
                    )
                await asyncio.to_thread(shutil.rmtree, resolved)
                logger.info("directory_deleted: path=%s", resolved)
            else:
                if os.listdir(resolved):
                    return _fail("Directory not empty (use force=True)", "DIRECTORY_NOT_EMPTY")
                os.rmdir(resolved)
        else:
            os.remove(resolved)
            logger.info("file_deleted: path=%s", resolved)
        return {"success": True, "path": str(resolved)}
    except Exception as e:  # noqa: BLE001
        logger.error("delete_file_failed: error=%s", str(e)[:200])
        return _fail(scrub_sensitive_data(str(e))[:300], "DELETE_FILE_ERROR")


def _grep_sync(root: Path, regex, max_results: int):
    matches, skipped, timed_out = [], 0, False
    deadline = time.monotonic() + GREP_DEADLINE_S
    for cur, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in _GREP_SKIP_DIRS]
        for name in files:
            if time.monotonic() > deadline:
                return matches, skipped, True
            if len(matches) >= max_results:
                return matches, skipped, False
            fp = os.path.join(cur, name)
            resolved, _code = resolve_safe_path(fp, AccessMode.READ)
            if resolved is None:
                skipped += 1
                continue
            try:
                if os.path.getsize(resolved) > MAX_GREP_FILE_BYTES:
                    skipped += 1
                    continue
                with open(resolved, "r", encoding="utf-8") as f:
                    content = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(content.splitlines(), 1):
                if regex.search(line[:MAX_GREP_LINE]):
                    matches.append({"file": str(resolved), "line_number": n,
                                    "line": scrub_sensitive_data(line.strip()[:500])})
                    if len(matches) >= max_results:
                        return matches, skipped, False
    return matches, skipped, False


async def grep_files_impl(
    directory: str,
    pattern: str,
    case_sensitive: Any = False,
    max_results: Any = 50,
) -> Dict[str, Any]:
    """Search for regex or text pattern inside files in a directory."""
    try:
        case_sensitive, bad = _bool(case_sensitive, "case_sensitive")
        if bad:
            return bad
        try:
            max_results = coerce_int(max_results, default=50, min_value=1, max_value=500)
        except ValueError:
            return _fail("Parameter 'max_results' must be an integer", "INVALID_PARAMETER")
        root, code = resolve_safe_path(directory, AccessMode.READ)
        if root is None:
            return _fail(f"Directory not allowed ({code})", code)
        if not root.is_dir():
            return _fail("Directory not found", "NOT_FOUND")
        if not isinstance(pattern, str) or not pattern or len(pattern) > 512:
            return _fail("Invalid pattern (empty or > 512 chars)", "INVALID_PATTERN")
        try:
            regex = re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)
        except re.error as e:
            return _fail(f"Invalid regex: {e}", "INVALID_PATTERN")

        matches, skipped, timed_out = await asyncio.to_thread(_grep_sync, root, regex, max_results)
        logger.info("grep_completed: directory=%s matches=%d", root, len(matches))
        return {
            "success": True,
            "matches": matches,
            "total_matches": len(matches),
            "truncated": len(matches) >= max_results,
            "skipped_files": skipped,
            "timed_out": timed_out,
        }
    except Exception as e:  # noqa: BLE001
        logger.error("grep_failed: error=%s", str(e)[:200])
        return _fail(scrub_sensitive_data(str(e))[:300], "GREP_FILES_ERROR")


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
        return ToolResult.failure(result.get("error", "Error"), result.get("error_code", "COPY_FILE_ERROR"))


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
        return ToolResult.failure(result.get("error", "Error"), result.get("error_code", "MOVE_FILE_ERROR"))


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
        return ToolResult.failure(result.get("error", "Error"), result.get("error_code", "DELETE_FILE_ERROR"))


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
        return ToolResult.failure(result.get("error", "Error"), result.get("error_code", "GREP_FILES_ERROR"))


# Backward compatibility
copy_file = copy_file_impl
move_file = move_file_impl
delete_file = delete_file_impl
grep_files = grep_files_impl