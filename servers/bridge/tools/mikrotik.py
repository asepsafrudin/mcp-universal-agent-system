"""
MikroTik Provider - Bridge Server

RouterOS v7 bridge over the REST API (plus SSH for config export and free-form
CLI commands, via `asyncssh`).

Router profiles:
  - "default" -> MIKROTIK_*     (public/tunnelled router)
  - "router2" -> MIKROTIK2_*    (local router)

Every tool accepts optional dynamic overrides (host/port/scheme/user/password/
tls_verify/ssh_port) that take precedence over the profile values.

Credentials are never echoed; connection errors are scrubbed.
"""
import logging
import os
import re
from typing import Any, Dict, Optional

import httpx

from servers.bridge.tools import credentials as creds

logger = logging.getLogger(__name__)

REST_TIMEOUT = 30.0
SSH_TIMEOUT = 20.0

ROUTER2_ALIASES = ("router2", "second", "lokal")


class MikrotikError(RuntimeError):
    """Raised when router connection details are missing or invalid."""


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


# --- Hardening Fase 2 (CRIT-B01) --------------------------------------------
# Perintah/jalur destruktif ditolak total; operator melakukannya manual di router.
_BLOCKED_REST_PREFIXES = ("user", "system/reset-configuration", "system/reboot", "system/shutdown", "file")
_BLOCKED_SSH_RE = re.compile(
    r"(?i)(/system\s+(reset-configuration|reboot|shutdown)|/user\b|/file\s+(remove|set)|"
    r"/import\b|/system\s+script|/system\s+scheduler|/tool\s+(fetch|sniffer)|\bremove\b|"
    r"[;\n\r&|`$])"
)


def _configured_hosts() -> set:
    return {h.strip().lower() for h in (creds.get("MIKROTIK_HOST"), creds.get("MIKROTIK2_HOST")) if h}


def check_rest_policy(method: str, path: str) -> Optional[str]:
    """Kembalikan kode error bila request REST termasuk destruktif/sensitif."""
    if method.upper() == "DELETE":
        return "DESTRUCTIVE_METHOD_BLOCKED"
    norm = path.strip().lstrip("/").lower()
    if ".." in norm:
        return "PATH_NOT_ALLOWED"
    for prefix in _BLOCKED_REST_PREFIXES:
        if norm == prefix or norm.startswith(prefix + "/") or norm.startswith(prefix + "?"):
            return "DESTRUCTIVE_PATH_BLOCKED"
    return None


def check_ssh_policy(command: str) -> Optional[str]:
    if not isinstance(command, str) or not command.strip() or len(command) > 512:
        return "COMMAND_NOT_ALLOWED"
    if _BLOCKED_SSH_RE.search(command):
        return "DESTRUCTIVE_COMMAND_BLOCKED"
    return None


def _conn(
    router: str = "default",
    router_host: Optional[str] = None,
    router_port: Optional[int] = None,
    router_scheme: Optional[str] = None,
    router_user: Optional[str] = None,
    router_password: Optional[str] = None,
    router_tls_verify: Optional[bool] = None,
    router_ssh_port: Optional[int] = None,
) -> Dict[str, Any]:
    """Resolve effective connection parameters for a router profile."""
    is_second = str(router).lower() in ROUTER2_ALIASES
    prefix = "MIKROTIK2" if is_second else "MIKROTIK"

    host = router_host if router_host is not None else creds.get(f"{prefix}_HOST")
    if not host:
        raise MikrotikError(
            f"{prefix}_HOST is not configured. Set it in services/modular-mcp/.env."
        )

    # CRIT-B01: override host ke alamat tak terdaftar TIDAK boleh memakai kredensial bawaan.
    foreign_host = router_host is not None and str(router_host).strip().lower() not in _configured_hosts()
    if foreign_host and (router_user is None or router_password is None):
        raise MikrotikError(
            "HOST_OVERRIDE_REQUIRES_EXPLICIT_CREDENTIALS: router_host tidak terdaftar; "
            "wajib menyertakan router_user dan router_password eksplisit."
        )

    def _int(value: Any, fallback: str) -> Optional[int]:
        try:
            return int(value)
        except (TypeError, ValueError):
            try:
                return int(fallback)
            except (TypeError, ValueError):
                return None

    scheme = router_scheme or creds.get(f"{prefix}_SCHEME") or "https"
    port = router_port if router_port is not None else _int(None, creds.get(f"{prefix}_PORT") or "")
    if port is None:
        port = 443 if scheme == "https" else 80

    tls_raw = creds.get(f"{prefix}_TLS_VERIFY")
    tls_verify = (
        router_tls_verify
        if router_tls_verify is not None
        else _as_bool(tls_raw, default=False)
    )

    return {
        "profile": "router2" if is_second else "default",
        "host": host,
        "port": port,
        "scheme": scheme,
        "user": router_user if router_user is not None else creds.get(f"{prefix}_USER"),
        "password": router_password if router_password is not None else creds.get(f"{prefix}_PASSWORD"),
        "tls_verify": tls_verify,
        "ssh_port": router_ssh_port if router_ssh_port is not None else _int(None, creds.get(f"{prefix}_SSH_PORT") or ""),
    }


