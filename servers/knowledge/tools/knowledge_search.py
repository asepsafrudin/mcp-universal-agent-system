"""
Knowledge Search Tool - Knowledge Server

Search knowledge chunks using hybrid semantic + keyword retrieval.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import search_chunks

logger = logging.getLogger(__name__)


@register_tool
class KnowledgeSearchTool(BaseTool):
    """Tool to search the knowledge base."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_search",
            description=(
                "Search knowledge chunks. mode=keyword (LIKE + term count), "
                "semantic (cosine on stored embeddings), or hybrid (both). "
                "Response reports mode_effective + degraded_reason when embeddings "
                "are unavailable"
            ),
            parameters=[
                ToolParameter(name="query", type="string", description="Search query", required=True),
                ToolParameter(name="project", type="string", description="Optional project filter", required=False),
                ToolParameter(name="limit", type="integer", description="Max results", required=False, default=5),
                ToolParameter(name="mode", type="string", description="Search mode: keyword | semantic | hybrid", required=False, default="hybrid"),
            ],
            returns="Dict with ranked chunks (project, file_path, content, score)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = payload.get("query")
        if not query:
            return ToolResult.failure("Missing required parameter: query", "MISSING_PARAMETERS")

        result = search_chunks(
            query=query,
            project=payload.get("project"),
            limit=payload.get("limit", 5),
            mode=payload.get("mode", "hybrid"),
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "KNOWLEDGE_SEARCH_ERROR")


# Backward compatibility
knowledge_search = search_chunks
