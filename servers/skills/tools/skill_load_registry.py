"""
Skill Load Registry Tool - Skills Server

Bulk-load skill definitions from a directory of YAML/JSON files.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.skills.tools.database import load_registry, DEFAULT_REGISTRY_DIR

logger = logging.getLogger(__name__)


@register_tool
class SkillLoadRegistryTool(BaseTool):
    """Tool to bulk-load skills from a directory."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_load_registry",
            description="Bulk-load skill definitions from a directory of YAML/JSON files",
            parameters=[
                ToolParameter(name="registry_dir", type="string", description="Directory containing skill definitions (default: <repo>/skills/registry)", required=False),
            ],
            returns="Dict with status, registry path, registered/updated/errors counts"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = load_registry(payload.get("registry_dir"))

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SKILL_REGISTRY_ERROR")


# Backward compatibility
skill_load_registry = load_registry
DEFAULT_REGISTRY = DEFAULT_REGISTRY_DIR
