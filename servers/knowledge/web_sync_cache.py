"""Helper Cache-Aside / Incremental Sync untuk data web (`rust-crawler` -> `storage/` -> `pgvector`).

Mengimplementasikan pola 4 langkah:
1. Cek data lokal & freshness (TTL) berdasarkan URL kanonik (`U7`) dan namespace.
2. Fetch pembaruan ke `rust-crawler` (`:8110/v1/scrape`) dengan fallback opsional Tier-2.
3. Diff SHA-256 konten; simpan arsip ke `storage/web_cache/` dan hanya jalankan callback
   `pgvector_upsert_fn` apabila `approved_for_pgvector=True` (kepatuhan Invariant #6).
4. Kembalikan data lokal terverifikasi untuk operasi RAG/LLM berikutnya.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import urlparse, urlunparse

import httpx

from servers.knowledge.namespace import FORBIDDEN_NAMESPACES

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = REPO_ROOT / "storage" / "web_cache"
DEFAULT_CRAWLER_URL = "http://127.0.0.1:8110"


def canonicalize_url(raw_url: str) -> str:
    """Kanonikalisasi URL: lowercase scheme/host dan hapus fragment (`U7`)."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"URL tidak valid untuk kanonikalisasi: {raw_url!r}")
    return urlunparse(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path or "/",
            parsed.params,
            parsed.query,
            "",
        )
    )


def _validate_namespace(namespace: str) -> str:
    ns = (namespace or "").strip()
    if ns.lower() in FORBIDDEN_NAMESPACES:
        raise ValueError(f"Namespace '{ns}' dilarang (Zero-Leakage Policy).")
    return ns


@dataclass
class SyncResult:
    """Hasil operasi `get_or_refresh` untuk konsumsi lokal."""

    canonical_url: str
    namespace: str
    sync_status: str  # "cache_hit" | "unchanged" | "created" | "updated"
    content_hash: str
    title: str | None
    markdown: str
    local_file: str
    pgvector_updated: bool
    trust: str = "untrusted_external"


