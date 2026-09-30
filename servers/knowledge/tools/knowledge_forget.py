"""
Knowledge Forget Tool - Knowledge Server

Delete all knowledge chunks for a project.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.knowledge.tools.database import forget_project

logger = logging.getLogger(__name__)


@register_tool
class KnowledgeForgetTool(BaseTool):
    """Tool to delete a project's knowledge index."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="knowledge_forget_project",
            description="Delete all knowledge chunks and file records for a project",
            parameters=[
                ToolParameter(name="project", type="string", description="Project to forget", required=True),
            ],
            returns="Dict with deleted chunk/file counts"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        project = payload.get("project")
        if not project:
            return ToolResult.failure("Missing required parameter: project", "MISSING_PARAMETERS")

        result = forget_project(project)
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "KNOWLEDGE_FORGET_ERROR")


# Backward compatibility
knowledge_forget_project = forget_project
