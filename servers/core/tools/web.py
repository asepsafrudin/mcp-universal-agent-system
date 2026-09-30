"""
Web Tools - Core Server

HTTP requests and web utilities.
"""
import asyncio
import logging
from typing import Dict, Any, Optional
from urllib.parse import urlparse

import aiohttp

from servers.core.tools.base import BaseTool, ToolDefinition, ToolParameter, register_tool, ToolResult

logger = logging.getLogger(__name__)

# Allowed URL schemes
ALLOWED_SCHEMES = frozenset(["http", "https"])

# Blocked domains/IPs for SSRF protection
BLOCKED_HOSTS = frozenset([
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "169.254.169.254",  # AWS metadata
    "metadata.google.internal",  # GCP metadata
])

# Max response size (10MB)
MAX_RESPONSE_SIZE = 10 * 1024 * 1024

# Default timeout
DEFAULT_TIMEOUT = 30


def _validate_url(url: str) -> tuple[bool, str]:
    """Validate URL for SSRF protection."""
    try:
        parsed = urlparse(url)
        
        if parsed.scheme not in ALLOWED_SCHEMES:
            return False, f"Scheme '{parsed.scheme}' not allowed"
        
        if not parsed.netloc:
            return False, "Invalid URL: no host"
        
        host = parsed.hostname or ""
        if host in BLOCKED_HOSTS:
            return False, f"Host '{host}' is blocked for security"
        
        # Block private IP ranges
        if _is_private_ip(host):
            return False, f"Private IP '{host}' is blocked"
        
        return True, ""
    except Exception as e:
        return False, f"URL validation error: {e}"


def _is_private_ip(host: str) -> bool:
    """Check if host is a private IP address."""
    import ipaddress
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False  # Not an IP, could be hostname


async def http_request_impl(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[str] = None,
    json_data: Optional[Dict[str, Any]] = None,
    timeout: int = DEFAULT_TIMEOUT,
    max_size: int = MAX_RESPONSE_SIZE
) -> Dict[str, Any]:
    """Make HTTP request with security validation."""
    # Validate URL
    is_valid, error = _validate_url(url)
    if not is_valid:
        logger.warning("http_request_blocked: url=%s error=%s", url, error)
        return {"success": False, "error": error}
    
    # Prepare headers
    request_headers = {
        "User-Agent": "MCP-Core-Server/1.0",
        **(headers or {})
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=method.upper(),
                url=url,
                headers=request_headers,
                data=data,
                json=json_data,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                # Check content length
                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > max_size:
                    return {"success": False, "error": f"Response too large: {content_length} bytes"}
                
                # Read response with size limit
                content = await response.text()
                if len(content) > max_size:
                    content = content[:max_size] + f"\n[Truncated: {len(content)} bytes total]"
                
                logger.info("http_request_success: url=%s method=%s status=%d", url, method, response.status)
                return {
                    "success": True,
                    "status": response.status,
                    "headers": dict(response.headers),
                    "content": content,
                    "content_length": len(content)
                }
                
    except asyncio.TimeoutError:
        logger.error("http_request_timeout: url=%s timeout=%d", url, timeout)
        return {"success": False, "error": f"Request timed out after {timeout} seconds"}
    except aiohttp.ClientError as e:
        logger.error("http_request_client_error: url=%s error=%s", url, str(e))
        return {"success": False, "error": f"Client error: {e}"}
    except Exception as e:
        logger.error("http_request_error: url=%s error=%s", url, str(e))
        return {"success": False, "error": str(e)}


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
        return ToolResult.failure(result.get("error", "Error"), "HTTP_REQUEST_ERROR")


# Backward compatibility
http_request = http_request_impl