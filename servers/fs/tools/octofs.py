"""Toolset Octofs (8 tool) — fallback Python untuk modul Rust `fs`.

Kontrak (nama, parameter, default, bentuk respons) sama dengan `rust/fs-mcp`
toolset `octofs` dari repo publik (commit `d522be9`).
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.fs import engine
from shared.config import get_settings


def _max_bytes() -> int:
    return int(get_settings().max_file_size_mb) * 1024 * 1024


def _read_only() -> bool:
    for key in ("FS_MODULE_READ_ONLY", "FS_MCP_READ_ONLY"):
        if os.environ.get(key, "").strip().lower() in {"1", "true", "yes", "on"}:
            return True
    return False


def _read_only_result() -> Dict[str, Any]:
    return {"status": "error", "error": "Server is in read-only mode"}


def _run(func: Any, *args: Any, **kwargs: Any) -> Dict[str, Any]:
    try:
        return func(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "error": str(exc)}


@register_tool
class OctofsTreeTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_tree",
            description="List a directory tree (sorted, compact), ignoring .git/node_modules/caches.",
            parameters=[
                ToolParameter(name="path", type="string", description="Directory path (absolute or relative to root)"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
                ToolParameter(name="max_depth", type="integer", description="Maximum directory depth", required=False, default=3),
                ToolParameter(name="include_hidden", type="boolean", description="Include hidden files and directories", required=False, default=False),
                ToolParameter(name="max_entries", type="integer", description="Cap on returned entries", required=False, default=2000),
            ],
            returns="Dict with status, root, entries, entry_count, truncated",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(
            _run,
            engine.tree,
            payload["path"],
            root=payload.get("root"),
            max_depth=int(payload.get("max_depth", 3)),
            include_hidden=bool(payload.get("include_hidden", False)),
            max_entries=int(payload.get("max_entries", 2000)),
        )
        return ToolResult.success(result)


@register_tool
class OctofsReadTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_read",
            description="Read a UTF-8 text file with line numbers; supports line ranges and char cap.",
            parameters=[
                ToolParameter(name="path", type="string", description="File path (absolute or relative to root)"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
                ToolParameter(name="start_line", type="integer", description="First line to read (1-based)", required=False, default=1),
                ToolParameter(name="end_line", type="integer", description="Last line to read (inclusive); omit for EOF", required=False, default=None),
                ToolParameter(name="max_chars", type="integer", description="Character cap for the rendered content", required=False, default=50000),
            ],
            returns="Dict with status, path, content, start_line, end_line, total_lines, truncated",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        end_line = payload.get("end_line")
        result = await asyncio.to_thread(
            _run,
            engine.read,
            payload["path"],
            root=payload.get("root"),
            start_line=int(payload.get("start_line", 1)),
            end_line=int(end_line) if end_line is not None else None,
            max_chars=int(payload.get("max_chars", 50000)),
            max_bytes=_max_bytes(),
        )
        return ToolResult.success(result)


@register_tool
class OctofsWriteTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_write",
            description="Create or overwrite a file atomically (parent directories are created).",
            parameters=[
                ToolParameter(name="path", type="string", description="File path (absolute or relative to root)"),
                ToolParameter(name="content", type="string", description="Full file content to write"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
            ],
            returns="Dict with status, path, bytes, created",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if _read_only():
            return ToolResult.success(_read_only_result())
        result = await asyncio.to_thread(
            _run,
            engine.write,
            payload["path"],
            payload["content"],
            root=payload.get("root"),
            max_bytes=_max_bytes(),
        )
        engine.audit_mutation("octofs_write", payload["path"], payload.get("root"), result)
        return ToolResult.success(result)


@register_tool
class OctofsEditTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_edit",
            description="Replace an exact substring; fails when old_text is ambiguous or missing.",
            parameters=[
                ToolParameter(name="path", type="string", description="File path (absolute or relative to root)"),
                ToolParameter(name="old_text", type="string", description="Exact substring to replace (must be unique)"),
                ToolParameter(name="new_text", type="string", description="Replacement text"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
                ToolParameter(name="replace_all", type="boolean", description="Replace every occurrence when true", required=False, default=False),
            ],
            returns="Dict with status, path, replacements, lines_before, lines_after",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if _read_only():
            return ToolResult.success(_read_only_result())
        result = await asyncio.to_thread(
            _run,
            engine.edit,
            payload["path"],
            payload["old_text"],
            payload["new_text"],
            root=payload.get("root"),
            replace_all=bool(payload.get("replace_all", False)),
        )
        engine.audit_mutation("octofs_edit", payload["path"], payload.get("root"), result)
        return ToolResult.success(result)


@register_tool
class OctofsPatchTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_patch",
            description="Apply a unified diff to a single file; validates context before writing.",
            parameters=[
                ToolParameter(name="path", type="string", description="File path (absolute or relative to root)"),
                ToolParameter(name="patch", type="string", description="Unified diff hunks to apply"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
            ],
            returns="Dict with status, path, hunks_applied, lines_before, lines_after",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        if _read_only():
            return ToolResult.success(_read_only_result())
        result = await asyncio.to_thread(
            _run,
            engine.patch,
            payload["path"],
            payload["patch"],
            root=payload.get("root"),
        )
        engine.audit_mutation("octofs_patch", payload["path"], payload.get("root"), result)
        return ToolResult.success(result)


@register_tool
class OctofsSearchTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_search",
            description="Regex search over text files with glob filter and line numbers.",
            parameters=[
                ToolParameter(name="pattern", type="string", description="Regular expression to search for"),
                ToolParameter(name="path", type="string", description="File or directory path to search"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
                ToolParameter(name="glob", type="string", description="Glob filter on relative path or filename", required=False, default="*"),
                ToolParameter(name="case_sensitive", type="boolean", description="Case-sensitive matching", required=False, default=False),
                ToolParameter(name="max_results", type="integer", description="Cap on returned matches", required=False, default=200),
                ToolParameter(name="include_hidden", type="boolean", description="Include hidden files and directories", required=False, default=False),
            ],
            returns="Dict with status, matches, match_count, files_scanned, truncated",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(
            _run,
            engine.search,
            payload["pattern"],
            path=payload["path"],
            root=payload.get("root"),
            glob=payload.get("glob", "*"),
            case_sensitive=bool(payload.get("case_sensitive", False)),
            max_results=int(payload.get("max_results", 200)),
            max_file_bytes=_max_bytes(),
            include_hidden=bool(payload.get("include_hidden", False)),
        )
        return ToolResult.success(result)


@register_tool
class OctofsFindTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_find",
            description="Find files whose relative path or filename matches a glob pattern.",
            parameters=[
                ToolParameter(name="pattern", type="string", description="Glob pattern matched against relative path or filename"),
                ToolParameter(name="path", type="string", description="Directory path to search"),
                ToolParameter(name="root", type="string", description="Optional workspace root to resolve relative path", required=False, default=None),
                ToolParameter(name="max_results", type="integer", description="Cap on returned matches", required=False, default=500),
                ToolParameter(name="include_hidden", type="boolean", description="Include hidden files and directories", required=False, default=False),
            ],
            returns="Dict with status, matches, match_count, truncated",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(
            _run,
            engine.find,
            payload["pattern"],
            path=payload["path"],
            root=payload.get("root"),
            max_results=int(payload.get("max_results", 500)),
            include_hidden=bool(payload.get("include_hidden", False)),
        )
        return ToolResult.success(result)


@register_tool
class OctofsGitTool(BaseTool):
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="octofs_git",
            description="Run a read-only git subcommand: status, diff, log, show, or branch.",
            parameters=[
                ToolParameter(name="root", type="string", description="Repository root directory"),
                ToolParameter(name="subcommand", type="string", description="Read-only git subcommand (status, diff, log, show, branch)", required=False, default="status"),
                ToolParameter(name="ref", type="string", description="Git ref (for diff/log/show)", required=False, default=None),
                ToolParameter(name="path", type="string", description="Optional path filter", required=False, default=None),
                ToolParameter(name="limit", type="integer", description="Maximum commits for log", required=False, default=20),
                ToolParameter(name="staged", type="boolean", description="Show staged changes for diff", required=False, default=False),
            ],
            returns="Dict with status, command, output, truncated",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(
            _run,
            engine.git,
            payload["root"],
            payload.get("subcommand", "status"),
            ref=payload.get("ref"),
            path=payload.get("path"),
            limit=int(payload.get("limit", 20)),
            staged=bool(payload.get("staged", False)),
        )
        return ToolResult.success(result)
