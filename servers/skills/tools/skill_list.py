"""
Skill List Tool - Skills Server

List registered skills.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import list_skills

logger = logging.getLogger(__name__)

MAX_LIST_LIMIT = 200


@register_tool
class SkillListTool(BaseTool):
    """Tool to list registered skills."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_list",
            description="List registered skills (metadata only)",
            parameters=[
                ToolParameter(name="namespace", type="string", description="Optional namespace filter", required=False),
                ToolParameter(name="category", type="string", description="Optional category filter", required=False),
                ToolParameter(name="limit", type="integer", description="Max results (capped at 200)", required=False, default=50),
            ],
            returns="Dict with skills array and count"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        limit = min(int(payload.get("limit", 50) or 50), MAX_LIST_LIMIT)

        result = list_skills(
            namespace=payload.get("namespace"),
            category=payload.get("category"),
            limit=limit,
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SKILL_LIST_ERROR")


# Backward compatibility
skill_list = list_skills
