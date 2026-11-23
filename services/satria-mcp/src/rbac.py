"""Lapisan RBAC dan resolusi konteks pengguna untuk Satria MCP."""

from __future__ import annotations

import secrets
from enum import Enum

from pydantic import BaseModel, Field

from config import SatriaMcpSettings


class RoleTier(str, Enum):
    """Tier akses pengguna pada platform."""

    FREE = "free"
    PRO = "pro"
    INSTANSI = "instansi"


class ToolZone(str, Enum):
    """Klasifikasi tingkat risiko tool."""

    GREEN = "green"    # Read-only publik & utilitas privat aman
    YELLOW = "yellow"  # Komputasi berat / berkuota (OCR, riset mendalam, analisis)
    ORANGE = "orange"  # Workflow instansi internal (tertutup total di mode retail)


TIER_RANK: dict[RoleTier, int] = {
    RoleTier.FREE: 1,
    RoleTier.PRO: 2,
    RoleTier.INSTANSI: 3,
}


ADMIN_ROLES: frozenset[str] = frozenset([
    "admin", "superadmin", "administrator", "super_admin", "pejabat"
])
ADMIN_USER_IDS: frozenset[str] = frozenset([
    "superadmin", "admin_asep", "191022999048285@lid", "asep"
])


class UserContext(BaseModel):
    """Identitas dan hak akses aktif untuk satu request MCP."""

    user_id: str = Field(..., min_length=1, max_length=128)
    tenant_id: str = Field(default="retail", min_length=1, max_length=128)
    email: str = Field(default="", max_length=254)
    tier: RoleTier = RoleTier.FREE
    role: str = Field(default="ritel", min_length=1, max_length=64)

    @property
    def namespace(self) -> str:
        """Namespace terisolasi per tenant dan user (dilarang memakai 'default')."""
        return f"satria:user:{self.tenant_id}:{self.user_id}"

    @property
    def is_admin(self) -> bool:
        """Cek apakah konteks merupakan Administrator (tier instansi, role admin, atau superadmin)."""
        return (
            self.tier == RoleTier.INSTANSI
            or self.role.lower() in ADMIN_ROLES
            or self.user_id.lower() in ADMIN_USER_IDS
        )


def resolve_tier_from_token(token: str, settings: SatriaMcpSettings) -> RoleTier | None:
    """Cocokkan Bearer token ke tier RBAC secara aman (constant-time)."""
    if not token:
        return None
    candidates: list[tuple[str, RoleTier]] = [
        (settings.instansi_token, RoleTier.INSTANSI),
        (settings.pro_token, RoleTier.PRO),
        (settings.free_token, RoleTier.FREE),
    ]
    for expected, tier in candidates:
        if expected and secrets.compare_digest(token, expected):
            return tier
    return None


def can_access_tool(
    ctx: UserContext,
    min_tier: RoleTier,
    zone: ToolZone,
    deployment_mode: str = "retail",
) -> tuple[bool, str]:
    """Evaluasi apakah konteks pengguna berhak mengakses tool tertentu."""
    if deployment_mode == "retail" and zone == ToolZone.ORANGE:
        return False, "Tool instansi (Zona Oranye) dikunci pada mode retail."
    if TIER_RANK[ctx.tier] < TIER_RANK[min_tier]:
        return (
            False,
            f"Tool memerlukan minimal tier '{min_tier.value}' (tier aktif: '{ctx.tier.value}').",
        )
    return True, "ok"

