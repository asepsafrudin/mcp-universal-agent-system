"""
Security Tools - Core Server

Security utilities: path validation, command validation, rate limiting.
"""
import time
import logging
from typing import Dict, Any, Tuple
from collections import defaultdict
from dataclasses import dataclass, field

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.core.tools.path_security import is_safe_path, ALLOWED_PATH_PREFIXES, ALWAYS_REJECT_PREFIXES
from servers.core.tools.shell import _validate_command, ALLOWED_COMMANDS

logger = logging.getLogger(__name__)


# Rate limiting
@dataclass
class RateLimiter:
    """Simple in-memory rate limiter."""
    requests: Dict[str, list] = field(default_factory=lambda: defaultdict(list))
    max_requests: int = 100
    window_seconds: int = 60
    
    def check_rate_limit(self, key: str) -> Tuple[bool, int]:
        """Check if request is within rate limit. Returns (allowed, remaining)."""
        now = time.time()
        window_start = now - self.window_seconds
        
        # Clean old requests
        self.requests[key] = [t for t in self.requests[key] if t > window_start]
        
        if len(self.requests[key]) >= self.max_requests:
            return False, 0
        
        self.requests[key].append(now)
        return True, self.max_requests - len(self.requests[key])


_rate_limiter = RateLimiter()


async def validate_path_impl(path: str) -> Dict[str, Any]:
    """Validate a path for safety."""
    try:
        is_safe = is_safe_path(path)
        return {
            "success": True,
            "path": path,
            "is_safe": is_safe,
            "allowed_prefixes": list(ALLOWED_PATH_PREFIXES),
            "rejected_prefixes": list(ALWAYS_REJECT_PREFIXES)
        }
    except Exception as e:
        logger.error("validate_path_error: error=%s path=%s", str(e), path)
        return {"success": False, "error": str(e)}


async def validate_command_impl(command: str) -> Dict[str, Any]:
    """Validate a command against whitelist."""
    try:
        is_valid, error = _validate_command(command)
        return {
            "success": True,
            "command": command,
            "is_valid": is_valid,
            "error": error if not is_valid else None,
            "allowed_commands": sorted(list(ALLOWED_COMMANDS))
        }
    except Exception as e:
        logger.error("validate_command_error: error=%s command=%s", str(e), command)
        return {"success": False, "error": str(e)}


async def check_rate_limit_impl(key: str, max_requests: int = 100, window_seconds: int = 60) -> Dict[str, Any]:
    """Check rate limit for a key."""
    try:
        # Update limiter config
        _rate_limiter.max_requests = max_requests
        _rate_limiter.window_seconds = window_seconds
        
        allowed, remaining = _rate_limiter.check_rate_limit(key)
        return {
            "success": True,
            "key": key,
            "allowed": allowed,
            "remaining": remaining,
            "max_requests": max_requests,
            "window_seconds": window_seconds
        }
    except Exception as e:
        logger.error("rate_limit_error: error=%s key=%s", str(e), key)
        return {"success": False, "error": str(e)}


@register_tool
class ValidatePathTool(BaseTool):
    """Tool to validate path safety."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_path",
            description="Validate if a path is safe for tool access",
            parameters=[
                ToolParameter(name="path", type="string", description="Path to validate", required=True),
            ],
            returns="Dict with is_safe boolean and allowed/rejected prefixes"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        path = payload.get("path")
        if not path:
            return ToolResult.failure("Missing required parameter: path", "MISSING_PARAMETERS")
        
        result = await validate_path_impl(path)
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "VALIDATE_PATH_ERROR")


@register_tool
class ValidateCommandTool(BaseTool):
    """Tool to validate command against whitelist."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_command",
            description="Validate a shell command against the allowed whitelist",
            parameters=[
                ToolParameter(name="command", type="string", description="Command to validate", required=True),
            ],
            returns="Dict with is_valid boolean and allowed commands list"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        command = payload.get("command")
        if not command:
            return ToolResult.failure("Missing required parameter: command", "MISSING_PARAMETERS")
        
        result = await validate_command_impl(command)
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "VALIDATE_COMMAND_ERROR")


@register_tool
class CheckRateLimitTool(BaseTool):
    """Tool to check rate limiting."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="check_rate_limit",
            description="Check rate limit for a given key",
            parameters=[
                ToolParameter(name="key", type="string", description="Rate limit key (e.g., user_id, ip)", required=True),
                ToolParameter(name="max_requests", type="integer", description="Max requests per window", required=False, default=100),
                ToolParameter(name="window_seconds", type="integer", description="Time window in seconds", required=False, default=60),
            ],
            returns="Dict with allowed boolean and remaining requests"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        key = payload.get("key")
        if not key:
            return ToolResult.failure("Missing required parameter: key", "MISSING_PARAMETERS")
        
        result = await check_rate_limit_impl(
            key,
            payload.get("max_requests", 100),
            payload.get("window_seconds", 60)
        )
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "RATE_LIMIT_ERROR")


# Backward compatibility
validate_path = validate_path_impl
validate_command = validate_command_impl
check_rate_limit = check_rate_limit_impl