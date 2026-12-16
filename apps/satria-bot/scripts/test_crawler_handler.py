"""Unit test untuk integrasi `rust-crawler` di `apps/satria-bot`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from handlers.crawler_handler import CrawlerClient, extract_first_url  # noqa: E402
from intent_router import IntentRouter  # noqa: E402


def test_extract_first_url() -> None:
    assert extract_first_url("Tolong ringkas https://example.com/berita?id=1.") == "https://example.com/berita?id=1"
    assert extract_first_url("Tidak ada tautan di sini") is None


@pytest.mark.asyncio
async def test_intent_router_detects_url_reader() -> None:
    intent = await IntentRouter.route("Tolong baca https://jdih.kemendagri.go.id/detail", has_media=False)
    assert intent == "url_reader"


@pytest.mark.asyncio
async def test_crawler_client_scrape_success_and_ssrf_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "service": "rust-crawler"})
        if request.url.path == "/v1/scrape":
            req_id = request.headers.get("x-request-id", "")
            body = json.loads(request.content.decode("utf-8"))
            if "127.0.0.1" in body["url"]:
                return httpx.Response(
                    403,
                    json={
                        "code": "SSRF_BLOCKED",
                        "retryable": False,
                        "request_id": req_id,
                        "error": "Alamat IP tujuan tidak diizinkan oleh kebijakan keamanan",
                    },
                )
            return httpx.Response(
                200,
                json={
                    "schema_version": "1.0",
                    "trust": "untrusted_external",
                    "request_id": req_id,
                    "url": body["url"],
                    "final_url": body["url"],
                    "status_code": 200,
                    "content_type": "text/html",
                    "title": "Contoh Halaman",
                    "markdown": "# Contoh\n\nIsi artikel.",
                    "truncated": False,
                    "original_length": 22,
                },
            )
        return httpx.Response(404, json={"error": "Not found"})

    client = CrawlerClient(transport=httpx.MockTransport(handler))
    assert await client.health_check() is True

    ok = await client.scrape_url("https://example.com/artikel", request_id="satria-uji-1")
    assert ok["success"] is True
    assert ok["trust"] == "untrusted_external"
    assert ok["request_id"] == "satria-uji-1"
    assert ok["title"] == "Contoh Halaman"
    assert "Isi artikel." in ok["markdown"]

    blocked = await client.scrape_url("http://127.0.0.1/health", request_id="satria-uji-2")
    assert blocked["success"] is False
    assert blocked["code"] == "SSRF_BLOCKED"
    assert blocked["retryable"] is False
    assert blocked["request_id"] == "satria-uji-2"


@pytest.mark.asyncio
async def test_crawler_client_handles_connection_failure() -> None:
    def failing_handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    client = CrawlerClient(transport=httpx.MockTransport(failing_handler))
    assert await client.health_check() is False

    res = await client.scrape_url("https://example.com")
    assert res["success"] is False
    assert res["code"] == "CRAWLER_UNAVAILABLE"
    assert res["retryable"] is True
