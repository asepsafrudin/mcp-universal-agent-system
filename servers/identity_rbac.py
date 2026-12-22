"""Helper resolusi identitas tunggal & RBAC lintas-kanal (WhatsApp + LibreChat)."""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

logger = logging.getLogger(__name__)


class FunctionalRole(str, Enum):
    """Peran fungsional kanonik untuk otorisasi lintas WhatsApp dan LibreChat."""

    PUBLIC_RETAIL = "PUBLIC_RETAIL"
    STAF_UNIT = "STAF_UNIT"
    LOKET_ULA = "LOKET_ULA"
    PIMPINAN_UNIT = "PIMPINAN_UNIT"
    SUPERADMIN = "SUPERADMIN"


ROLE_CAPABILITIES: dict[FunctionalRole, frozenset[str]] = {
    FunctionalRole.PUBLIC_RETAIL: frozenset({"public_research"}),
    FunctionalRole.STAF_UNIT: frozenset(
        {"public_research", "office_naskah", "office_arsip_internal", "ula_read_unit"}
    ),
    FunctionalRole.LOKET_ULA: frozenset(
        {
            "public_research",
            "office_naskah",
            "office_arsip_internal",
            "office_nomor_puu",
            "ula_read_unit",
            "ula_read_all",
            "ula_write_register",
        }
    ),
    FunctionalRole.PIMPINAN_UNIT: frozenset(
        {
            "public_research",
            "office_naskah",
            "office_arsip_internal",
            "ula_read_unit",
            "ula_read_all",
            "hitl_approve",
        }
    ),
    FunctionalRole.SUPERADMIN: frozenset(
        {
            "public_research",
            "office_naskah",
            "office_arsip_internal",
            "office_nomor_puu",
            "ula_read_unit",
            "ula_read_all",
            "ula_write_register",
            "hitl_approve",
            "admin_system",
        }
    ),
}


@dataclass(frozen=True)
class UnifiedUserProfile:
    """Representasi profil pengguna dan unit kerja yang seragam lintas kanal."""

    canonical_user_id: str
    whatsapp_id: str | None = None
    email: str | None = None
    name: str | None = None
    segment: str = "default"
    unit_code: str = "EXTERNAL"
    functional_role: FunctionalRole = FunctionalRole.PUBLIC_RETAIL
    tier: str = "free"
    resolved_from: str = "fallback"

    def has_capability(self, capability: str) -> bool:
        """Periksa apakah peran pengguna memiliki kapabilitas tertentu."""
        return capability in ROLE_CAPABILITIES.get(self.functional_role, frozenset())

    def can_view_ula_unit(self, target_unit: str | None) -> bool:
        """Periksa izin baca data ULA berdasarkan unit kerja dan peran fungsional."""
        if self.has_capability("ula_read_all"):
            return True
        if not self.has_capability("ula_read_unit"):
            return False
        if not target_unit or self.unit_code in ("", "EXTERNAL"):
            return False
        return (
            self.unit_code.strip().upper().replace("_", " ")
            == target_unit.strip().upper().replace("_", " ")
        )


def _parse_role(raw_role: str | None, segment: str | None) -> FunctionalRole:
    """Normalisasi nilai functional_role dengan fallback berbasis segmen lama."""
    if raw_role:
        try:
            return FunctionalRole(raw_role.strip().upper())
        except ValueError:
            pass
    seg = (segment or "").strip().lower()
    if seg == "superadmin":
        return FunctionalRole.SUPERADMIN
    if seg == "kantor":
        return FunctionalRole.STAF_UNIT
    return FunctionalRole.PUBLIC_RETAIL


