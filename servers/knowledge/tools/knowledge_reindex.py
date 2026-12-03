"""
Knowledge Reindex Tool - Knowledge Server

Clear a project's knowledge index and re-harvest it.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import forget_project
from servers.knowledge.tools.knowledge_index import (
    resolve_root,
    run_index,
    sanitize_project,
)

logger = logging.getLogger(__name__)


@register_tool
class KnowledgeReindexTool(BaseTool):
    """Tool to clear and re-index a project."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_reindex",
            description="Clear a project's knowledge index and re-harvest it from scratch",
            parameters=[
                ToolParameter(name="project", type="string", description="Project to reindex", required=True),
                ToolParameter(name="root", type="string", description="Absolute path to project root", required=False),
                ToolParameter(name="max_files", type="integer", description="Optional cap on files scanned", required=False),
                ToolParameter(name="use_embeddings", type="boolean", description="Compute embeddings via Ollama", required=False, default=True),
            ],
            returns="Dict with deletion + reindex counts"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        project = payload.get("project")
        if not project:
            return ToolResult.failure("Missing required parameter: project", "MISSING_PARAMETERS")

        try:
            clean_project = sanitize_project(project)
        except ValueError:
            return ToolResult.failure(
                "Nama project tidak valid (gunakan [A-Za-z0-9._-], maks 64 karakter)",
                "INVALID_PROJECT",
            )

        # Validasi root SEBELUM menghapus index lama (fail-closed).
        resolved_root, root_error = resolve_root(clean_project, payload.get("root"))
        if resolved_root is None:
            return ToolResult.failure(
                f"Root indeksasi ditolak: {root_error}", root_error
            )

        deleted = forget_project(clean_project)
        reindex = run_index(
            project=clean_project,
            root=str(resolved_root),
            max_files=payload.get("max_files"),
            force=True,
            use_embeddings=payload.get("use_embeddings", True),
        )

        if not reindex.get("success"):
            return ToolResult.failure(
                reindex.get("error", "Reindex gagal"),
                reindex.get("error_code", "KNOWLEDGE_REINDEX_ERROR"),
            )

        return ToolResult.success({
            "success": True,
            "project": clean_project,
            "deleted": deleted,
            "reindexed": {
                "files_indexed": reindex.get("files_indexed"),
                "files_skipped": reindex.get("files_skipped"),
                "files_errors": reindex.get("files_errors"),
                "total_chunks": reindex.get("total_chunks"),
                "chunks_without_embedding": reindex.get("chunks_without_embedding"),
            },
            "verification": reindex.get("verification"),
        })


# Backward compatibility
def knowledge_reindex(project: str, **kwargs) -> Dict[str, Any]:
    clean_project = sanitize_project(project)
    resolved_root, root_error = resolve_root(clean_project, kwargs.get("root"))
    if resolved_root is None:
        return {"success": False, "error": root_error, "error_code": root_error}
    deleted = forget_project(clean_project)
    reindex = run_index(project=clean_project, force=True, **kwargs)
    return {"deleted": deleted, "reindexed": reindex}
