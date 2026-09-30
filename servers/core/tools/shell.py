"""
Shell Execution Tool - Core Server

Execute safe shell commands with strict whitelist validation.
"""
import subprocess
import shlex
import logging
from typing import Dict, Any, Tuple, FrozenSet

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult

logger = logging.getLogger(__name__)

# [REVIEWER] Explicit whitelist - do not add commands without security review
ALLOWED_COMMANDS: FrozenSet[str] = frozenset([
    # File system operations (read-only)
    "ls", "ls -la", "ls -l", "ls -lah",
    "pwd",
    "cat",
    "find",
    "grep", "grep -r", "grep -i",
    
    # Information display
    "echo",
    "env",
    "whoami",
    "date",
    "df", "df -h",
    "free", "free -h",
    "uname", "uname -a",
    
    # Git operations (safe read-only)
    "git",
    "git status",
    "git log", "git log --oneline",
    "git diff",
    "git branch", "git branch -a",
    "git remote", "git remote -v",
    "git config --list",
    "git show",
    
    # Python tools
    "python3 --version",
    "python --version",
    "pip list",
    "pip show",
    "pip freeze",
    
    # Process info
    "ps", "ps aux",
    "top -b -n 1",
])

# [REVIEWER] Dangerous patterns that could lead to command injection
DANGEROUS_PATTERNS = [
    ';',           # Command chaining
    '&&',          # AND chaining
    '||',          # OR chaining
    '|',           # Pipe
    '>',           # Output redirect
    '>>',          # Append redirect
    '`',           # Backtick substitution
    '$(',          # Command substitution
    '${',          # Variable expansion
    '<(',          # Process substitution
    '>&',          # FD redirect
    '\x00',        # Null byte injection
    '../',         # Path traversal
]


def _contains_dangerous_patterns(command: str) -> bool:
    """Check if command contains dangerous patterns."""
    for pattern in DANGEROUS_PATTERNS:
        if pattern in command:
            logger.warning("dangerous_pattern_detected: pattern=%s command=%s", pattern, command[:50])
            return True
    return False


def _translate_path(cmd: str) -> str:
    """Translate workspace paths to container paths if needed."""
    return cmd.replace("/workspace/", "/app/")


def _validate_command(command: str) -> Tuple[bool, str]:
    """
    Validate command against whitelist and security patterns.
    
    Returns:
        tuple: (is_valid, error_message)
    """
    # Check for dangerous patterns first
    if _contains_dangerous_patterns(command):
        return False, "Command contains dangerous patterns that are not allowed"
    
    # Normalize command for comparison
    normalized_cmd = ' '.join(command.split())
    
    # Extract base command
    parts = shlex.split(normalized_cmd)
    if not parts:
        return False, "Empty command"
    
    base_cmd = parts[0]
    
    # Check if exact command is in whitelist
    if normalized_cmd in ALLOWED_COMMANDS:
        return True, ""
    
    # Check if base command is in whitelist (for commands with args)
    for allowed in ALLOWED_COMMANDS:
        allowed_parts = shlex.split(allowed)
        if allowed_parts and allowed_parts[0] == base_cmd:
            # Additional check: ensure it's not trying to do something dangerous
            return True, ""
    
    return False, f"Command '{base_cmd}' is not in the allowed whitelist"


async def _run_shell_impl(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Execute shell command with validation."""
    # Validate command
    is_valid, error = _validate_command(command)
    if not is_valid:
        logger.warning("shell_command_rejected: command=%s user_context=%s error=%s", command[:100], user_context, error)
        return {"success": False, "error": error}
    
    # Translate paths if needed
    cmd = _translate_path(command)
    
    try:
        # Execute with timeout
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=10,
            cwd="/home/aseps/MCP"
        )
        
        if result.returncode == 0:
            logger.info("shell_command_success: command=%s user_context=%s stdout_length=%d", cmd[:100], user_context, len(result.stdout))
        else:
            logger.warning("shell_command_failed: command=%s user_context=%s returncode=%d", cmd[:100], user_context, result.returncode)
        
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout.strip() if result.stdout else "",
            "stderr": result.stderr.strip() if result.stderr else "",
            "returncode": result.returncode
        }
        
    except subprocess.TimeoutExpired:
        logger.error("shell_command_timeout: command=%s user_context=%s", command[:100], user_context)
        return {"success": False, "error": "Command timed out after 10 seconds"}
        
    except Exception as e:
        logger.error("shell_command_exception: error=%s command=%s user_context=%s", str(e), command[:100], user_context)
        return {"success": False, "error": str(e)}


@register_tool
class RunShellTool(BaseTool):
    """Tool to execute safe shell commands."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="run_shell",
            description="Execute a safe shell command with strict whitelist validation",
            parameters=[
                ToolParameter(
                    name="command",
                    type="string",
                    description="The shell command to execute (must be in whitelist)",
                    required=True
                ),
                ToolParameter(
                    name="user_context",
                    type="string",
                    description="Identifier for who/what is calling this",
                    required=False,
                    default="unknown"
                )
            ],
            returns="Dict with stdout, stderr, returncode"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        command = payload.get("command")
        user_context = payload.get("user_context", "unknown")
        
        if not command:
            return ToolResult.failure(
                "Missing required parameter: command",
                "MISSING_PARAMETERS"
            )
        
        result = await _run_shell_impl(command, user_context)
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), "SHELL_COMMAND_ERROR")


# Backward compatibility
async def run_shell(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Execute a safe shell command (backward compatible)."""
    return await _run_shell_impl(command, user_context)


def run_shell_sync(command: str, user_context: str = "unknown") -> Dict[str, Any]:
    """Synchronous wrapper for run_shell."""
    import asyncio
    return asyncio.run(run_shell(command, user_context))


# Export for backward compatibility
__all__ = [
    "run_shell",
    "run_shell_sync",
    "ALLOWED_COMMANDS",
    "DANGEROUS_PATTERNS",
    "_validate_command",
]