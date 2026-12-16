"""Penjaga laju & idempotensi webhook WhatsApp (TASK-333 S1-8).

Membatasi banjir permintaan per-pengguna dan global (sliding window), serta
mencegah pemrosesan ganda untuk ``request_id`` yang sama. Semua state in-memory
per-proses; unit bot berjalan sebagai satu proses uvicorn.

Konfigurasi env:
- ``SATRIA_WEBHOOK_LIMIT_ENABLED`` (default ``1``)
- ``SATRIA_WEBHOOK_RATE_PER_USER`` (default ``30`` per window)
- ``SATRIA_WEBHOOK_RATE_GLOBAL`` (default ``300`` per window)
- ``SATRIA_WEBHOOK_WINDOW_SECONDS`` (default ``60``)
- ``SATRIA_WEBHOOK_DEDUP_TTL`` (default ``600`` detik)
- ``SATRIA_WEBHOOK_DEDUP_MODE``: ``ignore`` (200 idempoten, default) atau ``reject`` (409)
"""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


class WebhookGuard:
    """Sliding-window rate limiter + dedup ``request_id``."""

    def __init__(
        self,
        *,
        per_user: int = 30,
        global_limit: int = 300,
        window_seconds: float = 60.0,
        dedup_ttl_seconds: float = 600.0,
        dedup_mode: str = "ignore",
        enabled: bool = True,
    ) -> None:
        self.per_user = max(0, per_user)
        self.global_limit = max(0, global_limit)
        self.window_seconds = max(1.0, window_seconds)
        self.dedup_ttl_seconds = max(0.0, dedup_ttl_seconds)
        self.dedup_mode = "reject" if dedup_mode.strip().lower() == "reject" else "ignore"
        self.enabled = enabled
        self._per_user: dict[str, deque[float]] = defaultdict(deque)
        self._global: deque[float] = deque()
        self._seen: dict[str, float] = {}
        self.blocked = 0
        self.accepted = 0

    @classmethod
    def from_env(cls) -> WebhookGuard:
        """Bangun guard dari konfigurasi env (default aman)."""
        return cls(
            per_user=_int_env("SATRIA_WEBHOOK_RATE_PER_USER", 30),
            global_limit=_int_env("SATRIA_WEBHOOK_RATE_GLOBAL", 300),
            window_seconds=_float_env("SATRIA_WEBHOOK_WINDOW_SECONDS", 60.0),
            dedup_ttl_seconds=_float_env("SATRIA_WEBHOOK_DEDUP_TTL", 600.0),
            dedup_mode=os.getenv("SATRIA_WEBHOOK_DEDUP_MODE", "ignore"),
            enabled=os.getenv("SATRIA_WEBHOOK_LIMIT_ENABLED", "1").strip().lower()
            in {"1", "true", "yes", "on"},
        )

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._global and self._global[0] < cutoff:
            self._global.popleft()
        for key in list(self._per_user):
            bucket = self._per_user[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if not bucket:
                self._per_user.pop(key, None)
        for key in [k for k, ts in self._seen.items() if now - ts > self.dedup_ttl_seconds]:
            self._seen.pop(key, None)

    def check(
        self,
        user_id: str,
        request_id: str | None,
        *,
        now: float | None = None,
    ) -> tuple[bool, str]:
        """Kembalikan ``(allowed, reason)``.

        ``reason``: ``ok`` | ``duplicate`` | ``rate_user`` | ``rate_global``.
        """
        if not self.enabled:
            return True, "ok"

        moment = time.monotonic() if now is None else now
        self._prune(moment)

        key = (request_id or "").strip()
        if key and key in self._seen:
            self.blocked += 1
            return False, "duplicate"

        user_key = (user_id or "anonymous").strip() or "anonymous"
        bucket = self._per_user[user_key]
        if self.per_user and len(bucket) >= self.per_user:
            self.blocked += 1
            return False, "rate_user"
        if self.global_limit and len(self._global) >= self.global_limit:
            self.blocked += 1
            return False, "rate_global"

        bucket.append(moment)
        self._global.append(moment)
        if key:
            self._seen[key] = moment
        self.accepted += 1
        return True, "ok"

    def stats(self) -> dict[str, int | float | str | bool]:
        """Ringkasan untuk endpoint kesehatan."""
        return {
            "enabled": self.enabled,
            "per_user": self.per_user,
            "global": self.global_limit,
            "window_seconds": self.window_seconds,
            "dedup_ttl_seconds": self.dedup_ttl_seconds,
            "dedup_mode": self.dedup_mode,
            "accepted": self.accepted,
            "blocked": self.blocked,
        }
