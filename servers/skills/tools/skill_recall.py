"""
Skill Recall Tool - Skills Server

Recall skills matching a query using hybrid semantic + keyword search.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import recall_skills

logger = logging.getLogger(__name__)

MAX_RECALL_LIMIT = 20


@register_tool
class SkillRecallTool(BaseTool):
    """Tool to recall skills by query."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_recall",
            description="Recall skills matching the query using semantic + keyword search",
            parameters=[
                ToolParameter(name="query", type="string", description="Search query", required=True),
                ToolParameter(name="namespace", type="string", description="Optional namespace filter", required=False),
                ToolParameter(name="limit", type="integer", description="Max results (capped at 20)", required=False, default=5),
            ],
            returns="Dict with ranked skills (name, description, prompt_template, score)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = payload.get("query")
        if not query:
            return ToolResult.failure("Missing required parameter: query", "MISSING_PARAMETERS")

        limit = min(int(payload.get("limit", 5) or 5), MAX_RECALL_LIMIT)

        result = recall_skills(
            query=query,
            namespace=payload.get("namespace"),
            limit=limit,
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SKILL_RECALL_ERROR")


# Backward compatibility
skill_recall = recall_skills
