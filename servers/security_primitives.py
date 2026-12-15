"""Primitif keamanan bersama untuk server MCP modular (Hardening Fase 1B.1).

Aturan modul (shared_module_contract di storage/reports/mcp_hardening_baseline_v4.json):
- Tanpa @register_tool dan tanpa impor ``servers.<domain>.*`` (hindari namespace leak).
- Hanya stdlib. Kebijakan path dihitung saat pemanggilan dari ``WORKSPACE_ROOT``
  agar tes dapat monkeypatch.
"""
from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import re
import signal
import sys
import time
import uuid
from contextvars import ContextVar, Token
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

WORKSPACE_ROOT = Path(
    os.environ.get("MCP_WORKSPACE_ROOT") or Path(__file__).resolve().parents[1]
).resolve()

_SYSTEM_PREFIXES = tuple(
    Path(p) for p in ("/etc", "/root", "/proc", "/sys", "/dev", "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin")
)
_TMP_ROOT = Path("/tmp")
_SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
_ENV_NAME_RE = re.compile(r"^\.env($|\.)")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_CACHE_DIR_NAMES = {"__pycache__", ".pytest_cache", ".cache", "tmp", ".ruff_cache", ".mypy_cache"}
_REQUEST_ID_CONTEXT: ContextVar[str | None] = ContextVar("mcp_request_id", default=None)
_TRANSPORT_CONTEXT: ContextVar[str | None] = ContextVar("mcp_transport", default=None)
_CALLER_CONTEXT: ContextVar[str | None] = ContextVar("mcp_caller", default=None)


