"""
Memory Delete Tool - Memory Server

Delete a memory by key and namespace.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import delete_memory

logger = logging.getLogger(__name__)


@register_tool
class MemoryDeleteTool(BaseTool):
    """Tool to delete a memory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_delete",
            description="Delete a memory by key and namespace",
            parameters=[
                ToolParameter(name="key", type="string", description="Memory key to delete", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace of the memory", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
            ],
            returns="Dict with success status and deleted key"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        key = payload.get("key")
        namespace = payload.get("namespace")
        
        if not key or not namespace:
            return ToolResult.failure(
                "Missing required parameters: key, namespace",
                "MISSING_PARAMETERS"
            )
        
        result = delete_memory(
            key=key, namespace=namespace, principal=payload.get("principal")
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_DELETE_ERROR")


# Backward compatibility
memory_delete = delete_memory