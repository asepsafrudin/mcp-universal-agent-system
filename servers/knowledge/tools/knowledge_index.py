"""
Knowledge Index Tool - Knowledge Server

Harvest and index a workspace project into searchable knowledge chunks.
"""
import logging
from typing import Dict, Any, List, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import discover_files, index_file, DB_PATH

logger = logging.getLogger(__name__)


def _resolve_root(project: str, root: Optional[str]) -> str:
    """Resolve root path: explicit root, else <workspace>/<project>."""
    if root:
        return root
    return f"/home/aseps/MCP/{project}"


def _make_embedding_fn():
    """Try to build an embedding function from the shared embedding client."""
    try:
        from shared.embedding_client import get_embedding
        return get_embedding
    except Exception as e:
        logger.warning("embedding_client_unavailable: %s", str(e))
        return None


def run_index(
    project: str,
    root: Optional[str] = None,
    max_files: Optional[int] = None,
    force: bool = False,
    use_embeddings: bool = True
) -> Dict[str, Any]:
    """Index a project directory into knowledge chunks."""
    resolved_root = _resolve_root(project, root)
    files = discover_files(resolved_root, max_files=max_files)

    embedding_fn = _make_embedding_fn() if use_embeddings else None

    indexed = 0
    skipped = 0
    errors = 0
    total_chunks = 0
    details: List[Dict[str, Any]] = []

    for file_path in files:
        res = index_file(
            project=project,
            file_path=file_path,
            embedding_fn=embedding_fn,
            force=force,
        )
        status = res.get("status")
        if status == "indexed":
            indexed += 1
            total_chunks += res.get("chunks", 0)
        elif status == "skipped":
            skipped += 1
        else:
            errors += 1
        details.append(res)

    return {
        "success": True,
        "project": project,
        "root": resolved_root,
        "database": DB_PATH,
        "files_scanned": len(files),
        "files_indexed": indexed,
        "files_skipped": skipped,
        "files_errors": errors,
        "total_chunks": total_chunks,
        "embeddings_enabled": embedding_fn is not None,
        "details": details[:50],  # cap detail payload
    }


@register_tool
class KnowledgeIndexTool(BaseTool):
    """Tool to index a project directory."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_index",
            description="Harvest and index a workspace project into searchable knowledge chunks",
            parameters=[
                ToolParameter(name="project", type="string", description="Logical project name used for namespacing", required=True),
                ToolParameter(name="root", type="string", description="Absolute path to project root (default: /home/aseps/MCP/<project>)", required=False),
                ToolParameter(name="max_files", type="integer", description="Optional cap on files scanned", required=False),
                ToolParameter(name="force", type="boolean", description="Force re-index even if unchanged", required=False, default=False),
                ToolParameter(name="use_embeddings", type="boolean", description="Compute embeddings via Ollama", required=False, default=True),
            ],
            returns="Dict with index counts and per-file details"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        project = payload.get("project")
        if not project:
            return ToolResult.failure("Missing required parameter: project", "MISSING_PARAMETERS")

        result = run_index(
            project=project,
            root=payload.get("root"),
            max_files=payload.get("max_files"),
            force=payload.get("force", False),
            use_embeddings=payload.get("use_embeddings", True),
        )
        return ToolResult.success(result)


# Backward compatibility
knowledge_index = run_index