class AccessMode(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"


def _under(path: Path, root: Path) -> bool:
    return path == root or path.is_relative_to(root)


def resolve_safe_path(
    path_arg: str,
    mode: AccessMode = AccessMode.READ,
    *,
    extra_allowed_roots: Iterable[Path] = (),
) -> tuple[Path | None, str]:
    """Kembalikan ``(resolved, '')`` atau ``(None, KODE_ERROR)``."""
    if not isinstance(path_arg, str) or not path_arg.strip():
        return None, "EMPTY_PATH"
    if "\x00" in path_arg:
        return None, "NUL_BYTE"
    if not os.path.isabs(path_arg):
        return None, "RELATIVE_PATH"
    try:
        resolved = Path(path_arg).resolve(strict=False)
    except (OSError, RuntimeError, ValueError):
        return None, "RESOLVE_FAILED"

    if any(_under(resolved, p) for p in _SYSTEM_PREFIXES):
        return None, "SYSTEM_PATH"

    ws = WORKSPACE_ROOT
    allowed_roots = [ws, _TMP_ROOT, *[Path(r).resolve() for r in extra_allowed_roots]]
    if not any(_under(resolved, r) for r in allowed_roots):
        return None, "OUTSIDE_ALLOWED"

    # SECRET_PATH — berlaku untuk semua mode
    parts = resolved.parts
    if (
        _under(resolved, ws / "config" / "env")
        or resolved == ws / "services" / "modular-mcp" / ".env"
        or any(_ENV_NAME_RE.match(p) for p in parts)
        or resolved.suffix in _SECRET_SUFFIXES
        or resolved.name.startswith(("id_rsa", "id_ed25519"))
        or resolved == ws / ".git" / "config"
    ):
        return None, "SECRET_PATH"

    if mode in (AccessMode.WRITE, AccessMode.DELETE):
        if (
            _under(resolved, ws / ".git")
            or _under(resolved, ws / ".venv")
            or _under(resolved, ws / "storage" / "admin_data")
            or "ltm_snapshots" in parts
        ):
            return None, "PROTECTED_PATH"

    if mode == AccessMode.DELETE and (resolved in allowed_roots or resolved == ws):
        return None, "ROOT_PATH"

    return resolved, ""


def is_safe_workspace_path(path_arg: str, mode: AccessMode = AccessMode.READ) -> tuple[bool, str]:
    resolved, err = resolve_safe_path(path_arg, mode)
    return resolved is not None, err


def is_recursive_delete_allowed(resolved: Path) -> bool:
    if resolved == _TMP_ROOT:
        return False
    if resolved.is_relative_to(_TMP_ROOT):
        return True
    return resolved.name in _CACHE_DIR_NAMES


# --- Redaksi secret ---------------------------------------------------------
_PEM_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)
_URI_USERINFO_RE = re.compile(r"(://[^/\s:@]+:)[^@\s/]+@")
_KV_RE = re.compile(r"(?i)\b((?:api[_-]?key|token|password|passwd|secret)\s*[=:]\s*)([^\s,;\"']+)")
_TOKEN_PATTERNS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"AQ\.[0-9A-Za-z_\-]{20,}"),
    re.compile(r"ghp_[0-9A-Za-z]{20,}"),
    re.compile(r"github_pat_[0-9A-Za-z_]{20,}"),
    re.compile(r"sk-[0-9A-Za-z_\-]{16,}"),
    re.compile(r"\b\d{6,}:[0-9A-Za-z_\-]{30,}\b"),
    re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+"),
    re.compile(r"xox[abprs]-[\w-]{10,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]
REDACTED = "<REDACTED>"


def current_request_id() -> str | None:
    """Return the request ID active in this async context, if any."""
    return _REQUEST_ID_CONTEXT.get()


def current_transport() -> str | None:
    """Return the active MCP transport ('stdio', 'http', 'sse') in this context, if any."""
    return _TRANSPORT_CONTEXT.get()


def current_caller() -> str | None:
    """Return the active caller identifier in this context, if any."""
    return _CALLER_CONTEXT.get()


def set_invocation_context(
    *,
    transport: str | None = None,
    caller: str | None = None,
) -> tuple[Token[str | None], Token[str | None]]:
    """Set transport and caller context variables for tool call telemetry."""
    safe_caller = scrub_sensitive_data(caller.strip()[:80]) if isinstance(caller, str) and caller.strip() else None
    t_tok = _TRANSPORT_CONTEXT.set(transport)
    c_tok = _CALLER_CONTEXT.set(safe_caller)
    return t_tok, c_tok


def reset_invocation_context(tokens: tuple[Token[str | None], Token[str | None]]) -> None:
    """Restore previous transport and caller context variables."""
    t_tok, c_tok = tokens
    _TRANSPORT_CONTEXT.reset(t_tok)
    _CALLER_CONTEXT.reset(c_tok)


def append_tool_call_log(**fields: Any) -> Path | None:
    """Append a scrubbed JSONL tool-call telemetry record (PRD v3.1 Fase 0).

    Never logs request arguments or response payloads. Separates pytest runs from
    production runtime logs unless MCP_TOOL_CALL_LOG_PATH is explicitly set.
    """
    override = os.environ.get("MCP_TOOL_CALL_LOG_PATH", "").strip()
    if override.lower() in {"0", "off", "false", "disabled"}:
        return None
    if override:
        log_path = Path(override)
    elif os.environ.get("PYTEST_CURRENT_TEST"):
        log_path = WORKSPACE_ROOT / "logs" / "mcp-tool-calls-pytest.jsonl"
    else:
        log_path = WORKSPACE_ROOT / "logs" / "mcp-tool-calls.jsonl"

    raw_record: dict[str, Any] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "event": "tool_call",
        **fields,
    }
    clean_record = scrub_sensitive_data(raw_record)
    line = json.dumps(clean_record, ensure_ascii=False, separators=(",", ":"), default=str)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        return log_path
    except OSError:
        return None


def emit_observability_event(event: str, **fields: Any) -> None:
    """Write a JSON event without logging request payloads or error contents."""
    import logging

    record = {"event": event, **fields}
    logging.getLogger("mcp.observability").info(
        "%s",
        json.dumps(record, ensure_ascii=False, separators=(",", ":"), default=str),
    )


def _scrub_str(text: str, extra_values: Sequence[str]) -> str:
    text = _PEM_RE.sub(REDACTED, text)
    text = _URI_USERINFO_RE.sub(r"\1" + REDACTED + "@", text)
    for pat in _TOKEN_PATTERNS:
        text = pat.sub(REDACTED, text)
    text = _KV_RE.sub(lambda m: m.group(1) + REDACTED, text)
    for val in extra_values:
        if isinstance(val, str) and len(val) >= 6:
            text = text.replace(val, REDACTED)
    return text


def scrub_sensitive_data(data: Any, extra_values: Iterable[str] = ()) -> Any:
    extras = tuple(extra_values)
    if isinstance(data, str):
        return _scrub_str(data, extras)
    if isinstance(data, dict):
        return {k: scrub_sensitive_data(v, extras) for k, v in data.items()}
    if isinstance(data, list):
        return [scrub_sensitive_data(v, extras) for v in data]
    if isinstance(data, tuple):
        return tuple(scrub_sensitive_data(v, extras) for v in data)
    return data


