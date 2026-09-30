"""
Knowledge Reindex Tool - Knowledge Server

Clear a project's knowledge index and re-harvest it.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import forget_project
from servers.knowledge.tools.knowledge_index import run_index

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

        deleted = forget_project(project)
        reindex = run_index(
            project=project,
            root=payload.get("root"),
            max_files=payload.get("max_files"),
            force=True,
            use_embeddings=payload.get("use_embeddings", True),
        )

        return ToolResult.success({
            "success": True,
            "project": project,
            "deleted": deleted,
            "reindexed": {
                "files_indexed": reindex.get("files_indexed"),
                "files_skipped": reindex.get("files_skipped"),
                "files_errors": reindex.get("files_errors"),
                "total_chunks": reindex.get("total_chunks"),
            },
        })


# Backward compatibility
def knowledge_reindex(project: str, **kwargs) -> Dict[str, Any]:
    deleted = forget_project(project)
    reindex = run_index(project=project, force=True, **kwargs)
    return {"deleted": deleted, "reindexed": reindex}
