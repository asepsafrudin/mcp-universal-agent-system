"""Adaptor whitelist Satria untuk akses web (TASK-273)."""

from __future__ import annotations

from typing import Any, Protocol

from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()


class Whitelist(Protocol):
    def normalize(self, phone: str) -> str: ...
    def get_user(self, phone: str) -> dict[str, Any] | None: ...
    def get_by_nip(self, nip: str) -> dict[str, Any] | None: ...
    def save_web_user(self, phone: str, nip: str, name: str) -> dict[str, Any]: ...


class RealWhitelist:
    @staticmethod
    def _guard():
        try:
            import integrations.whatsapp.whitelist_guard as wg
            return wg
        except ImportError:
            # `integrations` tidak ada di checkout repo; `serve` pada workspace
            # evaluasi-uu23-2014 adalah sumber kanonik. Path diturunkan dari
            # MCP_ROOT agar sah di runner CI, bukan literal host (TASK-349).
            import sys

            p = str(MCP_ROOT / "workspace" / "evaluasi-uu23-2014")
            if p not in sys.path:
                sys.path.insert(0, p)
            import serve.whitelist_guard as wg
            return wg

    def normalize(self, phone: str) -> str:
        return self._guard().normalize_phone_number(phone)

    def get_user(self, phone: str) -> dict[str, Any] | None:
        return self._guard().get_whitelist_user(phone)

    def get_by_nip(self, nip: str) -> dict[str, Any] | None:
        return self._guard().get_whitelist_user_by_nip(nip)

    def save_web_user(self, phone: str, nip: str, name: str) -> dict[str, Any]:
        ok, message, data = self._guard().save_whitelist_user(
            identifier=phone,
            full_name=name,
            role="WEB_VIEWER",
            permissions=["web_access"],
            nip=nip,
        )
        if not ok:
            raise RuntimeError(message)
        return data
