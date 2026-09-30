"""
Skill Register Tool - Skills Server

Register a reusable skill / procedural memory pattern.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import register_skill

logger = logging.getLogger(__name__)


@register_tool
class SkillRegisterTool(BaseTool):
    """Tool to register a skill."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_register",
            description="Register a reusable skill / procedural memory pattern",
            parameters=[
                ToolParameter(name="name", type="string", description="Skill name", required=True),
                ToolParameter(name="description", type="string", description="Skill description", required=True),
                ToolParameter(name="prompt_template", type="string", description="Prompt template for the skill", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace (default: global)", required=False, default="global"),
                ToolParameter(name="category", type="string", description="Category (default: general)", required=False, default="general"),
                ToolParameter(name="triggers", type="array", description="Trigger phrases", required=False),
                ToolParameter(name="tools_required", type="array", description="Tools required by this skill", required=False),
                ToolParameter(name="examples", type="array", description="Usage examples", required=False),
                ToolParameter(name="version", type="integer", description="Skill version", required=False, default=1),
                ToolParameter(name="embedding", type="array", description="Embedding vector (list of floats)", required=False),
            ],
            returns="Dict with status (registered|updated), id, name, namespace"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        name = payload.get("name")
        description = payload.get("description")
        prompt_template = payload.get("prompt_template")

        if not name or not description or not prompt_template:
            return ToolResult.failure(
                "Missing required parameters: name, description, prompt_template",
                "MISSING_PARAMETERS"
            )

        result = register_skill(
            name=name,
            description=description,
            prompt_template=prompt_template,
            namespace=payload.get("namespace", "global"),
            category=payload.get("category", "general"),
            triggers=payload.get("triggers"),
            tools_required=payload.get("tools_required"),
            examples=payload.get("examples"),
            version=payload.get("version", 1),
            embedding=payload.get("embedding"),
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SKILL_REGISTER_ERROR")


# Backward compatibility
skill_register = register_skill
