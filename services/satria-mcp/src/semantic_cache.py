"""Semantic cache ringan berbasis embedding 384-d (`embedding-worker`) & TTL."""

from __future__ import annotations

import math
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (na * nb)


def _normalize_text(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


@dataclass
class _CacheEntry:
    tool_name: str
    normalized_query: str
    embedding: list[float] | None
    payload: dict[str, Any]
    expires_at: float


class SemanticQueryCache:
    """Cache LRU + TTL dengan pencocokan eksak & kemiripan semantik cosine."""

    def __init__(
        self,
        max_entries: int = 256,
        ttl_seconds: float = 900.0,
        similarity_threshold: float = 0.93,
    ) -> None:
        self._max_entries = max(1, int(max_entries))
        self._ttl_seconds = max(1.0, float(ttl_seconds))
        self._threshold = float(similarity_threshold)
        self._entries: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._lock = threading.RLock()
        self._exact_hits = 0
        self._semantic_hits = 0
        self._misses = 0
        self._evictions = 0

    def _compute_embedding(self, text: str) -> list[float] | None:
        try:
            from shared.embedding_client import SIDECAR_ENABLED, get_embedding

            if not SIDECAR_ENABLED:
                return None
            vec = get_embedding(text, model="all-minilm")
            return vec if vec else None
        except Exception:  # noqa: BLE001
            return None

    def _purge_expired(self, now: float) -> None:
        expired_keys = [k for k, v in self._entries.items() if v.expires_at <= now]
        for k in expired_keys:
            self._entries.pop(k, None)

    def get(
        self,
        tool_name: str,
        query: str,
        *,
        allow_semantic: bool = True,
    ) -> dict[str, Any] | None:
        norm = _normalize_text(query)
        if not norm:
            return None
        now = time.monotonic()
        exact_key = f"{tool_name}:{norm}"

        with self._lock:
            self._purge_expired(now)
            if exact_key in self._entries:
                entry = self._entries[exact_key]
                self._entries.move_to_end(exact_key)
                self._exact_hits += 1
                return dict(entry.payload, cache_hit="exact")

            if not allow_semantic:
                self._misses += 1
                return None

            # Salin kandidat vektor di bawah lock agar komputasi embedding tidak menahan lock
            candidates = [
                (key, entry.embedding)
                for key, entry in self._entries.items()
                if entry.tool_name == tool_name and entry.embedding is not None
            ]

        if not candidates:
            with self._lock:
                self._misses += 1
            return None

        query_vec = self._compute_embedding(norm)
        if query_vec is None:
            with self._lock:
                self._misses += 1
            return None

        best_key: str | None = None
        best_sim = 0.0
        for key, emb in candidates:
            if emb is None:
                continue
            sim = _cosine(query_vec, emb)
            if sim >= self._threshold and sim > best_sim:
                best_sim = sim
                best_key = key

        with self._lock:
            if best_key is not None and best_key in self._entries:
                entry = self._entries[best_key]
                if entry.expires_at > time.monotonic():
                    self._entries.move_to_end(best_key)
                    self._semantic_hits += 1
                    return dict(
                        entry.payload,
                        cache_hit="semantic",
                        cache_similarity=round(best_sim, 4),
                    )
            self._misses += 1
            return None

    def put(
        self,
        tool_name: str,
        query: str,
        payload: dict[str, Any],
        *,
        allow_semantic: bool = True,
    ) -> None:
        norm = _normalize_text(query)
        if not norm or not payload.get("ok", True):
            return
        vec = self._compute_embedding(norm) if allow_semantic else None
        now = time.monotonic()
        key = f"{tool_name}:{norm}"

        with self._lock:
            self._purge_expired(now)
            self._entries[key] = _CacheEntry(
                tool_name=tool_name,
                normalized_query=norm,
                embedding=vec,
                payload=dict(payload),
                expires_at=now + self._ttl_seconds,
            )
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
                self._evictions += 1

    def invalidate(self, tool_name: str | None = None) -> int:
        """Hapus entri cache untuk tool tertentu atau seluruh cache."""
        with self._lock:
            if tool_name is None:
                removed = len(self._entries)
                self._entries.clear()
                return removed
            prefix = f"{tool_name}:"
            keys = [k for k in self._entries if k.startswith(prefix)]
            for k in keys:
                self._entries.pop(k, None)
            return len(keys)

    def stats(self) -> dict[str, int]:
        """Kembalikan metrik hit/miss/eviction dan ukuran cache saat ini."""
        with self._lock:
            self._purge_expired(time.monotonic())
            return {
                "size": len(self._entries),
                "max_entries": self._max_entries,
                "exact_hits": self._exact_hits,
                "semantic_hits": self._semantic_hits,
                "misses": self._misses,
                "evictions": self._evictions,
            }
