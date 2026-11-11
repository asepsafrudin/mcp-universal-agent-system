"""Pengirim pesan WhatsApp untuk modul akses (TASK-273)."""

from __future__ import annotations

from typing import Protocol

from _bootstrap_path import ensure_paths

ensure_paths()


class Notifier(Protocol):
    async def send(self, phone: str, message: str) -> bool: ...


class WhatsAppNotifier:
    async def send(self, phone: str, message: str) -> bool:
        from integrations.whatsapp.whitelist_guard import normalize_phone_number
        from whatsapp_client import satria_wa_client

        clean = normalize_phone_number(phone)
        digits = "".join(c for c in clean if c.isdigit())
        if not digits:
            return False
        result = await satria_wa_client.send_message(
            user_id=f"{digits}@s.whatsapp.net", message=message
        )
        return bool(result.get("success"))


class LoggingNotifier:
    """Notifier untuk pengujian lokal: menyimpan pesan, tanpa jaringan."""

    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []

    async def send(self, phone: str, message: str) -> bool:
        self.messages.append((phone, message))
        return True
