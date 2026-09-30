"""
Knowledge Stats Tool - Knowledge Server

Return knowledge index statistics.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import get_stats

logger = logging.getLogger(__name__)


@register_tool
class KnowledgeStatsTool(BaseTool):
    """Tool to get knowledge index statistics."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_stats",
            description="Return knowledge index statistics (optionally for one project)",
            parameters=[
                ToolParameter(name="project", type="string", description="Optional project filter", required=False),
            ],
            returns="Dict with chunk_count, file_count, total_chars, embedded_chunks"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = get_stats(project=payload.get("project"))
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "KNOWLEDGE_STATS_ERROR")


# Backward compatibility
knowledge_stats = get_stats
