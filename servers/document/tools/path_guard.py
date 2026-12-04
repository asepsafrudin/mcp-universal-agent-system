"""
Path Guard for Document Server

Local path validation. Deliberately does NOT import from servers.core.tools
because importing that package would register the Core Server's tools into
this server's registry (namespace leak).
"""
import pathlib
import logging
from typing import FrozenSet, Tuple
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

# Allowed directory prefixes for document processing
ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    f"{REPO_ROOT_STR}",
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

    # HIGH-A02/Fase 2: delegasi ke primitif bersama (is_relative_to + blokir secret).
    from servers.security_primitives import AccessMode, resolve_safe_path

    resolved, err = resolve_safe_path(stripped, AccessMode.READ)
    if resolved is None:
        logger.warning("path_rejected: code=%s path=%s", err, stripped[:200])
        return False
    return True


def validate_extension(path_arg: str, allowed: FrozenSet[str]) -> Tuple[bool, str]:
    """Validate a file extension against an allowlist."""
    ext = pathlib.Path(path_arg).suffix.lower()
    if ext not in allowed:
        return False, f"Extension '{ext}' not supported. Allowed: {sorted(allowed)}"
    return True, ""
