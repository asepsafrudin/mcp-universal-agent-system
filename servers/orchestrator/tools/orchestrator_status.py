"""
Orchestrator Status Tools — downstream health and dependency preflight.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, register_tool, ToolResult
from servers.orchestrator import executor
from servers.orchestrator.client import all_status

logger = logging.getLogger(__name__)


def _status() -> Dict[str, Any]:
    statuses = all_status()
    reachable = [s["server"] for s in statuses if s.get("reachable")]
    return {
        "success": True,
        "total": len(statuses),
        "reachable_count": len(reachable),
        "reachable": reachable,
        "unreachable": [s["server"] for s in statuses if not s.get("reachable")],
        "servers": statuses,
    }


@register_tool
class OrchestratorStatusTool(BaseTool):
    """Tool to report the health of all downstream modular servers."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="orchestrator_status",
            description=(
                "Probe every downstream modular server's /health endpoint and report "
                "which are reachable, their tool counts and their reported status"
            ),
            parameters=[],
            returns="Dict with reachable/unreachable lists and per-server detail"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(_status)
        return ToolResult.success(result)


@register_tool
class OrchestratorPreflightTool(BaseTool):
    """Tool to check orchestrator hard dependencies (fail-fast)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="orchestrator_preflight",
            description=(
                "Check orchestrator dependencies. Planning requires the Decision Server; "
                "`ok: false` means planning will fail loudly rather than invent a route."
            ),
            parameters=[],
            returns="Dict with ok, hard_dependency, reachable/unreachable servers"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        result = await asyncio.to_thread(executor.preflight)
        if result.get("ok"):
            return ToolResult.success(result)
        return ToolResult.failure(
            f"hard dependency unreachable: {result.get('hard_dependency')}",
            "PREFLIGHT_FAILED",
            context={"report": result},
        )


# Backward compatibility
orchestrator_status = _status
orchestrator_preflight = executor.preflight
