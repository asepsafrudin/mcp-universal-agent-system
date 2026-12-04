"""Cakupan path MCP Office per-pengguna/per-unit (TASK-336 WP1).

Modul ini memisahkan *kebijakan* cakupan path dari *primitif* validasi
``servers.office.tools.path_guard``. Tiga invariant:

1. ``always_denied`` (``config/env``, ``storage/backups``, ``.git``, ``/root``,
   ``/etc``) **selalu** ditolak, bahkan saat mode log-only.
2. ``enforce=false`` adalah mode transisi: path di luar cakupan peran/unit
   dicatat sebagai ``office_path_scope_would_deny`` lalu tetap dilayani.
3. Tanpa konteks identitas (mis. runner stdio yang tidak membawa email), perilaku
   legacy dipertahankan agar tool yang sah tidak putus. Penegakan efektif hanya
   berlaku pada jalur HTTP yang memiliki ``X-User-Email`` terverifikasi.

Rollback instan tanpa deploy: ``OFFICE_PATH_SCOPE_ENFORCE=0``.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import logging
import os
import pathlib
import threading
from dataclasses import dataclass
from typing import Any, Iterator, Mapping
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
CONFIG_PATH: pathlib.Path = _REPO_ROOT / "config" / "office-path-scope.json"
ENFORCE_ENV_VAR = "OFFICE_PATH_SCOPE_ENFORCE"

# Batas luar yang sudah berlaku sebelum TASK-336 (perilaku legacy).
GLOBAL_BASE_PREFIXES: tuple[str, ...] = (
    f"{REPO_ROOT_STR}",
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA",
    "/mnt/c/Users/aseps/Downloads",
    "/mnt/c/Users/aseps/Documents",
    "/tmp",
)

ALWAYS_REJECT_PREFIXES: tuple[str, ...] = (
    "/etc", "/root", "/proc", "/sys", "/dev",
    "/boot", "/bin", "/sbin", "/usr/bin", "/usr/sbin",
)

# Tidak dapat dilonggarkan oleh berkas konfigurasi mana pun.
MANDATORY_DENIED: tuple[str, ...] = (
    f"{REPO_ROOT_STR}/config/env",
    f"{REPO_ROOT_STR}/storage/backups",
    f"{REPO_ROOT_STR}/.git",
    "/root",
    "/etc",
)

ROLE_ALL_UNITS: frozenset[str] = frozenset({"PIMPINAN_UNIT", "LOKET_ULA"})
ROLE_GLOBAL = "SUPERADMIN"

_config_lock = threading.Lock()
_config_cache: dict[str, Any] | None = None
_config_mtime: float | None = None
_empty_map_warned = False


@dataclass(frozen=True)
class CallerContext:
    """Konteks pemanggil minimal, tanpa PII (email hanya sebagai hash)."""

    unit_code: str = ""
    functional_role: str = ""
    email_hash: str = ""

    @classmethod
    def from_profile(cls, profile: Any) -> "CallerContext":
        """Bangun konteks dari ``UnifiedUserProfile`` tanpa menyimpan email mentah."""
        role = getattr(profile, "functional_role", "")
        return cls(
            unit_code=str(getattr(profile, "unit_code", "") or ""),
            functional_role=str(getattr(role, "value", role) or ""),
            email_hash=hash_email(getattr(profile, "email", None)),
        )


def hash_email(email: str | None) -> str:
    """Hash pseudonim email untuk korelasi log tanpa membocorkan PII."""
    clean = (email or "").strip().lower()
    if not clean:
        return ""
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


_caller_var: "contextvars.ContextVar[CallerContext | None]" = contextvars.ContextVar(
    "office_path_scope_caller", default=None
)


def current_caller() -> CallerContext | None:
    """Konteks pemanggil aktif pada task/thread saat ini."""
    return _caller_var.get()


def set_caller(ctx: CallerContext | None) -> contextvars.Token:
    """Set konteks pemanggil; kembalikan token untuk ``reset_caller``."""
    return _caller_var.set(ctx)


def reset_caller(token: contextvars.Token) -> None:
    """Pulihkan konteks sebelumnya (wajib dipanggil di ``finally``)."""
    _caller_var.reset(token)


@contextlib.contextmanager
def caller_context(ctx: CallerContext | None) -> Iterator[CallerContext | None]:
    """Konteks pemanggil berbasis ``with`` untuk pengujian dan pemakaian lokal."""
    token = _caller_var.set(ctx)
    try:
        yield ctx
    finally:
        _caller_var.reset(token)


def _norm_prefix(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    clean = value.strip()
    if not clean:
        return None
    path = pathlib.Path(clean)
    if not path.is_absolute():
        # TASK-349 Fase C: entri relatif pada config berarti relatif terhadap root repo.
        path = _REPO_ROOT / path
    return os.path.normpath(str(path))


def _prefix_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    result: list[str] = []
    for item in value:
        norm = _norm_prefix(item)
        if norm and norm != "/":
            result.append(norm)
    return result


def _fallback_config() -> dict[str, Any]:
    """Konfigurasi aman bila berkas tidak ada/rusak: log-only + rahasia tetap ditolak."""
    return {
        "version": 1,
        "enforce": False,
        "shared_prefixes": [],
        "always_denied": sorted(MANDATORY_DENIED),
        "roles": {},
        "units": {},
        "source": "fallback",
    }


def _normalize_config(raw: Mapping[str, Any]) -> dict[str, Any]:
    denied = set(MANDATORY_DENIED)
    denied.update(_prefix_list(raw.get("always_denied")))

    units: dict[str, list[str]] = {}
    raw_units = raw.get("units")
    if isinstance(raw_units, Mapping):
        for code, prefixes in raw_units.items():
            if isinstance(code, str) and code.strip():
                units[code.strip().upper()] = _prefix_list(prefixes)

    roles: dict[str, str] = {}
    raw_roles = raw.get("roles")
    if isinstance(raw_roles, Mapping):
        for role, scope in raw_roles.items():
            if isinstance(role, str) and isinstance(scope, str):
                roles[role.strip().upper()] = scope.strip()

    try:
        version = int(raw.get("version", 1) or 1)
    except (TypeError, ValueError):
        version = 1

    return {
        "version": version,
        "enforce": bool(raw.get("enforce", False)),
        "shared_prefixes": _prefix_list(raw.get("shared_prefixes")),
        "always_denied": sorted(denied),
        "roles": roles,
        "units": units,
        "source": "file",
    }


def clear_cache() -> None:
    """Kosongkan cache konfigurasi (dipakai pengujian dan reload operasional)."""
    global _config_cache, _config_mtime, _empty_map_warned
    with _config_lock:
        _config_cache = None
        _config_mtime = None
        _empty_map_warned = False


def load_config(*, force: bool = False) -> dict[str, Any]:
    """Muat ``config/office-path-scope.json`` dengan cache berbasis mtime."""
    global _config_cache, _config_mtime
    path = pathlib.Path(CONFIG_PATH)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return _fallback_config()

    with _config_lock:
        if not force and _config_cache is not None and _config_mtime == mtime:
            return _config_cache
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("office_path_scope_config_invalid err=%s", type(exc).__name__)
            raw = {}
        config = _normalize_config(raw if isinstance(raw, Mapping) else {})
        _config_cache = config
        _config_mtime = mtime
        return config


def _env_flag() -> bool:
    raw = os.environ.get(ENFORCE_ENV_VAR)
    return raw is not None and raw.strip().lower() in {"1", "true", "yes", "on"}


def _enforce_enabled(config: Mapping[str, Any]) -> bool:
    """Apakah penolakan nyata aktif; fail-safe bila peta unit masih kosong."""
    global _empty_map_warned
    requested = bool(config.get("enforce")) or _env_flag()
    if not config.get("units"):
        if requested and not _empty_map_warned:
            logger.warning("office_path_scope_enforce_ignored reason=peta_units_kosong")
            _empty_map_warned = True
        return False
    raw = os.environ.get(ENFORCE_ENV_VAR)
    if raw is None:
        return bool(config.get("enforce"))
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _within(path: str, prefix: str) -> bool:
    """Cek prefix secara utuh (mencegah ``MCP-evil`` lolos dari ``MCP``)."""
    return path == prefix or path.startswith(prefix + "/")


def _resolve(path_arg: str) -> tuple[str | None, str]:
    if not path_arg or not str(path_arg).strip():
        return None, "empty_path"
    stripped = str(path_arg).strip()
    if not stripped.startswith("/"):
        return None, "relative_path"
    try:
        resolved = os.path.normpath(str(pathlib.Path(stripped).resolve()))
    except (OSError, RuntimeError, ValueError):
        return None, "resolve_failed"
    if not resolved.startswith("/"):
        return None, "resolve_failed"
    return resolved, "ok"


def resolve_scope(
    config: Mapping[str, Any], ctx: CallerContext
) -> tuple[list[str], bool]:
    """Kembalikan (daftar prefix, akses_global) untuk konteks pemanggil."""
    role = (ctx.functional_role or "").strip().upper()
    unit = (ctx.unit_code or "").strip().upper()
    shared = list(config.get("shared_prefixes") or [])
    units: Mapping[str, list[str]] = config.get("units") or {}
    roles: Mapping[str, str] = config.get("roles") or {}

    override = roles.get(role, "")
    if "{" in override:
        override = override.replace("{unit_code}", unit).replace("{unit}", unit)

    if role == ROLE_GLOBAL or override == "*":
        return list(GLOBAL_BASE_PREFIXES), True
    if override == "unit:*" or (not override and role in ROLE_ALL_UNITS):
        all_units: list[str] = []
        for prefixes in units.values():
            all_units.extend(prefixes)
        return shared + all_units, False
    if override.startswith("unit:"):
        target = override.split(":", 1)[1].strip().upper()
        return shared + list(units.get(target, [])), False
    return shared + list(units.get(unit, [])), False


def _log_event(
    event: str, resolved: str, reason: str, caller: CallerContext | None
) -> None:
    """Catat keputusan cakupan tanpa PII dan tanpa path direktori penuh."""
    logger.warning(
        "%s path=%s reason=%s role=%s unit=%s",
        event,
        pathlib.Path(resolved).name,
        reason,
        (caller.functional_role if caller else "") or "-",
        (caller.unit_code if caller else "") or "-",
    )


def check(path_arg: str, ctx: CallerContext | None = None) -> tuple[bool, str]:
    """Validasi cakupan path → ``(diizinkan, alasan)``.

    Alasan tidak pernah memuat path penuh agar tidak membocorkan struktur
    direktori ke pemanggil.
    """
    resolved, reason = _resolve(path_arg)
    if resolved is None:
        return False, reason

    config = load_config()
    caller = ctx if ctx is not None else current_caller()

    for denied in config["always_denied"]:
        if _within(resolved, denied):
            _log_event("office_path_scope_denied", resolved, "always_denied", caller)
            return False, "always_denied"

    for bad in ALWAYS_REJECT_PREFIXES:
        if _within(resolved, bad):
            _log_event("office_path_scope_denied", resolved, "system_path", caller)
            return False, "system_path"

    if not any(_within(resolved, prefix) for prefix in GLOBAL_BASE_PREFIXES):
        _log_event(
            "office_path_scope_denied", resolved, "outside_allowed_prefixes", caller
        )
        return False, "outside_allowed_prefixes"

    if caller is None:
        return True, "legacy_no_context"

    prefixes, is_global = resolve_scope(config, caller)
    if is_global or any(_within(resolved, prefix) for prefix in prefixes):
        return True, "in_scope"

    if not _enforce_enabled(config):
        _log_event(
            "office_path_scope_would_deny", resolved, "outside_unit_scope", caller
        )
        return True, "would_deny"

    _log_event("office_path_scope_denied", resolved, "outside_unit_scope", caller)
    return False, "outside_unit_scope"

