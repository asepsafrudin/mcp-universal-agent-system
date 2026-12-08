"""Pengirim pesan WhatsApp untuk modul akses (TASK-273)."""

from __future__ import annotations

from typing import Protocol

from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()


class Notifier(Protocol):
    async def send(self, phone: str, message: str) -> bool: ...


class WhatsAppNotifier:
    async def send(self, phone: str, message: str) -> bool:
        try:
            from integrations.whatsapp.whitelist_guard import normalize_phone_number
        except ImportError:
            # Idem whitelist: path diturunkan dari modul, bukan literal host.
            import sys

            p = str(MCP_ROOT / "workspace" / "evaluasi-uu23-2014")
            if p not in sys.path:
                sys.path.insert(0, p)
            from serve.whitelist_guard import normalize_phone_number

        try:
            from whatsapp_client import satria_wa_client
        except ImportError:
            satria_wa_client = None

        clean = normalize_phone_number(phone)
        digits = "".join(c for c in clean if c.isdigit())
        if not digits:
            return False
        if satria_wa_client:
            try:
                result = await satria_wa_client.send_message(
                    user_id=f"{digits}@s.whatsapp.net", message=message
                )
                return bool(result.get("success"))
            except Exception:
                return False
        return False


class LoggingNotifier:
    """Notifier untuk pengujian lokal: menyimpan pesan, tanpa jaringan."""

    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    async def send(self, phone: str, message: str) -> bool:
        self.messages.append((phone, message))
        return True
