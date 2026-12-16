"""
Perkakas MCP Multi-Tenant Profil & Sesi SRIKANDI pada Server ULA.

Menyediakan pengelolaan profil akun SRIKANDI terenkripsi (Fernet),
validasi sesi aktif, dan pembersihan sesi ephemeral kedaluwarsa.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from shared.browser.srikandi.auth_manager import (
    SrikandiAccountProfile,
    srikandi_auth_manager,
)

_PROFILE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def _validate_profile_id(profile_id: str) -> str:
    clean = (profile_id or "").strip()
    if not _PROFILE_ID_RE.match(clean):
        raise ValueError(
            "profile_id harus 1-64 karakter alfanumerik, '_' atau '-'."
        )
    return clean


@register_tool
class SrikandiRegisterProfileTool(BaseTool):
    """Mendaftarkan atau memperbarui profil akun SRIKANDI terenkripsi."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="srikandi_register_profile",
            description=(
                "Mendaftarkan atau memperbarui profil akun SRIKANDI (kredensial "
                "dienkripsi Fernet) dengan dukungan TTL sesi ephemeral."
            ),
            parameters=[
                ToolParameter(
                    name="profile_id",
                    type="string",
                    description="ID profil unik (contoh: client_12345 atau tu_supd2).",
                    required=True,
                ),
                ToolParameter(
                    name="username",
                    type="string",
                    description="Username/NIP akun SRIKANDI.",
                    required=True,
                ),
                ToolParameter(
                    name="password",
                    type="string",
                    description="Password akun SRIKANDI (disimpan terenkripsi Fernet).",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="label",
                    type="string",
                    description="Label deskriptif profil.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="unit_kerja",
                    type="string",
                    description="Nama unit kerja pemilik profil.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="ttl_hours",
                    type="integer",
                    description="Masa berlaku profil/sesi ephemeral dalam jam (opsional).",
                    required=False,
                    default=None,
                ),
            ],
            returns="JSON profil akun SRIKANDI termasking dan status enkripsi",
        )

    async def execute(self, **kwargs: Any) -> ToolResult:
        try:
            pid = _validate_profile_id(str(kwargs.get("profile_id", "")))
            username = str(kwargs.get("username", "")).strip()
            if not username:
                return ToolResult(success=False, error="username tidak boleh kosong.")

            password = str(kwargs.get("password") or "")
            label = str(kwargs.get("label") or pid).strip()
            unit_kerja = str(kwargs.get("unit_kerja") or "").strip()
            ttl_raw: Optional[Any] = kwargs.get("ttl_hours")
            ttl_hours = int(ttl_raw) if ttl_raw is not None and str(ttl_raw).strip() != "" else None
            if ttl_hours is not None and ttl_hours <= 0:
                return ToolResult(success=False, error="ttl_hours harus > 0.")

            profile = SrikandiAccountProfile(
                profile_id=pid,
                label=label,
                username=username,
                password=password,
                unit_kerja=unit_kerja,
                session_file=str(srikandi_auth_manager.get_session_file(pid)),
                ttl_hours=ttl_hours,
            )
            ok = srikandi_auth_manager.save_profile(profile)
            if not ok:
                return ToolResult(success=False, error="Gagal menyimpan profil SRIKANDI.")

            return ToolResult(
                success=True,
                data={
                    "profile": profile.to_dict(mask_secret=True),
                    "encrypted": bool(password),
                },
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


@register_tool
class SrikandiListProfilesTool(BaseTool):
    """Menampilkan daftar profil akun SRIKANDI terdaftar (password dimasking)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="srikandi_list_profiles",
            description="Menampilkan daftar profil akun SRIKANDI terdaftar beserta status sesi.",
            parameters=[],
            returns="JSON daftar profil SRIKANDI dengan password termasking",
        )

    async def execute(self, **kwargs: Any) -> ToolResult:
        try:
            profiles = srikandi_auth_manager.list_profiles(mask_secret=True)
            return ToolResult(
                success=True,
                data={"profiles": profiles, "total": len(profiles)},
            )
        except Exception as e:
            return ToolResult(success=False, error=str(e))


@register_tool
class SrikandiCheckSessionTool(BaseTool):
    """Memeriksa validitas sesi Playwright SRIKANDI untuk profile_id tertentu."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="srikandi_check_session",
            description="Memverifikasi apakah sesi browser tersimpan untuk profile_id masih aktif.",
            parameters=[
                ToolParameter(
                    name="profile_id",
                    type="string",
                    description="ID profil akun SRIKANDI (default: 'default').",
                    required=False,
                    default="default",
                ),
            ],
            returns="JSON status validitas sesi browser SRIKANDI",
        )

    async def execute(self, **kwargs: Any) -> ToolResult:
        try:
            pid = _validate_profile_id(str(kwargs.get("profile_id") or "default"))
            res: Dict[str, Any] = await srikandi_auth_manager.check_session_validity(pid)
            return ToolResult(success=True, data=res)
        except Exception as e:
            return ToolResult(success=False, error=str(e))


@register_tool
class SrikandiPurgeExpiredSessionsTool(BaseTool):
    """Menghapus profil ephemeral dan berkas sesi SRIKANDI yang sudah kedaluwarsa."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="srikandi_purge_expired_sessions",
            description="Membersihkan profil ephemeral dan file sesi SRIKANDI yang melewati TTL.",
            parameters=[
                ToolParameter(
                    name="default_orphan_ttl_hours",
                    type="integer",
                    description="Batas usia jam untuk berkas sesi orphan client_* (default: 24).",
                    required=False,
                    default=24,
                ),
            ],
            returns="JSON daftar profil dan file sesi kedaluwarsa yang dibersihkan",
        )

    async def execute(self, **kwargs: Any) -> ToolResult:
        try:
            ttl = int(kwargs.get("default_orphan_ttl_hours") or 24)
            res = srikandi_auth_manager.purge_expired_sessions(default_orphan_ttl_hours=ttl)
            return ToolResult(success=True, data=res)
        except Exception as e:
            return ToolResult(success=False, error=str(e))
