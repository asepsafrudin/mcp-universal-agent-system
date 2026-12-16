"""Client HTTP async untuk layanan sidecar Rust Web Crawler (`rust-crawler` :8110)."""

from __future__ import annotations

import os
import re
import uuid
from typing import Any

import httpx

DEFAULT_CRAWLER_URL = "http://127.0.0.1:8110"
_URL_PATTERN = re.compile(r"https?://[^\s<>\"'\]\)]+", re.IGNORECASE)


def extract_first_url(text: str) -> str | None:
    """Mengekstrak URL http/https pertama dari teks pesan pengguna."""
    if not text:
        return None
    match = _URL_PATTERN.search(text)
    if not match:
        return None
    return match.group(0).rstrip(".,;:!?")


class CrawlerClient:
    """Klien async untuk berinteraksi dengan microservice `rust-crawler`."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 20.0,
        internal_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv("RUST_CRAWLER_URL") or DEFAULT_CRAWLER_URL).rstrip("/")
        self.timeout = timeout
        self.internal_token = (
            internal_token
            if internal_token is not None
            else os.getenv("RUST_CRAWLER_INTERNAL_TOKEN")
        )
        self._transport = transport

    def _build_client(self) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {
            "base_url": self.base_url,
            "timeout": self.timeout,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.AsyncClient(**kwargs)

    async def health_check(self) -> bool:
        """Memeriksa kesehatan layanan `rust-crawler` via `GET /health`."""
        try:
            async with self._build_client() as client:
                resp = await client.get("/health")
                return resp.status_code == 200 and resp.json().get("status") == "ok"
        except (httpx.HTTPError, ValueError):
            return False

    async def scrape_url(
        self,
        url: str,
        timeout_secs: int = 15,
        max_chars: int = 12_000,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Mengambil konten URL tunggal sebagai Markdown melalui `POST /v1/scrape`."""
        req_id = request_id or f"satria-{uuid.uuid4().hex[:12]}"
        payload = {
            "url": url,
            "timeout_secs": timeout_secs,
            "max_chars": max_chars,
        }
        req_headers = {"X-Request-Id": req_id}
        if self.internal_token:
            req_headers["X-Internal-Token"] = self.internal_token

        try:
            async with self._build_client() as client:
                resp = await client.post(
                    "/v1/scrape",
                    json=payload,
                    headers=req_headers,
                )
        except httpx.TimeoutException:
            return {
                "success": False,
                "code": "TIMEOUT",
                "retryable": True,
                "request_id": req_id,
                "error": "Layanan rust-crawler mengalami timeout.",
            }
        except httpx.HTTPError as exc:
            return {
                "success": False,
                "code": "CRAWLER_UNAVAILABLE",
                "retryable": True,
                "request_id": req_id,
                "error": f"Gagal menghubungi layanan rust-crawler: {exc}",
            }

        try:
            data = resp.json()
        except ValueError:
            return {
                "success": False,
                "code": "INVALID_RESPONSE",
                "retryable": False,
                "request_id": req_id,
                "error": f"Respons tidak valid dari rust-crawler (HTTP {resp.status_code}).",
            }

        if resp.status_code != 200:
            return {
                "success": False,
                "code": data.get("code", "SCRAPE_FAILED"),
                "retryable": bool(data.get("retryable", False)),
                "request_id": data.get("request_id", req_id),
                "error": data.get("error", f"HTTP {resp.status_code}"),
            }

        return {
            "success": True,
            "schema_version": data.get("schema_version", "1.0"),
            "trust": data.get("trust", "untrusted_external"),
            "request_id": data.get("request_id", req_id),
            "url": data.get("url", url),
            "final_url": data.get("final_url", url),
            "status_code": data.get("status_code", 200),
            "title": data.get("title"),
            "markdown": data.get("markdown", ""),
            "truncated": bool(data.get("truncated", False)),
            "original_length": int(data.get("original_length", len(data.get("markdown", "")))),
        }
