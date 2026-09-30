"""
Decision Classify Tool — full routing decision (ML).
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.decision.ml import classifier

logger = logging.getLogger(__name__)


@register_tool
class DecisionClassifyTool(BaseTool):
    """Tool to produce a full routing decision for a task."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_classify",
            description=(
                "Classify a task via the trained ML router and return the target server, "
                "confidence, faithful explanation terms, risk level, priority and fallback chain"
            ),
            parameters=[
                ToolParameter(name="task", type="string", description="Task description to classify", required=True),
            ],
            returns="Dict with routing (target_server, confidence, explanation_terms), risk, priority, fallback_chain"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        task = payload.get("task")
        if not task or not task.strip():
            return ToolResult.failure("Missing required parameter: task", "MISSING_PARAMETERS")

        decision = await asyncio.to_thread(classifier.classify, task)
        return ToolResult.success(decision)


# Backward compatibility
decision_classify = classifier.classify
