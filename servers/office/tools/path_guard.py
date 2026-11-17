"""
Path Guard untuk MCP Office Server.

Validasi jalur file lokal secara ketat agar tidak ada path traversal
maupun penulisan ke direktori sistem.
"""
import logging
import pathlib
from typing import FrozenSet

logger = logging.getLogger(__name__)

ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    "/home/aseps/MCP",
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA",
    "/mnt/c/Users/aseps/Downloads",
    "/mnt/c/Users/aseps/Documents",
    "/tmp",
))

ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset((
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
))

SUPPORTED_OFFICE_EXTENSIONS: FrozenSet[str] = frozenset((
    ".docx", ".xlsx", ".pptx", ".pdf",
))


def is_safe_path(path_arg: str) -> bool:
    """Memastikan path absolut berada di bawah direktori yang diizinkan."""
    if not path_arg or not path_arg.strip():
        return False

    stripped = path_arg.strip()
    if not stripped.startswith("/"):
        logger.warning("relative_path_rejected: path=%s", path_arg)
        return False

    try:
        resolved = str(pathlib.Path(stripped).resolve())
    except (OSError, ValueError) as exc:
        logger.warning("path_resolve_failed: path=%s err=%s", path_arg, exc)
        return False

    for bad in ALWAYS_REJECT_PREFIXES:
        if resolved == bad or resolved.startswith(bad + "/"):
            logger.warning("system_path_rejected: path=%s", resolved)
            return False

    for allowed in ALLOWED_PATH_PREFIXES:
        if resolved == allowed or resolved.startswith(allowed + "/"):
            return True

    logger.warning("outside_allowed_prefixes: path=%s", resolved)
    return False


def validate_extension(path_arg: str, allowed_exts: FrozenSet[str]) -> bool:
    """Memeriksa ekstensi berkas sesuai daftar yang diizinkan."""
    ext = pathlib.Path(path_arg.strip()).suffix.lower()
    return ext in allowed_exts

