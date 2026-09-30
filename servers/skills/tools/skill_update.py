"""
Skill Update Tool - Skills Server

Update specific fields of an existing skill.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import update_skill

logger = logging.getLogger(__name__)


@register_tool
class SkillUpdateTool(BaseTool):
    """Tool to update an existing skill."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_update",
            description="Update specific fields of an existing skill",
            parameters=[
                ToolParameter(name="name", type="string", description="Skill name", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace (default: global)", required=False, default="global"),
                ToolParameter(name="updates", type="object", description="Fields to update (category, description, prompt_template, version, triggers, tools_required, examples)", required=True),
            ],
            returns="Dict with status (updated|not_found) "
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        name = payload.get("name")
        updates = payload.get("updates")

        if not name or not isinstance(updates, dict) or not updates:
            return ToolResult.failure(
                "Missing required parameters: name and non-empty updates object",
                "MISSING_PARAMETERS"
            )

        result = update_skill(
            name=name,
            namespace=payload.get("namespace", "global"),
            updates=updates,
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("status", "update_failed"),
            "SKILL_UPDATE_ERROR"
        )


# Backward compatibility
skill_update = update_skill
