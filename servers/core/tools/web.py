"""
Web Tools - Core Server

HTTP requests and web utilities.
"""
import asyncio
import ipaddress
import logging
import socket
from typing import Dict, Any, Optional
from urllib.parse import urljoin, urlparse

import aiohttp
import aiohttp.abc

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult
from servers.security_primitives import coerce_int, scrub_sensitive_data, tag_untrusted

logger = logging.getLogger(__name__)

# Allowed URL schemes
ALLOWED_SCHEMES = frozenset(["http", "https"])
ALLOWED_METHODS = frozenset(["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])

# Blocked domains/IPs for SSRF protection (dicek setelah normalisasi: lowercase, tanpa titik akhir)
BLOCKED_HOSTS = frozenset([
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "169.254.169.254",  # AWS metadata
    "metadata.google.internal",  # GCP metadata
])
_BLOCKED_SUFFIXES = (".localhost", ".internal", ".local")

# Header caller yang dibuang
_STRIPPED_HEADERS = {"host", "content-length", "transfer-encoding", "connection"}

MAX_RESPONSE_SIZE = 10 * 1024 * 1024
DEFAULT_TIMEOUT = 30
MAX_REDIRECTS = 5
_REDIRECT_STATUSES = (301, 302, 303, 307, 308)


def _ip_is_forbidden(ip) -> bool:
    """True bila IP bukan alamat publik global (termasuk bentuk IPv6 yang membungkus IPv4)."""
    if ip.version == 6:
        for inner in (ip.ipv4_mapped, ip.sixtofour):
            if inner is not None and _ip_is_forbidden(inner):
                return True
        if ip.teredo is not None:
            return True
    return (not ip.is_global) or ip.is_multicast


def _parse_ip_literal(host: str):
    """Parse IP literal termasuk bentuk legacy (2130706433, 0x7f.1). None bila bukan literal."""
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass
    try:
        return ipaddress.ip_address(socket.inet_ntoa(socket.inet_aton(host)))
    except (OSError, ValueError):
        return None


def _normalize_host(host: str) -> str:
    return (host or "").strip().lower().rstrip(".")


def _validate_url(url: str) -> tuple[bool, str]:
    """Validate URL for SSRF protection (tanpa DNS; resolver koneksi menutup DNS rebinding)."""
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ALLOWED_SCHEMES:
            return False, f"SCHEME_NOT_ALLOWED: scheme '{parsed.scheme}' not allowed"

        if not parsed.netloc:
            return False, "Invalid URL: no host"

        host = _normalize_host(parsed.hostname or "")
        if not host:
            return False, "Invalid URL: no host"
        if host in BLOCKED_HOSTS or host.endswith(_BLOCKED_SUFFIXES):
            return False, f"SSRF_BLOCKED: host '{host}' is blocked for security"

        ip = _parse_ip_literal(host)
        if ip is not None and _ip_is_forbidden(ip):
            return False, f"SSRF_BLOCKED: non-public IP '{host}' is blocked"

        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"URL validation error: {e}"


def _is_private_ip(host: str) -> bool:
    """Kompatibilitas: True bila host adalah IP literal non-publik."""
    ip = _parse_ip_literal(_normalize_host(host))
    return ip is not None and _ip_is_forbidden(ip)


class _SafeResolver(aiohttp.abc.AbstractResolver):
    """Resolver yang menyaring IP non-publik; IP yang dipakai connect = IP yang sudah disaring."""

    def __init__(self, inner: Optional[aiohttp.abc.AbstractResolver] = None):
        self._inner = inner or aiohttp.ThreadedResolver()
        self.blocked = False

    async def resolve(self, host, port=0, family=socket.AF_INET):
        results = await self._inner.resolve(host, port, family)
        safe = []
        for r in results:
            try:
                ip = ipaddress.ip_address(r["host"])
            except ValueError:
                continue
            if not _ip_is_forbidden(ip):
                safe.append(r)
        if not safe:
            self.blocked = True
            raise OSError("SSRF_BLOCKED: host resolves only to non-public addresses")
        return safe

    async def close(self) -> None:
        await self._inner.close()


def _make_session(timeout: int) -> aiohttp.ClientSession:
    resolver = _SafeResolver()
    connector = aiohttp.TCPConnector(resolver=resolver, use_dns_cache=False)
    session = aiohttp.ClientSession(
        connector=connector,
        trust_env=False,
        timeout=aiohttp.ClientTimeout(total=timeout),
    )
    session._ssrf_resolver = resolver  # dipakai untuk memetakan error_code
    return session


def _fail(error: str, code: str) -> Dict[str, Any]:
    return {"success": False, "error": scrub_sensitive_data(error)[:500], "error_code": code}


async def http_request_impl(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[str] = None,
    json_data: Optional[Dict[str, Any]] = None,
    timeout: Any = DEFAULT_TIMEOUT,
    max_size: int = MAX_RESPONSE_SIZE
) -> Dict[str, Any]:
    """Make HTTP request with security validation."""
    try:
        timeout = coerce_int(timeout, default=DEFAULT_TIMEOUT, min_value=1, max_value=60)
    except ValueError:
        return _fail("Parameter 'timeout' must be an integer", "INVALID_PARAMETER")
    max_size = max(1, min(int(max_size), MAX_RESPONSE_SIZE))

    method = str(method or "GET").upper()
    if method not in ALLOWED_METHODS:
        return _fail(f"Method '{method}' not allowed", "METHOD_NOT_ALLOWED")

    is_valid, error = _validate_url(url)
    if not is_valid:
        logger.warning("http_request_blocked: error=%s", scrub_sensitive_data(error))
        return _fail(error, error.split(":")[0] if error.split(":")[0].isupper() else "SSRF_BLOCKED")

    request_headers = {
        "User-Agent": "MCP-Core-Server/1.0",
        **{k: str(v) for k, v in (headers or {}).items()
           if k.lower() not in _STRIPPED_HEADERS and not k.lower().startswith("proxy-")},
    }

    session = None
    try:
        async with _make_session(timeout) as session:
            current_url, current_method = url, method
            body_kwargs: Dict[str, Any] = {"data": data, "json": json_data}
            for hop in range(MAX_REDIRECTS + 1):
                async with session.request(
                    method=current_method,
                    url=current_url,
                    headers=request_headers,
                    allow_redirects=False,
                    **body_kwargs,
                ) as response:
                    if response.status in _REDIRECT_STATUSES and response.headers.get("Location"):
                        if hop >= MAX_REDIRECTS:
                            return _fail("Too many redirects", "TOO_MANY_REDIRECTS")
                        next_url = urljoin(current_url, response.headers["Location"])
                        ok, err = _validate_url(next_url)
                        if not ok:
                            return _fail(f"Redirect blocked: {err}", "SSRF_BLOCKED")
                        if response.status == 303 or (response.status in (301, 302) and current_method == "POST"):
                            current_method = "GET"
                            body_kwargs = {"data": None, "json": None}
                        current_url = next_url
                        continue

                    content_length = response.headers.get("Content-Length")
                    if content_length and content_length.isdigit() and int(content_length) > max_size:
                        return _fail(f"Response too large: {content_length} bytes", "RESPONSE_TOO_LARGE")

                    buf = bytearray()
                    truncated = False
                    async for chunk in response.content.iter_chunked(65536):
                        remaining = max_size - len(buf)
                        if len(chunk) > remaining:
                            buf.extend(chunk[:remaining])
                            truncated = True
                            break
                        buf.extend(chunk)
                    content = bytes(buf).decode(response.charset or "utf-8", errors="replace")

                    logger.info("http_request_success: method=%s status=%d", current_method, response.status)
                    result = {
                        "success": True,
                        "status": response.status,
                        "headers": dict(response.headers),
                        "content": content,
                        "content_length": len(content),
                        "truncated": truncated,
                    }
                    return tag_untrusted(result, text_fields=("content",))
            return _fail("Too many redirects", "TOO_MANY_REDIRECTS")

    except asyncio.TimeoutError:
        logger.error("http_request_timeout: timeout=%d", timeout)
        return _fail(f"Request timed out after {timeout} seconds", "HTTP_TIMEOUT")
    except aiohttp.ClientError as e:
        msg = str(e)
        resolver = getattr(session, "_ssrf_resolver", None)
        code = "SSRF_BLOCKED" if ("SSRF_BLOCKED" in msg or getattr(resolver, "blocked", False)) else "HTTP_REQUEST_ERROR"
        logger.error("http_request_client_error: code=%s", code)
        return _fail(f"Client error: {msg}", code)
    except OSError as e:
        code = "SSRF_BLOCKED" if "SSRF_BLOCKED" in str(e) else "HTTP_REQUEST_ERROR"
        return _fail(str(e), code)
    except Exception as e:  # noqa: BLE001
        logger.error("http_request_error: error=%s", scrub_sensitive_data(str(e))[:200])
        return _fail(str(e), "HTTP_REQUEST_ERROR")


@register_tool
class HttpRequestTool(BaseTool):
    """Tool to make HTTP requests."""
    
    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="http_request",
            description="Make HTTP request with security validation (SSRF protection)",
            parameters=[
                ToolParameter(name="url", type="string", description="URL to request", required=True),
                ToolParameter(name="method", type="string", description="HTTP method", required=False, default="GET"),
                ToolParameter(name="headers", type="object", description="Request headers", required=False),
                ToolParameter(name="data", type="string", description="Request body (string)", required=False),
                ToolParameter(name="json_data", type="object", description="Request body (JSON)", required=False),
                ToolParameter(name="timeout", type="integer", description="Timeout in seconds", required=False, default=DEFAULT_TIMEOUT),
            ],
            returns="Dict with status, headers, content"
        )
    
    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        url = payload.get("url")
        if not url:
            return ToolResult.failure("Missing required parameter: url", "MISSING_PARAMETERS")
        
        result = await http_request_impl(
            url=url,
            method=payload.get("method", "GET"),
            headers=payload.get("headers"),
            data=payload.get("data"),
            json_data=payload.get("json_data"),
            timeout=payload.get("timeout", DEFAULT_TIMEOUT)
        )
        
        if result.get("success"):
            return ToolResult.success(result)
        return ToolResult.failure(result.get("error", "Error"), result.get("error_code", "HTTP_REQUEST_ERROR"))


# Backward compatibility
http_request = http_request_impl


@register_tool
class RustScrapeUrlTool(BaseTool):
    """Tool MCP kanonik untuk membaca URL publik menjadi Markdown lewat sidecar `rust-crawler` (:8110)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="rust_scrape_url",
            description=(
                "Fetch a public URL via the SSRF-guarded Rust crawler sidecar (:8110) "
                "and return sanitized Markdown tagged as untrusted external data."
            ),
            parameters=[
                ToolParameter(
                    name="url",
                    type="string",
                    description="Public HTTP/HTTPS URL to scrape",
                    required=True,
                ),
                ToolParameter(
                    name="timeout_secs",
                    type="integer",
                    description="Request timeout in seconds (1-30)",
                    required=False,
                    default=15,
                ),
                ToolParameter(
                    name="max_chars",
                    type="integer",
                    description="Maximum Markdown output length in characters",
                    required=False,
                    default=16000,
                ),
            ],
            returns="Dict with title, untrusted_external markdown, status_code, and request_id",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        import os
        import uuid

        url = str(payload.get("url") or "").strip()
        if not url:
            return ToolResult.failure("Missing required parameter: url", "MISSING_PARAMETERS")

        timeout_secs = coerce_int(payload.get("timeout_secs"), default=15, min_value=1, max_value=30)
        max_chars = coerce_int(payload.get("max_chars"), default=16000, min_value=100, max_value=200000)
        crawler_url = (os.getenv("RUST_CRAWLER_URL") or "http://127.0.0.1:8110").rstrip("/")
        internal_token = (os.getenv("RUST_CRAWLER_INTERNAL_TOKEN") or "").strip()
        req_id = f"ide-{uuid.uuid4().hex[:12]}"

        headers: Dict[str, str] = {"X-Request-Id": req_id}
        if internal_token:
            headers["X-Internal-Token"] = internal_token

        try:
            client_timeout = aiohttp.ClientTimeout(total=float(timeout_secs + 5))
            async with aiohttp.ClientSession(timeout=client_timeout) as session:
                async with session.post(
                    f"{crawler_url}/v1/scrape",
                    json={"url": url, "timeout_secs": timeout_secs, "max_chars": max_chars},
                    headers=headers,
                ) as resp:
                    data = await resp.json(content_type=None)
                    if resp.status != 200:
                        return ToolResult.failure(
                            str(data.get("error", f"HTTP {resp.status}")),
                            str(data.get("code", "SCRAPE_FAILED")),
                        )
        except Exception as exc:  # noqa: BLE001
            return ToolResult.failure(
                f"rust-crawler unavailable: {scrub_sensitive_data(str(exc))[:200]}",
                "CRAWLER_UNAVAILABLE",
            )

        markdown = str(data.get("markdown", ""))
        result_payload = tag_untrusted(
            {
                "schema_version": data.get("schema_version", "1.0"),
                "trust": data.get("trust", "untrusted_external"),
                "request_id": data.get("request_id", req_id),
                "url": data.get("url", url),
                "final_url": data.get("final_url", url),
                "status_code": data.get("status_code", 200),
                "title": data.get("title"),
                "markdown": markdown,
                "truncated": bool(data.get("truncated", False)),
                "original_length": int(data.get("original_length", len(markdown))),
            },
            text_fields=("markdown",),
        )
        return ToolResult.success(result_payload)