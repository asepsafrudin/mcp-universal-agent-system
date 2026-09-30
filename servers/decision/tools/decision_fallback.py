"""
Decision Fallback Tool — ordered fallback chain selection.
"""
import asyncio
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.decision.ml import rules
from servers.decision.ml.labels import SERVER_TARGETS, target_for

logger = logging.getLogger(__name__)


def _chain(target: str, available: Any = None) -> Dict[str, Any]:
    """
    Build the fallback chain for a target server.

    `available` may be a list of server names currently reachable; unavailable
    servers are skipped (but always reported so the gap is visible).
    """
    chain = rules.fallback_chain(target)
    available_set = set(available) if available else None

    reachable = [s for s in chain if available_set is None or s in available_set]
    skipped = [s for s in chain if available_set is not None and s not in available_set]

    return {
        "success": True,
        "target_server": target,
        "chain": [
            {"server": s, "port": target_for(s).get("port"), "order": i + 1}
            for i, s in enumerate(chain)
        ],
        "reachable": reachable,
        "skipped_unavailable": skipped,
        "primary": reachable[0] if reachable else None,
        "known_targets": sorted(SERVER_TARGETS.keys()),
    }


@register_tool
class DecisionFallbackTool(BaseTool):
    """Tool to resolve the fallback chain for a server."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="decision_fallback",
            description=(
                "Return the ordered fallback chain for a target server, optionally "
                "filtered by which servers are currently reachable"
            ),
            parameters=[
                ToolParameter(name="target", type="string", description="Target server name (e.g. document, bridge)", required=True),
                ToolParameter(name="available", type="array", description="Optional list of reachable server names", required=False),
            ],
            returns="Dict with chain, reachable, skipped_unavailable and primary"
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        target = payload.get("target")
        if not target:
            return ToolResult.failure("Missing required parameter: target", "MISSING_PARAMETERS")

        if target not in SERVER_TARGETS:
            return ToolResult.failure(
                f"Unknown target '{target}'. Known: {sorted(SERVER_TARGETS)}",
                "UNKNOWN_TARGET",
            )

        result = await asyncio.to_thread(_chain, target, payload.get("available"))
        return ToolResult.success(result)


# Backward compatibility
decision_fallback = _chain
