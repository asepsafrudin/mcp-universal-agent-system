"""
Path Guard untuk MCP ULA Server.

Validasi jalur file lokal secara ketat agar tidak ada path traversal
maupun penulisan ke direktori sensitif / sistem.
"""
from __future__ import annotations

import logging
import pathlib
import tempfile
from typing import FrozenSet
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

ALLOWED_PATH_PREFIXES: FrozenSet[str] = frozenset((
    f"{REPO_ROOT_STR}",
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA",
    "/mnt/c/Users/aseps/Downloads",
    "/mnt/c/Users/aseps/Documents",
))

ALWAYS_REJECT_PREFIXES: FrozenSet[str] = frozenset((
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
))

SENSITIVE_REJECT_PATHS: FrozenSet[str] = frozenset((
    f"{REPO_ROOT_STR}/config/env",
    f"{REPO_ROOT_STR}/.git",
))


def is_safe_path(path_arg: str) -> bool:
    """Memastikan path absolut berada di bawah direktori yang diizinkan dan bukan rahasia."""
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

    for sens in SENSITIVE_REJECT_PATHS:
        if resolved == sens or resolved.startswith(sens + "/"):
            logger.warning("sensitive_path_rejected: path=%s", resolved)
            return False

    allowed_prefixes = (*ALLOWED_PATH_PREFIXES, str(pathlib.Path(tempfile.gettempdir()).resolve()))
    for allowed in allowed_prefixes:
        if resolved == allowed or resolved.startswith(allowed + "/"):
            return True

    logger.warning("unauthorized_prefix_rejected: path=%s", resolved)
    return False
