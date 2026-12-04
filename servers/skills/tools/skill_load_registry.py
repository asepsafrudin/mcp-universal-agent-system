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
    """Tool to index YAML/JSON skills and Agent Skills from a directory."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="skill_load_registry",
            description="Preview or load YAML/JSON skill definitions and Agent Skill SKILL.md files",
            parameters=[
                ToolParameter(name="registry_dir", type="string", description="Directory containing skill definitions (default: <repo>/skills/registry)", required=False),
                ToolParameter(name="dry_run", type="boolean", description="Preview changes without writing (default: true); set false to apply upserts", required=False, default=True),
            ],
            returns="Dict with preview/load status, change counts, errors, and stale Agent Skills"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        dry_run = payload.get("dry_run", True)
        if not isinstance(dry_run, bool):
            return ToolResult.failure("dry_run must be a boolean", "INVALID_PARAMETERS")

        result = load_registry(payload.get("registry_dir"), dry_run=dry_run)

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SKILL_REGISTRY_ERROR")


# Backward compatibility
skill_load_registry = load_registry
DEFAULT_REGISTRY = DEFAULT_REGISTRY_DIR
