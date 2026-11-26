"""
Memory List Tool - Memory Server

List memories in a namespace.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import list_memories

logger = logging.getLogger(__name__)


@register_tool
class MemoryListTool(BaseTool):
    """Tool to list memories."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_list",
            description="List memories in a namespace with pagination",
            parameters=[
                ToolParameter(name="namespace", type="string", description="Namespace to list", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
                ToolParameter(name="limit", type="integer", description="Maximum results", required=False, default=10),
                ToolParameter(name="offset", type="integer", description="Offset for pagination", required=False, default=0),
                ToolParameter(name="category", type="string", description="Filter by category", required=False),
            ],
            returns="Dict with memories array, total count, limit, offset"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        namespace = payload.get("namespace")
        
        if not namespace:
            return ToolResult.failure(
                "Missing required parameter: namespace",
                "MISSING_PARAMETERS"
            )
        
        result = list_memories(
            namespace=namespace,
            limit=payload.get("limit", 10),
            offset=payload.get("offset", 0),
            category=payload.get("category"),
            principal=payload.get("principal")
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_LIST_ERROR")


# Backward compatibility
memory_list = list_memories