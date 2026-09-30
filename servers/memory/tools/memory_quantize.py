"""
Memory Quantize Tool - Memory Server

Quantize/compress a memory to reduce storage.
"""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import quantize_memory

logger = logging.getLogger(__name__)


@register_tool
class MemoryQuantizeTool(BaseTool):
    """Tool to quantize/compress a memory."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_quantize",
            description="Quantize/compress a memory (summary or compressed level)",
            parameters=[
                ToolParameter(name="memory_id", type="integer", description="Memory ID to quantize", required=True),
                ToolParameter(name="level", type="string", description="Quantization level (summary, compressed)", required=False, default="summary"),
            ],
            returns="Dict with success status and quantization info"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        memory_id = payload.get("memory_id")
        level = payload.get("level", "summary")
        
        if memory_id is None:
            return ToolResult.failure(
                "Missing required parameter: memory_id",
                "MISSING_PARAMETERS"
            )
        
        if level not in ["summary", "compressed"]:
            return ToolResult.failure(
                "Invalid level. Must be 'summary' or 'compressed'",
                "INVALID_PARAMETER"
            )
        
        result = quantize_memory(memory_id=memory_id, level=level)
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_QUANTIZE_ERROR")


# Backward compatibility
memory_quantize = quantize_memory