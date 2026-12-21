"""Utilitas keamanan bersama: redaksi error/secret dan kontrol akses admin."""

import hmac
import logging
import os
import re
from pathlib import Path
from typing import Iterable

from fastapi import HTTPException, Request

logger = logging.getLogger("security")

_SENSITIVE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+/=]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(password|passwd|pwd|secret|token|api[_-]?key)\s*[:=]\s*\S+"), r"\1=[REDACTED]"),
    (re.compile(r"postgres(?:ql)?://[^\s\"']+"), "postgresql://[REDACTED]"),
)

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


def scrub_sensitive(text: object) -> str:
    """Redaksi kredensial, token, dan URI koneksi dari teks log/error."""
    raw = str(text or "")
    for pattern, replacement in _SENSITIVE_PATTERNS:
        raw = pattern.sub(replacement, raw)
    return raw


def load_workspace_env(env_files: Iterable[Path] | None = None) -> None:
    """Muat file environment kanonik workspace tanpa menimpa env proses yang sudah ada."""
    from dotenv import load_dotenv

    if env_files is None:
        env_dir = Path("/home/aseps/MCP/config/env")
        env_files = (
            env_dir / ".env.core",
            env_dir / ".env.workspace",
        )
    for env_path in env_files:
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)


def require_admin_access(request: Request) -> bool:
    """
    Validasi akses endpoint administratif/sensitif.

    - Jika `ADMIN_API_KEY` dikonfigurasi, wajib cocok dengan header
      `X-Admin-Key` atau `Authorization: Bearer <ADMIN_API_KEY>`.
    - Jika `ADMIN_API_KEY` belum dikonfigurasi, hanya izinkan akses dari loopback
      (`127.0.0.1` / `::1`) agar proxy lokal tetap berjalan namun akses remote tertolak.
    """
    admin_key = os.getenv("ADMIN_API_KEY", "").strip()
    client_host = request.client.host if request.client else ""

    if admin_key:
        header_key = request.headers.get("X-Admin-Key", "").strip()
        auth_header = request.headers.get("Authorization", "").strip()
        bearer_key = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        candidate = header_key or bearer_key
        if not candidate or not hmac.compare_digest(candidate, admin_key):
            logger.warning("Unauthorized admin access attempt from %s", client_host or "unknown")
            raise HTTPException(status_code=403, detail="Akses administratif ditolak")
        return True

    if client_host not in _LOOPBACK_HOSTS:
        logger.warning("Remote admin access blocked (no ADMIN_API_KEY) from %s", client_host or "unknown")
        raise HTTPException(status_code=403, detail="Akses administratif hanya diizinkan dari host lokal")
    return True
