"""
Path Guard for Document Server

Local path validation. Deliberately does NOT import from servers.core.tools
because importing that package would register the Core Server's tools into
this server's registry (namespace leak).
"""
import pathlib
import logging
from typing import FrozenSet, Tuple

logger = logging.getLogger(__name__)

# Allowed directory prefixes for document processing
ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    "/home/aseps/MCP",
    "/tmp",
))

# Sensitive system directories always rejected
ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset((
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
))

# Supported input types
SUPPORTED_IMAGE_EXTENSIONS: FrozenSet[str] = frozenset(
    (".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp")
)
SUPPORTED_DOC_EXTENSIONS: FrozenSet[str] = frozenset(
    SUPPORTED_IMAGE_EXTENSIONS | {".pdf"}
)


def is_safe_path(path_arg: str) -> bool:
    """Validate that a path is absolute and inside allowed directories."""
    if not path_arg or not path_arg.strip():
        return False

    stripped = path_arg.strip()

    if not stripped.startswith("/"):
        logger.warning("relative_path_rejected: path=%s", path_arg)
        return False

    try:
        resolved_str = str(pathlib.Path(stripped).resolve())
    except Exception as exc:  # noqa: BLE001
        logger.warning("path_resolve_failed: path=%s error=%s", path_arg, str(exc))
        return False

    if any(resolved_str.startswith(p) for p in ALWAYS_REJECT_PREFIXES):
        logger.warning("sensitive_path_rejected: path=%s", resolved_str)
        return False

    if not any(resolved_str.startswith(p) for p in ALLOWED_PATH_PREFIXES):
        logger.warning("path_outside_allowed_dirs: path=%s", resolved_str)
        return False

    return True


def validate_extension(path_arg: str, allowed: FrozenSet[str]) -> Tuple[bool, str]:
    """Validate a file extension against an allowlist."""
    ext = pathlib.Path(path_arg).suffix.lower()
    if ext not in allowed:
        return False, f"Extension '{ext}' not supported. Allowed: {sorted(allowed)}"
    return True, ""