def _safe_conn(c: Dict[str, Any]) -> Dict[str, Any]:
    """Connection info suitable for returning to a caller (no password)."""
    return {k: v for k, v in c.items() if k != "password"}


async def rest_request(
    method: str,
    path: str,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
    **conn_overrides: Any,
) -> Dict[str, Any]:
    """Issue a RouterOS REST request."""
    blocked = check_rest_policy(method, path)
    if blocked:
        return {"status": "error", "error": f"Operasi diblokir kebijakan keamanan ({blocked}).", "error_code": blocked}
    try:
        c = _conn(**conn_overrides)
    except MikrotikError as exc:
        return {"status": "error", "error": str(exc), "error_code": "connection_not_configured"}

    url = f"{c['scheme']}://{c['host']}:{c['port']}/rest/{path.lstrip('/')}"

    try:
        async with httpx.AsyncClient(
            auth=httpx.BasicAuth(c["user"] or "", c["password"] or ""),
            timeout=REST_TIMEOUT,
            verify=c["tls_verify"],
        ) as client:
            response = await client.request(
                method.upper(), url, params=params, json=json_body
            )
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "error": creds.scrub(f"RouterOS request failed: {exc}"),
            "error_code": "network_error",
            "connection": _safe_conn(c),
        }

    if response.status_code >= 400:
        return {
            "status": "error",
            "error": creds.scrub(response.text[:300]) or f"HTTP {response.status_code}",
            "error_code": "routeros_error",
            "http_status": response.status_code,
            "connection": _safe_conn(c),
        }

    body: Any
    try:
        body = response.json()
    except ValueError:
        body = response.text[:2000]

    return {
        "status": "ok",
        "method": method.upper(),
        "path": path,
        "data": body,
        "connection": _safe_conn(c),
    }


# --- Convenience readers -----------------------------------------------------
async def get_identity(**kw: Any) -> Dict[str, Any]:
    return await rest_request("GET", "system/identity", **kw)


async def get_system_resource(**kw: Any) -> Dict[str, Any]:
    return await rest_request("GET", "system/resource", **kw)


async def get_interfaces(**kw: Any) -> Dict[str, Any]:
    return await rest_request("GET", "interface", **kw)


async def get_ip_addresses(**kw: Any) -> Dict[str, Any]:
    return await rest_request("GET", "ip/address", **kw)


async def ping(host: str, count: int = 4, **kw: Any) -> Dict[str, Any]:
    """Run a ping from the router itself."""
    return await rest_request(
        "POST",
        "tool/ping",
        json_body={"address": host, "count": max(1, min(int(count), 20))},
        **kw,
    )


async def export_config(**kw: Any) -> Dict[str, Any]:
    """Export the full RouterOS configuration over SSH."""
    return await ssh_command("/export", timeout=60, **kw)


async def ssh_command(command: str, timeout: float = SSH_TIMEOUT, **conn_overrides: Any) -> Dict[str, Any]:
    """Run a free-form RouterOS CLI command over SSH."""
    blocked = check_ssh_policy(command)
    if blocked and command.strip() != "/export":
        return {"status": "error", "error": f"Perintah diblokir kebijakan keamanan ({blocked}).", "error_code": blocked}
    try:
        import asyncssh
    except ImportError:
        return {
            "status": "error",
            "error": "asyncssh is not installed. Run: pip install asyncssh",
            "error_code": "dependency_missing",
        }

    try:
        c = _conn(**conn_overrides)
    except MikrotikError as exc:
        return {"status": "error", "error": str(exc), "error_code": "connection_not_configured"}

    ssh_port = c["ssh_port"] or 22
    known_hosts = os.environ.get("MIKROTIK_SSH_KNOWN_HOSTS") or None
    if known_hosts is None:
        logger.warning("MIKROTIK_SSH_KNOWN_HOSTS belum diset; verifikasi host key SSH nonaktif")

    try:
        async with asyncssh.connect(
            c["host"],
            port=ssh_port,
            username=c["user"],
            password=c["password"],
            known_hosts=known_hosts,
            connect_timeout=timeout,
        ) as conn:
            result = await conn.run(command, check=False, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return {
            "status": "error",
            "error": creds.scrub(f"SSH command failed: {exc}"),
            "error_code": "ssh_error",
            "connection": {**_safe_conn(c), "ssh_port": ssh_port},
        }

    return {
        "status": "ok",
        "command": command,
        "stdout": (result.stdout or "").strip(),
        "stderr": (result.stderr or "").strip(),
        "exit_status": result.exit_status,
        "connection": {**_safe_conn(c), "ssh_port": ssh_port},
    }


def profiles_configured() -> Dict[str, bool]:
    """Report which router profiles have host+user+password configured."""
    return {
        "default": all(creds.resolve(k) for k in ("MIKROTIK_HOST", "MIKROTIK_USER", "MIKROTIK_PASSWORD")),
        "router2": all(creds.resolve(k) for k in ("MIKROTIK2_HOST", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD")),
    }
