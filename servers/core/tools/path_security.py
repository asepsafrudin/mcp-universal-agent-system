"""
Path Security Utilities for Core Server

Single source of truth for path validation - no duplication allowed.
"""
import pathlib
import logging
from typing import Tuple, FrozenSet
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

# [REVIEWER] Allowed directory prefixes - any addition requires security review
ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    f"{REPO_ROOT_STR}",
    "/tmp",
))

# System directories always rejected even if within allowed prefixes
ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset((
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
))


def is_safe_path(path_arg: str, mode: str = "read") -> bool:
    """
    Delegator ke primitif bersama (HIGH-A02, Fase 1B.3).

    Memakai Path.is_relative_to (tanpa prefix collision), memblokir secret
    (config/env, .env*, .git/config, kunci) dan, untuk mode write/delete,
    jalur terlindungi (.git, .venv, storage/admin_data, ltm_snapshots).
    """
    from servers.security_primitives import AccessMode, resolve_safe_path

    if not isinstance(path_arg, str):
        return False
    try:
        access = AccessMode(mode)
    except ValueError:
        return False
    resolved, code = resolve_safe_path(path_arg.strip(), access)
    if resolved is None:
        logger.warning("path_rejected: code=%s path=%s", code, path_arg[:200])
        return False
    return True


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