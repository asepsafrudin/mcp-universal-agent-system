"""
Decision Route Tool — lightweight ML routing only.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.decision.ml import classifier

logger = logging.getLogger(__name__)


@register_tool
class DecisionRouteTool(BaseTool):
    """Tool to route a task to a target server (fast path)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_route",
            description=(
                "Fast ML routing: predict which modular server should handle a task. "
                "Returns confidence, top candidates and explanation terms. "
                "Reports `degraded: true` if the model is unavailable and rules were used."
            ),
            parameters=[
                ToolParameter(name="task", type="string", description="Task description", required=True),
                ToolParameter(name="include_explanation", type="boolean", description="Include weighted evidence terms", required=False, default=True),
            ],
            returns="Dict with target_server, port, confidence, low_confidence, top_candidates"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        task = payload.get("task")
        if not task or not task.strip():
            return ToolResult.failure("Missing required parameter: task", "MISSING_PARAMETERS")

        result = await asyncio.to_thread(
            classifier.predict,
            task,
            bool(payload.get("include_explanation", True)),
        )

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error") or "routing failed",
            "DECISION_ROUTE_FAILED",
        )


# Backward compatibility
decision_route = classifier.predict
