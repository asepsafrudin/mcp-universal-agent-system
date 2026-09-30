"""
Decision Priority Tool — deterministic priority + risk scoring.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.decision.ml import classifier, rules
from servers.decision.ml.labels import priority_band

logger = logging.getLogger(__name__)


def _assess(task: str, target: str) -> Dict[str, Any]:
    """Priority + risk for a task, using the router only to pick the target."""
    if not target:
        routing = classifier.predict(task, include_explanation=False)
        target = routing.get("target_server") or "core"

    risk, risk_reasons = rules.assess_risk(task, target)
    score, priority_reasons = rules.score_priority(task, target, risk)

    return {
        "success": True,
        "task": task,
        "target_server": target,
        "risk_level": risk,
        "risk_reasons": risk_reasons,
        "priority_score": score,
        "priority_band": priority_band(score),
        "priority_reasons": priority_reasons,
    }


@register_tool
class DecisionPriorityTool(BaseTool):
    """Tool to score the priority and risk of a task."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_priority",
            description=(
                "Score a task's priority (0-100 with a P0-P4 band) and risk level. "
                "Scoring is deterministic and inspectable — reasons are returned."
            ),
            parameters=[
                ToolParameter(name="task", type="string", description="Task description", required=True),
                ToolParameter(name="target", type="string", description="Optional target server override", required=False),
            ],
            returns="Dict with priority_score, priority_band, risk_level and reasons"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        task = payload.get("task")
        if not task or not task.strip():
            return ToolResult.failure("Missing required parameter: task", "MISSING_PARAMETERS")

        result = await asyncio.to_thread(_assess, task, payload.get("target") or "")
        return ToolResult.success(result)


# Backward compatibility
decision_priority = _assess