def _query_profile_from_pg(
    *,
    whatsapp_id: str | None = None,
    email: str | None = None,
    canonical_user_id: str | None = None,
) -> dict[str, Any] | None:
    """Ambil baris profil pengguna dari PostgreSQL public.member_profiles."""
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
    except ImportError:
        return None

    conditions: list[str] = []
    params: list[Any] = []
    if whatsapp_id:
        raw_wa = whatsapp_id.strip()
        wa_candidates = [raw_wa]
        if not raw_wa.endswith("@lid"):
            digits = "".join(ch for ch in raw_wa.split("@", 1)[0] if ch.isdigit())
            if digits.startswith("0"):
                digits = "62" + digits[1:]
            if digits:
                wa_candidates.extend([digits, f"+{digits}", f"{digits}@s.whatsapp.net"])
        wa_candidates = list(dict.fromkeys(wa_candidates))
        conditions.append("(whatsapp_id = ANY(%s) OR phone = ANY(%s))")
        params.extend([wa_candidates, wa_candidates])
    if email:
        conditions.append("LOWER(email) = LOWER(%s)")
        params.append(email.strip())
    if canonical_user_id:
        conditions.append("canonical_user_id = %s")
        params.append(canonical_user_id.strip())

    if not conditions:
        return None

    sql = (
        "SELECT whatsapp_id, email, name, segment, canonical_user_id, "
        "unit_code, functional_role, tier "
        "FROM public.member_profiles "
        f"WHERE {' OR '.join(conditions)} "
        "ORDER BY (canonical_user_id IS NOT NULL) DESC, updated_at DESC NULLS LAST "
        "LIMIT 1"
    )
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("PG_DB", "mcp_knowledge"),
            user=os.getenv("PG_USER", "mcp_user"),
            password=os.getenv("POSTGRES_PASSWORD", ""),
            host=os.getenv("PG_HOST", "127.0.0.1"),
            port=os.getenv("PG_PORT", "5433"),
            connect_timeout=3,
        )
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # S3-1: RLS member_profiles hanya terbuka untuk jalur lookup identitas.
                cur.execute("SELECT set_config('app.identity_lookup', 'on', true)")
                cur.execute(sql, tuple(params))
                row = cur.fetchone()
                return dict(row) if row else None
    except Exception as exc:  # noqa: BLE001
        logger.debug("Lookup member_profiles gagal: %s", exc)
        return None
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass


_CACHE_LOCK = threading.Lock()
_PROFILE_CACHE: dict[str, tuple[float, UnifiedUserProfile]] = {}


def clear_profile_cache() -> None:
    """Bersihkan cache profil in-memory (berguna untuk pengujian atau reload)."""
    with _CACHE_LOCK:
        _PROFILE_CACHE.clear()


def resolve_unified_profile(
    *,
    whatsapp_id: str | None = None,
    email: str | None = None,
    canonical_user_id: str | None = None,
    ttl_seconds: float = 60.0,
    db_loader: Callable[..., dict[str, Any] | None] | None = None,
) -> UnifiedUserProfile:
    """Resolve profil pengguna kanonik dari WhatsApp ID, email, atau canonical_user_id."""
    norm_wa = whatsapp_id.strip() if whatsapp_id and whatsapp_id.strip() else None
    norm_email = email.strip().lower() if email and email.strip() else None
    norm_cid = canonical_user_id.strip() if canonical_user_id and canonical_user_id.strip() else None

    cache_key = f"wa={norm_wa or ''}|em={norm_email or ''}|cid={norm_cid or ''}"
    now = time.monotonic()

    if ttl_seconds > 0:
        with _CACHE_LOCK:
            cached = _PROFILE_CACHE.get(cache_key)
            if cached and cached[0] > now:
                return cached[1]

    loader = db_loader or _query_profile_from_pg
    row = loader(whatsapp_id=norm_wa, email=norm_email, canonical_user_id=norm_cid)

    if row:
        seg = row.get("segment") or "default"
        role = _parse_role(row.get("functional_role"), seg)
        fallback_id = norm_email or norm_wa or norm_cid or "anonymous"
        profile = UnifiedUserProfile(
            canonical_user_id=row.get("canonical_user_id") or fallback_id,
            whatsapp_id=row.get("whatsapp_id") or norm_wa,
            email=(row.get("email") or norm_email or None),
            name=row.get("name"),
            segment=seg,
            unit_code=row.get("unit_code") or ("SETDITJEN" if role == FunctionalRole.SUPERADMIN else "EXTERNAL"),
            functional_role=role,
            tier=row.get("tier") or ("instansi" if role != FunctionalRole.PUBLIC_RETAIL else "free"),
            resolved_from="postgres",
        )
    else:
        fallback_id = norm_email or norm_wa or norm_cid or "anonymous"
        profile = UnifiedUserProfile(
            canonical_user_id=fallback_id,
            whatsapp_id=norm_wa,
            email=norm_email,
            segment="default",
            unit_code="EXTERNAL",
            functional_role=FunctionalRole.PUBLIC_RETAIL,
            tier="free",
            resolved_from="fallback",
        )

    if ttl_seconds > 0:
        with _CACHE_LOCK:
            _PROFILE_CACHE[cache_key] = (now + ttl_seconds, profile)
    return profile
