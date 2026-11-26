"""
Memory Search Tool - Memory Server

Search memories using keyword matching.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import search_memories

logger = logging.getLogger(__name__)


@register_tool
class MemorySearchTool(BaseTool):
    """Tool to search memories."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_search",
            description="Search active memories by text within a namespace (keyword search)",
            parameters=[
                ToolParameter(name="query", type="string", description="Search query text", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace to search in", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
                ToolParameter(name="limit", type="integer", description="Maximum results", required=False, default=10),
                ToolParameter(name="offset", type="integer", description="Offset for pagination", required=False, default=0),
                ToolParameter(name="category", type="string", description="Filter by category", required=False),
                ToolParameter(name="min_importance", type="integer", description="Minimum importance (1-10)", required=False, default=1),
                ToolParameter(name="strategy", type="string", description="Search strategy; this server currently supports keyword only", required=False, default="keyword"),
            ],
            returns="Dict with results array, total count, limit, offset"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = payload.get("query")
        namespace = payload.get("namespace")
        
        if not query or not namespace:
            return ToolResult.failure(
                "Missing required parameters: query, namespace",
                "MISSING_PARAMETERS"
            )
        
        strategy = payload.get("strategy", "keyword")
        if strategy != "keyword":
            return ToolResult.failure(
                "Only keyword search is supported by the MemForge v2 adapter",
                "UNSUPPORTED_STRATEGY"
            )

        result = search_memories(
            query=query,
            namespace=namespace,
            limit=payload.get("limit", 10),
            offset=payload.get("offset", 0),
            category=payload.get("category"),
            min_importance=payload.get("min_importance", 1),
            principal=payload.get("principal")
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_SEARCH_ERROR")


# Backward compatibility
memory_search = search_memories