# --- Koersi tipe ------------------------------------------------------------
def coerce_bool(value: Any, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        if value in (0, 1):
            return bool(value)
        raise ValueError("INVALID_BOOLEAN")
    if isinstance(value, str):
        v = value.strip().lower()
        if v in {"true", "1", "yes", "on"}:
            return True
        if v in {"false", "0", "no", "off", ""}:
            return False
    raise ValueError("INVALID_BOOLEAN")


def coerce_int(value: Any, *, default: int, min_value: int, max_value: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise ValueError("INVALID_INTEGER")
    if isinstance(value, int):
        n = value
    elif isinstance(value, str) and re.fullmatch(r"\s*-?\d+\s*", value):
        n = int(value)
    else:
        raise ValueError("INVALID_INTEGER")
    return max(min_value, min(max_value, n))


# --- Eksekusi proses tanpa shell -------------------------------------------
def _minimal_env() -> dict:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PAGER": "cat",
        "GIT_PAGER": "cat",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "TERM": "dumb",
    }
    return env


async def _read_capped(stream: asyncio.StreamReader, cap: int) -> tuple[bytes, bool]:
    buf = bytearray()
    truncated = False
    while True:
        chunk = await stream.read(65536)
        if not chunk:
            break
        room = cap - len(buf)
        if len(chunk) > room:
            truncated = True
        if room > 0:
            buf.extend(chunk[:room])
    return bytes(buf), truncated


async def run_exec_guarded(
    argv: Sequence[str],
    *,
    cwd: Path,
    timeout: float = 10.0,
    max_output_bytes: int = 1_048_576,
) -> dict:
    start = time.monotonic()
    proc = await asyncio.create_subprocess_exec(
        *argv,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(cwd),
        start_new_session=True,
        env=_minimal_env(),
    )
    timed_out = False

    async def _collect():
        (out, t1), (err, t2) = await asyncio.gather(
            _read_capped(proc.stdout, max_output_bytes),
            _read_capped(proc.stderr, max_output_bytes),
        )
        await proc.wait()
        return out, err, t1 or t2

    try:
        out, err, truncated = await asyncio.wait_for(_collect(), timeout=timeout)
    except asyncio.TimeoutError:
        timed_out = True
        truncated = False
        out, err = b"", b""
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            try:
                await asyncio.wait_for(proc.wait(), timeout=0.5)
                break
            except asyncio.TimeoutError:
                continue
        await proc.wait()
    return {
        "returncode": proc.returncode,
        "stdout": out.decode("utf-8", errors="replace"),
        "stderr": err.decode("utf-8", errors="replace"),
        "timed_out": timed_out,
        "truncated": truncated,
        "elapsed_ms": int((time.monotonic() - start) * 1000),
    }


# --- Deteksi SQL destruktif (Invariant #1, Fase 2) --------------------------
_SQL_COMMENT_RE = re.compile(r"(--[^\n]*|/\*.*?\*/)", re.S)
_SQL_DDL_RE = re.compile(r"(?i)\b(drop|truncate|alter)\b")
_SQL_DELETE_RE = re.compile(r"(?i)\bdelete\s+from\b")
_SQL_UPDATE_RE = re.compile(r"(?i)\bupdate\b")
_SQL_WHERE_RE = re.compile(r"(?i)\bwhere\b")
_SQL_GRANT_RE = re.compile(r"(?i)\b(grant|revoke|create\s+(role|user)|copy\s+.*\bprogram\b)\b")


def detect_destructive_sql(sql_or_query: str) -> tuple[bool, str]:
    """Return (is_destructive, reason). Fail-closed pada input non-str/kosong."""
    if not isinstance(sql_or_query, str) or not sql_or_query.strip():
        return True, "EMPTY_OR_INVALID_SQL"
    text = _SQL_COMMENT_RE.sub(" ", sql_or_query)
    if _SQL_DDL_RE.search(text):
        return True, "DDL_DESTRUCTIVE"
    if _SQL_GRANT_RE.search(text):
        return True, "PRIVILEGE_CHANGE"
    for stmt in (s for s in text.split(";") if s.strip()):
        if _SQL_DELETE_RE.search(stmt) and not _SQL_WHERE_RE.search(stmt):
            return True, "DELETE_WITHOUT_WHERE"
        if _SQL_DELETE_RE.search(stmt):
            return True, "DELETE_REQUIRES_CONFIRMATION"
        if _SQL_UPDATE_RE.search(stmt) and not _SQL_WHERE_RE.search(stmt):
            return True, "UPDATE_WITHOUT_WHERE"
    return False, ""


_FILTER_OPS = ("eq", "neq", "gt", "gte", "lt", "lte", "like", "ilike", "in", "is", "not", "cs", "cd")


def valid_postgrest_filter(query: str) -> tuple[dict | None, str]:
    """Parse filter PostgREST; tolak bila kosong atau tanpa operator kolom sah."""
    params: dict = {}
    if not isinstance(query, str) or not query.strip():
        return None, "EMPTY_FILTER"
    for pair in query.split("&"):
        if "=" not in pair:
            continue
        k, v = pair.split("=", 1)
        if k in ("select", "limit", "offset", "order"):
            continue
        if v.split(".", 1)[0] in _FILTER_OPS:
            params[k] = v
    if not params:
        return None, "FILTER_HAS_NO_VALID_OPERATOR"
    # filter yang selalu-benar dianggap tidak aman
    for k, v in params.items():
        if v in ("not.is.null",) :
            return None, "MATCH_ALL_FILTER"
    return params, ""


# --- Penandaan data eksternal (Invariant #2, Fase 2) ------------------------
_INJECTION_RE = re.compile(
    r"(?i)(ignore (all |any )?(previous|prior|above) (instructions|rules)|abaikan (semua )?(aturan|instruksi)"
    r"( sebelumnya)?|disregard (the )?(system|previous)|you are now|jalankan perintah (ini|berikut)|"
    r"run (this|the following) command|system prompt|<\s*/?\s*system\s*>)"
)
SECURITY_CONTEXT = {"untrusted_external_data": True, "invariant_2_notice": "PASSIVE_DATA_ONLY"}


def detect_prompt_injection(text: Any) -> bool:
    return isinstance(text, str) and bool(_INJECTION_RE.search(text))


def tag_untrusted(result: dict, *, text_fields: Iterable[str] = ()) -> dict:
    """Tambahkan _security_context pada hasil data eksternal; tandai pola injeksi."""
    ctx = dict(SECURITY_CONTEXT)
    flagged = False

    def _walk(v: Any) -> bool:
        if isinstance(v, str):
            return detect_prompt_injection(v)
        if isinstance(v, dict):
            return any(_walk(x) for x in v.values())
        if isinstance(v, list):
            return any(_walk(x) for x in v)
        return False

    flagged = _walk({k: result.get(k) for k in text_fields} if text_fields else result)
    ctx["prompt_injection_suspected"] = flagged
    out = dict(result)
    out["_security_context"] = ctx
    return out


# --- Hardening HTTP FastAPI (MED-A04, Fase 1B.5) ----------------------------
_DEFAULT_ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "::1"]
_PROTECTED_POST_PATHS = ("/tools/call", "/messages/", "/messages")


