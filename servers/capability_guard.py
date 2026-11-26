"""Penjaga capability per-tool untuk server MCP (TASK-333 S1-2/S1-3).

Modul ini tidak memakai ``@register_tool`` dan tidak mengimpor domain server,
sehingga aman dipakai bersama oleh ``servers.office`` dan ``servers.ula`` tanpa
efek samping registrasi tool.

Aturan:
- Email kosong atau masih berupa literal template ``{{...}}`` → tanpa capability
  (fail-closed), bukan akses penuh.
- Capability hanya berasal dari profil PostgreSQL (``member_profiles``); fallback
  allowlist eksplisit dapat diberikan pemanggil untuk operator tepercaya.
"""
from __future__ import annotations

from typing import Iterable, Mapping

from fastapi import HTTPException

from servers import identity_rbac


def capabilities_for_email(
    email: str | None,
    *,
    fallback_allowlist: Iterable[str] = (),
) -> frozenset[str]:
    """Resolusi capability berdasarkan email; fail-closed tanpa identitas sah."""
    clean = (email or "").strip().lower()
    if not clean or clean.startswith("{{"):
        return frozenset()

    allowed = {item.strip().lower() for item in fallback_allowlist if item and item.strip()}
    if clean in allowed:
        return identity_rbac.ROLE_CAPABILITIES[identity_rbac.FunctionalRole.SUPERADMIN]

    try:
        profile = identity_rbac.resolve_unified_profile(email=clean)
    except Exception:  # noqa: BLE001
        return frozenset()
    if profile.resolved_from != "postgres":
        return frozenset()
    return identity_rbac.ROLE_CAPABILITIES.get(profile.functional_role, frozenset())


def enforce_capability(
    tool_name: str,
    email: str | None,
    required_by_tool: Mapping[str, str],
    *,
    fallback_allowlist: Iterable[str] = (),
    server_label: str = "mcp",
) -> None:
    """Tolak eksekusi tool bila capability yang diminta tidak dimiliki."""
    required = required_by_tool.get(tool_name)
    if not required:
        return
    capabilities = capabilities_for_email(email, fallback_allowlist=fallback_allowlist)
    if required not in capabilities:
        raise HTTPException(
            status_code=403,
            detail=(
                f"Akses ditolak oleh {server_label}: tool '{tool_name}' memerlukan "
                f"kapabilitas '{required}'. Identitas tidak memiliki hak tersebut."
            ),
        )
