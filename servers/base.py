"""
Shared Tool Base Classes for All MCP Servers

Neutral base module with NO import side effects. Every server should import
its base classes from here so that importing one server's tools never
registers another server's tools into the global registry.

Auto-discovery via the @register_tool decorator is opt-in per server module.
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
import importlib
import logging
import sys

logger = logging.getLogger(__name__)


@dataclass
class ToolParameter:
    """Definition for tool parameter."""
    name: str
    type: str
    description: str
    required: bool = True
    default: Any = None
    items: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
            "default": self.default,
        }
        if self.items is not None:
            data["items"] = self.items
        return data


@dataclass
class ToolDefinition:
    """Definition for tool metadata."""
    name: str
    description: str
    parameters: List[ToolParameter]
    returns: str
    examples: List[str] = field(default_factory=list)
    idempotent: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": [p.to_dict() for p in self.parameters],
            "returns": self.returns,
            "examples": self.examples,
            "idempotent": self.idempotent,
        }


class ToolResult:
    """Result of tool execution."""
    def __init__(
        self,
        success: bool,
        data: Any = None,
        error: Optional[str] = None,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ):
        self.success = success  # type: ignore[method-assign]
        self.data = data
        self.error = error
        self.error_code = error_code
        self.context = context or {}

    @classmethod
    def success(cls, data: Any = None, context: Optional[Dict[str, Any]] = None):
        return cls(success=True, data=data, context=context)

    @classmethod
    def failure(cls, error: str, error_code: str = "TOOL_ERROR", context: Optional[Dict[str, Any]] = None):
        return cls(success=False, error=error, error_code=error_code, context=context)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "error_code": self.error_code,
            "context": self.context
        }


class BaseTool(ABC):
    """
    Abstract base class for all tools.

    Tools are execution layer operations that perform concrete actions.
    They don't have "intelligence" - they just execute what they're told.
    """

    def __init__(self):
        self._execution_count = 0
        self._error_count = 0

    @property
    @abstractmethod
    def tool_definition(self) -> ToolDefinition:
        """Get tool definition with metadata."""
        pass

    @property
    def name(self) -> str:
        """Get tool name from definition."""
        return self.tool_definition.name

    @property
    def description(self) -> str:
        """Get tool description from definition."""
        return self.tool_definition.description

    def can_handle(self, task_type: str) -> bool:
        """Check if this tool can handle the given task type."""
        return task_type == self.name

    @abstractmethod
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        """
        Execute tool with payload parameters.

        Args:
            payload: Tool parameters

        Returns:
            ToolResult with execution outcome
        """
        pass

    async def __call__(self, payload: Dict[str, Any]) -> ToolResult:
        """Allow direct invocation."""
        import time

        started = time.perf_counter()
        self._execution_count += 1
        try:
            result = await self.execute(payload)
            if not result.success:  # type: ignore[truthy-function]
                self._error_count += 1
        except Exception as e:
            self._error_count += 1
            from servers.security_primitives import scrub_sensitive_data

            logger.exception("Tool %s exception", self.name)
            result = ToolResult.failure(
                scrub_sensitive_data(str(e))[:2000],
                "TOOL_EXCEPTION",
            )

        from servers.security_primitives import (
            append_tool_call_log,
            current_caller,
            current_request_id,
            current_transport,
            emit_observability_event,
        )

        mod_parts = self.__class__.__module__.split(".")
        server_id = mod_parts[1] if len(mod_parts) >= 2 and mod_parts[0] == "servers" else "unknown"
        transport = current_transport() or "direct"
        caller = current_caller() or "internal"
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        req_id = current_request_id()

        emit_observability_event(
            "tool_execution",
            request_id=req_id,
            server=server_id,
            transport=transport,
            caller=caller,
            tool=self.name,
            idempotent=self.tool_definition.idempotent,
            success=result.success,
            error_code=result.error_code,
            duration_ms=duration_ms,
        )
        append_tool_call_log(
            server=server_id,
            tool=self.name,
            transport=transport,
            caller=caller,
            request_id=req_id,
            idempotent=self.tool_definition.idempotent,
            success=result.success,
            error_code=result.error_code,
            duration_ms=duration_ms,
        )
        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get tool execution statistics."""
        return {
            "name": self.name,
            "executions": self._execution_count,
            "errors": self._error_count,
            "success_rate": (
                (self._execution_count - self._error_count) / self._execution_count
                if self._execution_count > 0 else 0
            )
        }


class ToolRegistry:
    """Registry for managing tools with auto-discovery."""

    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        self._discovered = False

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        if tool.name in self._tools:
            logger.warning(f"Tool {tool.name} already registered, overwriting")
        self._tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name}")

    def unregister(self, tool_name: str) -> None:
        """Unregister a tool."""
        if tool_name in self._tools:
            del self._tools[tool_name]
            logger.info(f"Unregistered tool: {tool_name}")

    def clear(self) -> None:
        """Remove all registered tools."""
        self._tools.clear()

    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """Get tool by name."""
        return self._tools.get(tool_name)

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def get_all_definitions(self) -> List[Dict[str, Any]]:
        """Get definitions for all registered tools."""
        return [tool.tool_definition.to_dict() for tool in self._tools.values()]

    def find_tool(self, task_type: str) -> Optional[BaseTool]:
        """Find tool that can handle task type."""
        return self._tools.get(task_type)

    def get_registry_info(self) -> Dict[str, Any]:
        """Get registry metadata."""
        return {
            "registered_tools": len(self._tools),
            "tool_names": self.list_tools(),
            "tools": {
                name: tool.get_stats()
                for name, tool in self._tools.items()
            }
        }

    async def execute_tool(self, tool_name: str, payload: Dict[str, Any]) -> ToolResult:
        """Execute a tool by name."""
        tool = self.get_tool(tool_name)
        if not tool:
            return ToolResult.failure(
                f"Tool '{tool_name}' not found",
                "TOOL_NOT_FOUND"
            )
        return await tool(payload)


# Global registry instance (shared across all servers in a process)
tool_registry = ToolRegistry()


def register_tool(tool_class):
    """
    Decorator to auto-register tool classes.

    Usage:
        @register_tool
        class MyTool(BaseTool):
            ...
    """
    if isinstance(tool_class, type) and issubclass(tool_class, BaseTool):
        tool_instance = tool_class()
        tool_registry.register(tool_instance)
    return tool_class


async def discover_tools(modules: List[str]) -> int:
    """
    Auto-discover tools by importing modules.

    Args:
        modules: List of module paths to import

    Returns:
        Number of tools discovered
    """
    count_before = len(tool_registry._tools)

    for module_path in modules:
        try:
            if module_path in sys.modules:
                importlib.reload(sys.modules[module_path])
            else:
                __import__(module_path)
            logger.info(f"Discovered tools from {module_path}")
        except Exception as e:
            logger.warning(f"Could not import {module_path}: {e}")

    count_after = len(tool_registry._tools)
    return count_after - count_before
