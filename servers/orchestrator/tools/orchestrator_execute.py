"""
Orchestrator Execute Tools — run plans and one-shot delegation.
"""
import asyncio
import logging
from typing import Any, Dict, List

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.orchestrator import executor, config
from servers.orchestrator.client import ServerUnreachable

logger = logging.getLogger(__name__)


def _normalise_steps(raw: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fill in fallback chains for hand-written steps."""
    steps = []
    for i, step in enumerate(raw):
        server = step.get("server") or "core"
        steps.append({
            "id": step.get("id") or f"step-{i + 1}",
            "server": server,
            "tool": step.get("tool"),
            "payload": step.get("payload") or {},
            "fallback_chain": step.get("fallback_chain") or [server],
        })
    return steps


@register_tool
class OrchestratorExecuteTool(BaseTool):
    """Tool to execute a plan (explicit steps or a task to plan first)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="orchestrator_execute",
            description=(
                "Execute plan steps across the modular servers with retries and fallback. "
                "Provide either `steps` (explicit) or `task` (planned via the Decision Server)."
            ),
            parameters=[
                ToolParameter(name="steps", type="array", description="Explicit steps: [{server, tool, payload}]", required=False, items={"type": "object"}),
                ToolParameter(name="task", type="string", description="Task to plan and execute", required=False),
                ToolParameter(name="stop_on_failure", type="boolean", description="Abort remaining steps on first failure", required=False, default=True),
            ],
            returns="Dict with per-step results, attempts and aggregate success"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        steps: List[Dict[str, Any]] = payload.get("steps") or []
        task = payload.get("task")

        if not steps and not task:
            return ToolResult.failure(
                "Provide either `steps` or `task`", "MISSING_PARAMETERS"
            )

        try:
            if not steps:
                plan = await asyncio.to_thread(executor.build_plan, task)
                steps = plan.get("steps") or []
                if not steps:
                    return ToolResult.failure(
                        "planning produced no executable step", "NO_STEP"
                    )
            else:
                steps = _normalise_steps(steps)

            execution = await asyncio.to_thread(
                executor.execute_steps,
                steps,
                bool(payload.get("stop_on_failure", True)),
            )
        except ServerUnreachable as exc:
            return ToolResult.failure(str(exc), "PLANNING_DEPENDENCY_UNAVAILABLE")

        if execution.get("success"):
            return ToolResult.success(execution)
        return ToolResult.failure(
            "one or more steps failed",
            "EXECUTION_FAILED",
            context={"execution": execution},
        )


@register_tool
class OrchestratorDelegateTool(BaseTool):
    """Tool for one-shot routing + execution of a task."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="orchestrator_delegate",
            description=(
                "One-shot: classify a task with the Decision Server, then invoke the "
                "recommended tool on the target server. Returns the plan, the decision "
                "and the execution result"
            ),
            parameters=[
                ToolParameter(name="task", type="string", description="Task description", required=True),
                ToolParameter(name="tool", type="string", description="Override the recommended tool", required=False),
                ToolParameter(name="payload", type="object", description="Arguments for the tool", required=False),
            ],
            returns="Dict with plan, decision summary and execution result"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        task = payload.get("task")
        if not task or not task.strip():
            return ToolResult.failure("Missing required parameter: task", "MISSING_PARAMETERS")

        try:
            result = await asyncio.to_thread(
                executor.run_task, task, payload.get("tool"), payload.get("payload")
            )
        except ServerUnreachable as exc:
            return ToolResult.failure(str(exc), "PLANNING_DEPENDENCY_UNAVAILABLE")

        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(
            result.get("error") or "delegated execution failed",
            result.get("error_code") or "EXECUTION_FAILED",
            context={"result": result},
        )


# Backward compatibility
orchestrator_execute = executor.execute_steps
orchestrator_delegate = executor.run_task
MAX_RETRIES = config.MAX_RETRIES
