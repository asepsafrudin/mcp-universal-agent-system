"""
Skill Delete Tool - Skills Server

Delete a skill by name and namespace.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import delete_skill

logger = logging.getLogger(__name__)


@register_tool
class SkillDeleteTool(BaseTool):
    """Tool to delete a skill."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_delete",
            description="Delete a skill by name and namespace",
            parameters=[
                ToolParameter(name="name", type="string", description="Skill name", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace (default: global)", required=False, default="global"),
            ],
            returns="Dict with status (deleted|not_found)"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        name = payload.get("name")
        if not name:
            return ToolResult.failure("Missing required parameter: name", "MISSING_PARAMETERS")

        result = delete_skill(
            name=name,
            namespace=payload.get("namespace", "global"),
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("status", "not_found"),
            "SKILL_NOT_FOUND"
        )


# Backward compatibility
skill_delete = delete_skill
