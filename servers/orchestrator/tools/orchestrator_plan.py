"""
Orchestrator Plan Tool — build an execution plan (routing via Decision Server).
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.orchestrator import executor
from servers.orchestrator.client import ServerUnreachable

logger = logging.getLogger(__name__)


@register_tool
class OrchestratorPlanTool(BaseTool):
    """Tool to build an execution plan for a task."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="orchestrator_plan",
            description=(
                "Build an execution plan for a task: the Decision Server's ML router picks "
                "the target server and a suggested tool, and the orchestrator turns that "
                "into an executable step with a fallback chain"
            ),
            parameters=[
                ToolParameter(name="task", type="string", description="Task description", required=True),
                ToolParameter(name="tool", type="string", description="Override the suggested tool", required=False),
                ToolParameter(name="payload", type="object", description="Arguments for the chosen tool", required=False),
            ],
            returns="Dict with steps, decision summary and planning provenance"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        task = payload.get("task")
        if not task or not task.strip():
            return ToolResult.failure("Missing required parameter: task", "MISSING_PARAMETERS")

        try:
            plan = await asyncio.to_thread(
                executor.build_plan,
                task,
                payload.get("tool"),
                payload.get("payload"),
            )
        except ServerUnreachable as exc:
            # Explicit dependency failure — never a fabricated plan.
            return ToolResult.failure(str(exc), "PLANNING_DEPENDENCY_UNAVAILABLE")

        return ToolResult.success(plan)


# Backward compatibility
orchestrator_plan = executor.build_plan
