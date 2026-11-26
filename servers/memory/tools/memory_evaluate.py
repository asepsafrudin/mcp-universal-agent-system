"""
Memory Evaluate Tool - Memory Server

Evaluate/validate a memory.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import evaluate_memory

logger = logging.getLogger(__name__)


@register_tool
class MemoryEvaluateTool(BaseTool):
    """Tool to evaluate/validate a memory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_evaluate",
            description="Evaluate/validate a memory (pending, verified, rejected)",
            parameters=[
                ToolParameter(name="memory_id", type="string", description="Text ID of the memory to evaluate", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace containing the memory", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
                ToolParameter(name="status", type="string", description="Validation status (pending, verified, rejected)", required=True),
            ],
            returns="Dict with success status and new validation status"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        memory_id = payload.get("memory_id")
        namespace = payload.get("namespace")
        status = payload.get("status")
        
        if memory_id is None or not namespace or not status:
            return ToolResult.failure(
                "Missing required parameters: memory_id, namespace, status",
                "MISSING_PARAMETERS"
            )
        
        result = evaluate_memory(
            memory_id=memory_id,
            namespace=namespace,
            status=status,
            principal=payload.get("principal"),
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_EVALUATE_ERROR")


# Backward compatibility
memory_evaluate = evaluate_memory