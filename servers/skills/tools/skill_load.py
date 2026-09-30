"""
Skill Load Tool - Skills Server

Load a single skill's full prompt template.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import load_skill

logger = logging.getLogger(__name__)


@register_tool
class SkillLoadTool(BaseTool):
    """Tool to load a single skill."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_load",
            description="Load a single skill's full prompt template",
            parameters=[
                ToolParameter(name="name", type="string", description="Skill name", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace (default: global)", required=False, default="global"),
            ],
            returns="Dict with status (loaded|not_found) and full skill object"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        name = payload.get("name")
        if not name:
            return ToolResult.failure("Missing required parameter: name", "MISSING_PARAMETERS")

        result = load_skill(
            name=name,
            namespace=payload.get("namespace", "global"),
        )

        if result.get("success"):
            return ToolResult.success(result)
        # not_found is a valid, non-exceptional outcome
        return ToolResult.failure(result.get("status", "not_found"), "SKILL_NOT_FOUND")


# Backward compatibility
skill_load = load_skill