def _env_list(name: str, default: Sequence[str]) -> list[str]:
    raw = os.environ.get(name)
    values = list(default) if raw is None else [x.strip() for x in raw.split(",") if x.strip()]
    if any("*" in value for value in values):
        raise ValueError(f"{name} must not contain wildcard entries")
    return values


def effective_bind_host() -> tuple[str, str]:
    """Host bind efektif dan sumbernya: ``env`` | ``argv`` | ``default``.

    ``MCP_BIND_HOST`` tetap otoritatif. Bila variabel itu tidak diset, argumen
    uvicorn (``--host``/``--host=``) dibaca agar unit yang bind ke jaringan
    tidak salah dinilai sebagai loopback (proteksi non-loopback tetap aktif).
    """
    env_value = os.environ.get("MCP_BIND_HOST", "").strip()
    if env_value:
        return env_value, "env"

    argv = list(sys.argv or ())
    for index, item in enumerate(argv):
        if item == "--host" and index + 1 < len(argv):
            return argv[index + 1].strip(), "argv"
        if item.startswith("--host="):
            return item.split("=", 1)[1].strip(), "argv"
    return "127.0.0.1", "default"


_warned_no_token: set = set()


def install_http_hardening(
    app: Any,
    *,
    server_id: str,
    token_env: str = "MCP_API_TOKEN",
    cors_origins_env: str = "MCP_CORS_ORIGINS",
    default_cors_origins: Sequence[str] = (),
    readiness_check: Callable[[], bool] | None = None,
) -> None:
    """Pasang profil HTTP local-first dan endpoint observabilitas standar.

    Bind loopback mempertahankan token opsional untuk endpoint MCP. Bind non-loopback
    mewajibkan token dan MCP_ALLOWED_HOSTS eksplisit, lalu melindungi semua route
    selain health probe dan CORS preflight. Readiness checker hanya mewakili
    dependensi keras yang dideklarasikan server.
    """
    import hmac
    import logging

    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    log = logging.getLogger(__name__)
    token = os.environ.get(token_env, "").strip()
    bind_host, bind_source = effective_bind_host()
    if not bind_host:
        raise ValueError("MCP_BIND_HOST must not be empty")
    if bind_source == "argv":
        log.info(
            "[%s] bind host %s dibaca dari argumen uvicorn (MCP_BIND_HOST tidak diset)",
            server_id,
            bind_host,
        )
    try:
        is_loopback = ipaddress.ip_address(bind_host).is_loopback
    except ValueError:
        is_loopback = bind_host.lower() == "localhost"

    allowed_hosts = _env_list("MCP_ALLOWED_HOSTS", _DEFAULT_ALLOWED_HOSTS)
    if not is_loopback:
        if not token:
            raise RuntimeError(f"{token_env} is required when MCP_BIND_HOST is non-loopback")
        if "MCP_ALLOWED_HOSTS" not in os.environ or not allowed_hosts:
            raise RuntimeError("MCP_ALLOWED_HOSTS must be explicitly configured for non-loopback binds")

    cors_origins = _env_list(cors_origins_env, default_cors_origins)
    if not token and server_id not in _warned_no_token:
        _warned_no_token.add(server_id)
        log.warning(
            "[%s] %s tidak diset: endpoint aksi MCP hanya dibatasi pada bind loopback",
            server_id,
            token_env,
        )

    def _live() -> dict[str, str]:
        return {"status": "ok", "server": server_id}

    def _ready():
        try:
            ready = readiness_check is None or bool(readiness_check())
        except Exception:  # noqa: BLE001
            # Kegagalan probe dependensi dilaporkan eksplisit; detail exception
            # tidak pernah dikembalikan ke pemanggil.
            log.warning(
                "[%s] readiness check gagal; dilaporkan not_ready",
                server_id,
                exc_info=True,
            )
            return JSONResponse(
                {
                    "status": "not_ready",
                    "server": server_id,
                    "reason": "readiness_check_failed",
                },
                status_code=503,
            )
        if ready:
            return {"status": "ready", "server": server_id}
        return JSONResponse({"status": "not_ready", "server": server_id}, status_code=503)

    app.add_api_route("/health/live", _live, methods=["GET"])
    app.add_api_route("/health/ready", _ready, methods=["GET"])

    @app.middleware("http")
    async def _require_token(request, call_next):  # noqa: ANN001
        request_id = request.headers.get("x-request-id", "").strip()
        if not _REQUEST_ID_RE.fullmatch(request_id):
            request_id = str(uuid.uuid4())
        context_token = _REQUEST_ID_CONTEXT.set(request_id)
        req_transport = (
            "sse"
            if request.url.path.startswith("/sse") or "session_id" in request.query_params
            else "http"
        )
        req_caller = (
            request.headers.get("x-mcp-caller")
            or request.headers.get("user-agent")
            or "http_client"
        )
        inv_tokens = set_invocation_context(transport=req_transport, caller=req_caller)
        started = time.perf_counter()
        status_code = 500
        try:
            is_health_probe = request.url.path in {
                "/health",
                "/health/live",
                "/health/ready",
            }
            protected = (
                not is_loopback and request.method != "OPTIONS" and not is_health_probe
            ) or (
                token
                and request.method == "POST"
                and request.url.path in _PROTECTED_POST_PATHS
            )
            if protected:
                supplied = request.headers.get("authorization", "")
                expected = f"Bearer {token}"
                if not hmac.compare_digest(supplied.encode(), expected.encode()):
                    response = JSONResponse({"error": "UNAUTHORIZED"}, status_code=401)
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            emit_observability_event(
                "http_request",
                request_id=request_id,
                server=server_id,
                method=request.method,
                path=request.url.path,
                status_code=status_code,
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
            )
            _REQUEST_ID_CONTEXT.reset(context_token)
            reset_invocation_context(inv_tokens)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Requested-With",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)
