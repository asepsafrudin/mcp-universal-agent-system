"""Notifier ringkas anti-bloat untuk peristiwa penting Agentic Task Manager."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Set, Tuple

import httpx

from apps.task_manager.config import settings

logger = logging.getLogger(__name__)

_IMPORTANT_EVENTS = {"approval_needed", "goal_completed", "goal_failed"}


class AntiBloatNotifier:
    """Mengirim notifikasi ringkas hanya untuk peristiwa kritis dengan deduplikasi."""

    def __init__(
        self,
        *,
        enabled: Optional[bool] = None,
        wa_gateway_url: Optional[str] = None,
        recipient: Optional[str] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self.enabled = settings.notify_enabled if enabled is None else enabled
        self.wa_gateway_url = (wa_gateway_url or settings.wa_gateway_url).rstrip("/")
        self.recipient = recipient if recipient is not None else settings.wa_notify_recipient
        self._http_client = http_client
        self._sent_keys: Set[Tuple[str, str]] = set()

    def format_message(
        self, event_kind: str, goal_id: str, title: str, detail: str = ""
    ) -> str:
        prefix = {
            "approval_needed": "[Task Manager — Butuh Persetujuan]",
            "goal_completed": "[Task Manager — Selesai]",
            "goal_failed": "[Task Manager — Perlu Perhatian]",
        }.get(event_kind, "[Task Manager]")
        msg = f"{prefix} {title} ({goal_id})"
        if detail:
            msg = f"{msg}\n{detail[:240]}"
        return msg

    async def notify(
        self,
        event_kind: str,
        goal_id: str,
        title: str,
        detail: str = "",
    ) -> Dict[str, Any]:
        """Kirim notifikasi jika termasuk event penting dan belum pernah dikirim."""
        if event_kind not in _IMPORTANT_EVENTS:
            return {"sent": False, "reason": "filtered_non_critical"}

        dedup_key = (goal_id, event_kind)
        if dedup_key in self._sent_keys:
            return {"sent": False, "reason": "deduplicated"}

        message = self.format_message(event_kind, goal_id, title, detail)
        if not self.enabled or not self.recipient:
            return {"sent": False, "reason": "disabled_or_no_recipient", "preview": message}

        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=settings.http_timeout_seconds)
        try:
            resp = await client.post(
                f"{self.wa_gateway_url}/send-message",
                json={"number": self.recipient, "message": message},
            )
            if resp.status_code >= 400:
                return {"sent": False, "reason": f"HTTP {resp.status_code}"}
            self._sent_keys.add(dedup_key)
            return {"sent": True, "channel": "whatsapp", "goal_id": goal_id}
        except Exception as exc:  # noqa: BLE001
            logger.debug("Gagal kirim notifikasi WA: %s", exc)
            return {"sent": False, "reason": str(exc)}
        finally:
            if owns_client:
                await client.aclose()
