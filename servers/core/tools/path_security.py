"""
Path Security Utilities for Core Server

Single source of truth for path validation - no duplication allowed.
"""
import pathlib
import logging
from typing import Tuple, FrozenSet

logger = logging.getLogger(__name__)

# [REVIEWER] Allowed directory prefixes - any addition requires security review
ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    "/home/aseps/MCP",
    "/tmp",
))

# System directories always rejected even if within allowed prefixes
ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset((
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
))


def is_safe_path(path_arg: str) -> bool:
    """
    Validate if a path is safe for tool access.
    
    Rules:
    - Reject relative paths (must be absolute)
    - Reject known sensitive system directories
    - Must be within ALLOWED_PATH_PREFIXES
    
    Args:
        path_arg: Path to validate
        
    Returns:
        True if path is safe, False otherwise
    """
    stripped = path_arg.strip()
    
    if not stripped:
        return False
    
    # Reject relative paths — require absolute for clarity and safety
    if not stripped.startswith("/"):
        logger.warning("relative_path_rejected: path=%s note=Use absolute path", path_arg)
        return False
    
    try:
        resolved = pathlib.Path(stripped).resolve()
        resolved_str = str(resolved)
        
        # Reject sensitive system directories
        if any(resolved_str.startswith(p) for p in ALWAYS_REJECT_PREFIXES):
            logger.warning("sensitive_path_rejected: path=%s resolved=%s", path_arg, resolved_str)
            return False
        
        # Must be within allowed prefixes
        if not any(resolved_str.startswith(p) for p in ALLOWED_PATH_PREFIXES):
            logger.warning("path_outside_allowed_dirs: path=%s resolved=%s", path_arg, resolved_str)
            return False
        
        return True
        
    except Exception as e:
        logger.warning("path_validation_error: path=%s error=%s", path_arg, str(e))
        return False


def validate_file_extension(path_arg: str, allowed_extensions: FrozenSet[str]) -> Tuple[bool, str]:
    """
    Validate file extension.
    
    Args:
        path_arg: Path to validate
        allowed_extensions: Set of allowed extensions
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    ext = pathlib.Path(path_arg).suffix.lower()
    if ext not in allowed_extensions:
        return False, f"Extension '{ext}' not supported. Allowed: {allowed_extensions}"
    return True, ""


# Export for backward compatibility
__all__ = [
    "is_safe_path",
    "validate_file_extension",
    "ALLOWED_PATH_PREFIXES",
    "ALWAYS_REJECT_PREFIXES",
]