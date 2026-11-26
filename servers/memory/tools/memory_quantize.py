"""
Memory Quantize Tool - Memory Server

Set the v2 quantization marker for a memory.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import quantize_memory

logger = logging.getLogger(__name__)


@register_tool
class MemoryQuantizeTool(BaseTool):
    """Tool to set a memory's v2 quantization marker."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_quantize",
            description="Set a memory's quantization marker (summary or compressed)",
            parameters=[
                ToolParameter(name="memory_id", type="string", description="Text ID of the memory to quantize", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace containing the memory", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
                ToolParameter(name="level", type="string", description="Quantization level (summary, compressed)", required=False, default="summary"),
            ],
            returns="Dict with success status and quantization info"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        memory_id = payload.get("memory_id")
        namespace = payload.get("namespace")
        level = payload.get("level", "summary")
        
        if memory_id is None or not namespace:
            return ToolResult.failure(
                "Missing required parameters: memory_id, namespace",
                "MISSING_PARAMETERS"
            )
        
        if level not in ["summary", "compressed"]:
            return ToolResult.failure(
                "Invalid level. Must be 'summary' or 'compressed'",
                "INVALID_PARAMETER"
            )
        
        result = quantize_memory(
            memory_id=memory_id,
            namespace=namespace,
            level=level,
            principal=payload.get("principal"),
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_QUANTIZE_ERROR")


# Backward compatibility
memory_quantize = quantize_memory