"""Sandbox path & audit log untuk server FS (paritas rust-fs-mcp).

Port dari repo publik `multiple-mcp-server-by-kimi` (`shared/security.py` +
`servers/octofs/engine.py`), disesuaikan ke `shared.config.get_settings()` lokal.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shared.config import get_settings


class UnsafePathError(ValueError):
    """Path di luar ALLOWED_DIRECTORIES atau mengandung `..`."""


def resolve_allowed_directories() -> list[Path]:
    return [Path(d).expanduser().resolve() for d in get_settings().allowed_directories]


def _is_within(candidate: Path, allowed: list[Path]) -> bool:
    return any(candidate == root or candidate.is_relative_to(root) for root in allowed)


class SafePath:
    """Path yang sudah divalidasi terhadap allowed directories."""

    def __init__(self, path: str | Path) -> None:
        raw = str(path)
        if ".." in Path(raw).parts:
            raise UnsafePathError(f"Path traversal not allowed: {raw}")

        resolved = Path(raw).expanduser().resolve()
        if not _is_within(resolved, resolve_allowed_directories()):
            raise UnsafePathError(f"Access to path not allowed: {raw}")

        self.path = resolved
        self.raw = raw

    def __str__(self) -> str:
        return str(self.path)

    def __fspath__(self) -> str:
        return str(self.path)


def audit_log(
    action: str,
    resource: str,
    result: str = "success",
    metadata: dict[str, Any] | None = None,
    *,
    mcp_root: str | Path | None = None,
) -> str:
    """Tambahkan satu baris JSON ke `<MCP_ROOT>/logs/audit.log`; kembalikan id 8-hex."""
    settings = get_settings()
    root = Path(mcp_root) if mcp_root is not None else Path(settings.mcp_root)
    timestamp = datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    entry_id = hashlib.sha256(f"{action}:{resource}:{timestamp}".encode()).hexdigest()[:8]
    entry = {
        "id": entry_id,
        "timestamp": timestamp,
        "action": action,
        "resource": resource,
        "result": result,
        "metadata": metadata or {},
    }
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / "audit.log").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, default=str) + "\n")
    return entry_id
