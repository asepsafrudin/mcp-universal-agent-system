"""Adaptor whitelist Satria untuk akses web (TASK-273)."""

from __future__ import annotations

from typing import Any, Protocol

from _bootstrap_path import ensure_paths

ensure_paths()


class Whitelist(Protocol):
    def normalize(self, phone: str) -> str: ...
    def get_user(self, phone: str) -> dict[str, Any] | None: ...
    def get_by_nip(self, nip: str) -> dict[str, Any] | None: ...
    def save_web_user(self, phone: str, nip: str, name: str) -> dict[str, Any]: ...


class RealWhitelist:
    def normalize(self, phone: str) -> str:
        from integrations.whatsapp.whitelist_guard import normalize_phone_number

        return normalize_phone_number(phone)

    def get_user(self, phone: str) -> dict[str, Any] | None:
        from integrations.whatsapp.whitelist_guard import get_whitelist_user

        return get_whitelist_user(phone)

    def get_by_nip(self, nip: str) -> dict[str, Any] | None:
        from integrations.whatsapp.whitelist_guard import get_whitelist_user_by_nip

        return get_whitelist_user_by_nip(nip)

    def save_web_user(self, phone: str, nip: str, name: str) -> dict[str, Any]:
        from integrations.whatsapp.whitelist_guard import save_whitelist_user

        ok, message, data = save_whitelist_user(
            identifier=phone,
            full_name=name,
            role="WEB_VIEWER",
            permissions=["web_access"],
            nip=nip,
        )
        if not ok:
            raise RuntimeError(message)
        return data
