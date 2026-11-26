"""MCP tool for saving a memory entry."""
import logging
from typing import Dict, Any

from servers.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.memory.tools.database import save_memory

logger = logging.getLogger(__name__)


@register_tool
class MemorySaveTool(BaseTool):
    """Tool to save a memory entry."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="memory_save",
            description="Save a memory entry with key, content, and metadata",
            parameters=[
                ToolParameter(name="key", type="string", description="Unique key for the memory", required=True),
                ToolParameter(name="content", type="string", description="Memory content", required=True),
                ToolParameter(name="namespace", type="string", description="Namespace for isolation", required=True),
                ToolParameter(name="principal", type="string", description="Namespace principal pemanggil untuk otorisasi lintas-namespace (opsional)", required=False),
                ToolParameter(name="metadata", type="object", description="Additional metadata (JSON)", required=False),
                ToolParameter(name="category", type="string", description="Category (general, decision, learning, context, error, pattern)", required=False, default="general"),
                ToolParameter(name="memory_type", type="string", description="Type (semantic, episodic, procedural)", required=False, default="semantic"),
                ToolParameter(name="validation_status", type="string", description="Status (pending, verified, rejected)", required=False, default="pending"),
                ToolParameter(name="source_task_id", type="string", description="Source task ID", required=False),
                ToolParameter(name="tags", type="array", description="Tags for categorization", required=False),
                ToolParameter(name="importance", type="integer", description="Importance 1-10", required=False, default=5),
                ToolParameter(name="summary", type="string", description="Brief summary", required=False),
                ToolParameter(name="project", type="string", description="Project name", required=False),
                ToolParameter(name="source", type="string", description="Source identifier", required=False),
                ToolParameter(name="expires_at", type="string", description="Expiration timestamp (ISO 8601)", required=False),
                ToolParameter(name="embedding", type="array", description="Legacy field; manual embedding input is unsupported by the v2 adapter", required=False),
            ],
            returns="Dict with success status, memory ID, and action"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        key = payload.get("key")
        content = payload.get("content")
        namespace = payload.get("namespace")
        
        if not key or not content or not namespace:
            return ToolResult.failure(
                "Missing required parameters: key, content, namespace",
                "MISSING_PARAMETERS"
            )
        
        result = save_memory(
            key=key,
            content=content,
            namespace=namespace,
            metadata=payload.get("metadata"),
            category=payload.get("category", "general"),
            memory_type=payload.get("memory_type", "semantic"),
            validation_status=payload.get("validation_status", "pending"),
            source_task_id=payload.get("source_task_id"),
            tags=payload.get("tags"),
            importance=payload.get("importance", 5),
            summary=payload.get("summary"),
            project=payload.get("project"),
            source=payload.get("source"),
            expires_at=payload.get("expires_at"),
            embedding=payload.get("embedding"),
            principal=payload.get("principal")
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "MEMORY_SAVE_ERROR")


# Backward compatibility
memory_save = save_memory