class WebSyncCache:
    """Pengelola cache lokal & sinkronisasi inkremental hasil `rust-crawler`."""

    def __init__(
        self,
        cache_dir: Path | None = None,
        crawler_url: str | None = None,
        internal_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.cache_dir = (cache_dir or DEFAULT_CACHE_DIR).resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.cache_dir / "web_sync_index.db"
        self.crawler_url = (
            crawler_url or os.getenv("RUST_CRAWLER_URL") or DEFAULT_CRAWLER_URL
        ).rstrip("/")
        self.internal_token = (
            internal_token
            if internal_token is not None
            else os.getenv("RUST_CRAWLER_INTERNAL_TOKEN")
        )
        self._transport = transport
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS web_cache_entries (
                    namespace TEXT NOT NULL,
                    canonical_url TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    title TEXT,
                    local_file TEXT NOT NULL,
                    fetched_at REAL NOT NULL,
                    last_checked_at REAL NOT NULL,
                    pgvector_synced INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (namespace, canonical_url)
                )
                """
            )

    def lookup_local(self, url: str, namespace: str) -> dict[str, Any] | None:
        """Langkah 1: Cek keberadaan entri lokal di indeks SQLite + berkas `storage/`."""
        ns = _validate_namespace(namespace)
        canon = canonicalize_url(url)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT namespace, canonical_url, content_hash, title, local_file,
                       fetched_at, last_checked_at, pgvector_synced
                FROM web_cache_entries
                WHERE namespace = ? AND canonical_url = ?
                """,
                (ns, canon),
            ).fetchone()
        if row is None:
            return None
        file_path = Path(row["local_file"])
        if not file_path.is_file():
            return None
        return dict(row)

    async def _fetch_from_crawler(self, canon_url: str, max_chars: int = 50_000) -> dict[str, Any]:
        req_id = f"sync-{uuid.uuid4().hex[:12]}"
        headers = {"X-Request-Id": req_id}
        if self.internal_token:
            headers["X-Internal-Token"] = self.internal_token

        kwargs: dict[str, Any] = {"base_url": self.crawler_url, "timeout": 20.0}
        if self._transport is not None:
            kwargs["transport"] = self._transport

        async with httpx.AsyncClient(**kwargs) as client:
            resp = await client.post(
                "/v1/scrape",
                json={"url": canon_url, "max_chars": max_chars},
                headers=headers,
            )
            data = resp.json()
            if resp.status_code != 200:
                return {
                    "success": False,
                    "code": data.get("code", "SCRAPE_FAILED"),
                    "error": data.get("error", f"HTTP {resp.status_code}"),
                }
            return {"success": True, **data}

    async def get_or_refresh(
        self,
        url: str,
        *,
        namespace: str,
        ttl_seconds: int = 86_400,
        force_refresh: bool = False,
        approved_for_pgvector: bool = False,
        pgvector_upsert_fn: Callable[[dict[str, Any]], Awaitable[bool] | bool] | None = None,
        tier2_fallback_fn: Callable[[str], Awaitable[dict[str, Any]]] | None = None,
    ) -> SyncResult:
        """Langkah 1-4: Cek lokal -> fetch jika stale -> diff SHA-256 -> kembalikan data lokal."""
        ns = _validate_namespace(namespace)
        canon = canonicalize_url(url)
        now = time.time()

        existing = self.lookup_local(canon, ns)
        if existing and not force_refresh and (now - float(existing["last_checked_at"])) < ttl_seconds:
            md_text = Path(existing["local_file"]).read_text(encoding="utf-8")
            return SyncResult(
                canonical_url=canon,
                namespace=ns,
                sync_status="cache_hit",
                content_hash=existing["content_hash"],
                title=existing["title"],
                markdown=md_text,
                local_file=existing["local_file"],
                pgvector_updated=False,
            )

        # Langkah 2: Fetch dari Tier-1 rust-crawler, fallback Tier-2 bila perlu
        fetched = await self._fetch_from_crawler(canon)
        if (
            not fetched.get("success")
            and fetched.get("code") == "BLOCKED_BY_SITE"
            and tier2_fallback_fn is not None
        ) or (
            fetched.get("success")
            and fetched.get("likely_js_rendered")
            and tier2_fallback_fn is not None
        ):
            fetched = await tier2_fallback_fn(canon)

        if not fetched.get("success"):
            raise RuntimeError(
                f"Gagal mengambil pembaruan {canon}: {fetched.get('code')} - {fetched.get('error')}"
            )

        markdown = str(fetched.get("markdown", ""))
        title = fetched.get("title")
        new_hash = hashlib.sha256(markdown.encode("utf-8")).hexdigest()

        # Langkah 3a: Hash identik -> update timestamp saja, nol biaya re-embedding
        if existing and existing["content_hash"] == new_hash:
            with self._connect() as conn:
                conn.execute(
                    """
                    UPDATE web_cache_entries
                    SET last_checked_at = ?
                    WHERE namespace = ? AND canonical_url = ?
                    """,
                    (now, ns, canon),
                )
            return SyncResult(
                canonical_url=canon,
                namespace=ns,
                sync_status="unchanged",
                content_hash=new_hash,
                title=existing["title"] or title,
                markdown=markdown,
                local_file=existing["local_file"],
                pgvector_updated=False,
            )

        # Langkah 3b: Konten baru/berubah -> simpan ke storage/web_cache/
        safe_ns = ns.replace(":", "_")
        ns_dir = (self.cache_dir / safe_ns).resolve()
        ns_dir.mkdir(parents=True, exist_ok=True)
        local_path = ns_dir / f"{new_hash[:16]}.md"
        local_path.write_text(markdown, encoding="utf-8")

        pg_updated = False
        if approved_for_pgvector and pgvector_upsert_fn is not None:
            upsert_res = pgvector_upsert_fn(
                {
                    "namespace": ns,
                    "url": canon,
                    "title": title,
                    "markdown": markdown,
                    "content_hash": new_hash,
                    "local_file": str(local_path),
                }
            )
            if hasattr(upsert_res, "__await__"):
                pg_updated = bool(await upsert_res)
            else:
                pg_updated = bool(upsert_res)

        sync_status = "updated" if existing else "created"
        old_file = existing["local_file"] if existing else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO web_cache_entries (
                    namespace, canonical_url, content_hash, title,
                    local_file, fetched_at, last_checked_at, pgvector_synced
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(namespace, canonical_url) DO UPDATE SET
                    content_hash = excluded.content_hash,
                    title = excluded.title,
                    local_file = excluded.local_file,
                    fetched_at = excluded.fetched_at,
                    last_checked_at = excluded.last_checked_at,
                    pgvector_synced = CASE
                        WHEN excluded.pgvector_synced = 1 THEN 1
                        ELSE web_cache_entries.pgvector_synced
                    END
                """,
                (ns, canon, new_hash, title, str(local_path), now, now, int(pg_updated)),
            )
            still_referenced = False
            if old_file and old_file != str(local_path):
                row = conn.execute(
                    "SELECT 1 FROM web_cache_entries WHERE local_file = ? LIMIT 1",
                    (old_file,),
                ).fetchone()
                still_referenced = row is not None

        if old_file and old_file != str(local_path) and not still_referenced:
            self._safe_unlink(Path(old_file))

        # Langkah 4: Kembalikan data lokal untuk operasi berikutnya
        return SyncResult(
            canonical_url=canon,
            namespace=ns,
            sync_status=sync_status,
            content_hash=new_hash,
            title=title,
            markdown=markdown,
            local_file=str(local_path),
            pgvector_updated=pg_updated,
        )

    def _safe_unlink(self, path: Path) -> bool:
        """Hapus berkas hanya jika berada di dalam `self.cache_dir`."""
        try:
            resolved = path.resolve()
            resolved.relative_to(self.cache_dir)
            if resolved.is_file():
                resolved.unlink()
                return True
        except (ValueError, OSError):
            return False
        return False

    def prune_orphans(self) -> int:
        """Hapus berkas `.md` yatim di `cache_dir` yang tidak dirujuk di SQLite."""
        with self._connect() as conn:
            active_files = {
                str(Path(row["local_file"]).resolve())
                for row in conn.execute("SELECT local_file FROM web_cache_entries").fetchall()
            }
        removed = 0
        for md_file in self.cache_dir.rglob("*.md"):
            if str(md_file.resolve()) not in active_files and self._safe_unlink(md_file):
                removed += 1
        return removed
