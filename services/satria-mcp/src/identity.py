"""Resolusi identitas server-side untuk Satria MCP (TASK-333 S1-4 & S1-11).

Identitas efektif **tidak** diambil dari header mentah. Sumber kebenaran adalah
``public.member_profiles`` pada PostgreSQL :5433. Bila kredensial tidak tersedia
atau email kosong/literal template, resolusi gagal-tertutup (``None``) sehingga
konteks menjadi anonim dan tier diturunkan ke FREE.

Variabel env yang dibaca (khusus identitas, agar tidak perlu memuat seluruh
``.env.core`` ke proses ini):
``MCP_IDENTITY_PG_HOST``, ``_PORT``, ``_DB``, ``_USER``, ``_PASSWORD``.
Fallback ke ``PG_*``/``POSTGRES_PASSWORD`` bila variabel khusus tidak diisi.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Optional

import psycopg

_CACHE: dict[str, tuple[float, Optional["IdentityProfile"]]] = {}
_TTL_SECONDS = 60.0


@dataclass(frozen=True)
class IdentityProfile:
    """Profil identitas kanonik hasil resolusi dari basis data."""

    canonical_user_id: str
    email: str
    name: Optional[str]
    segment: str
    unit_code: str
    functional_role: str
    tier: str


def _connect_kwargs() -> dict[str, object]:
    """Parameter koneksi identitas; kosong bila password tidak tersedia."""
    password = os.getenv("MCP_IDENTITY_PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "")
    if not password:
        return {}
    return {
        "host": os.getenv("MCP_IDENTITY_PG_HOST") or os.getenv("PG_HOST", "127.0.0.1"),
        "port": os.getenv("MCP_IDENTITY_PG_PORT") or os.getenv("PG_PORT", "5433"),
        "dbname": os.getenv("MCP_IDENTITY_PG_DB") or os.getenv("PG_DB", "mcp_knowledge"),
        "user": os.getenv("MCP_IDENTITY_PG_USER") or os.getenv("PG_USER", "mcp_user"),
        "password": password,
        "connect_timeout": 3,
    }


def resolve_identity_by_email(email: Optional[str]) -> Optional[IdentityProfile]:
    """Kembalikan profil identitas untuk email, atau ``None`` (fail-closed)."""
    clean = (email or "").strip().lower()
    if not clean or clean.startswith("{{"):
        return None

    now = time.monotonic()
    cached = _CACHE.get(clean)
    if cached and cached[0] > now:
        return cached[1]

    kwargs = _connect_kwargs()
    profile: Optional[IdentityProfile] = None
    if kwargs:
        try:
            with psycopg.connect(**kwargs) as conn:
                with conn.cursor() as cur:
                    # S3-1: buka policy RLS khusus lookup identitas.
                    cur.execute("SELECT set_config('app.identity_lookup', 'on', true)")
                    cur.execute(
                        "SELECT canonical_user_id, email, name, segment, unit_code, "
                        "functional_role, tier FROM public.member_profiles "
                        "WHERE LOWER(email) = %s "
                        "ORDER BY updated_at DESC NULLS LAST LIMIT 1",
                        (clean,),
                    )
                    row = cur.fetchone()
            if row:
                profile = IdentityProfile(
                    canonical_user_id=row[0] or (row[1] or clean),
                    email=(row[1] or clean).lower(),
                    name=row[2],
                    segment=row[3] or "default",
                    unit_code=row[4] or "EXTERNAL",
                    functional_role=str(row[5] or "PUBLIC_RETAIL").upper(),
                    tier=row[6] or "free",
                )
        except Exception:  # noqa: BLE001
            profile = None

    _CACHE[clean] = (now + _TTL_SECONDS, profile)
    return profile


def clear_identity_cache() -> None:
    """Bersihkan cache identitas (untuk pengujian atau reload profil)."""
    _CACHE.clear()
