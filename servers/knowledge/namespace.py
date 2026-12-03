"""Namespace kanonik korpus knowledge index (Fase 1, 2026-12-03).

Sumber kebenaran mesin: ``config/knowledge-namespaces.json`` (Tier 1).
Doktrin: ``docs/04-operations/12-namespace-korpus-knowledge.md``.
Batas platform/domain/arsip mengikuti
``docs/09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md``.

Aturan:
- Namespace kanonik: ``puu:{domain}:{agent}``, ``ghs:{domain}:{agent}``,
  ``shared_{scope}`` (selaras ``servers/memory/namespace.py``).
- Namespace ``test_*`` hanya untuk probe/uji dan wajib dibersihkan setelah selesai.
- Namespace kanonik wajib terdaftar di manifest. Escape hatch darurat:
  ``KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT=1``.
- Bila namespace terdaftar, ``root`` indeksasi wajib berada di dalam root manifest
  (mencegah namespace sah dipakai mengindeks direktori lain).
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO_ROOT / "config" / "knowledge-namespaces.json"

# Selaras dengan regex kanonik MemForge (servers/memory/namespace.py).
_CANONICAL_RE = re.compile(
    r"^(?:puu|ghs):[a-z0-9][a-z0-9_\-]{0,38}:[a-z0-9][a-z0-9_\-]{0,38}$"
    r"|^shared_[a-z0-9][a-z0-9_\-]{0,38}$"
)
_TEST_RE = re.compile(r"^test_[a-z0-9][a-z0-9_\-]{0,38}$")
_CHARSET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,63}$")

FORBIDDEN_NAMESPACES: frozenset[str] = frozenset({"", "default", "public", "knowledge"})

_TRUTHY = {"1", "true", "yes", "on"}
_CACHE: Dict[str, Any] = {"mtime": None, "corpora": {}}


class NamespaceError(ValueError):
    """Kesalahan namespace dengan kode stabil untuk dipetakan ke respons MCP."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def normalize(project: Optional[str]) -> str:
    """Bersihkan spasi pada nama project/namespace."""
    return (project or "").strip()


def _load(force: bool = False) -> Dict[str, Dict[str, Any]]:
    """Muat manifest namespace (di-cache berdasarkan mtime)."""
    try:
        mtime = REGISTRY_PATH.stat().st_mtime
    except OSError:
        _CACHE["mtime"] = None
        _CACHE["corpora"] = {}
        return {}

    if not force and _CACHE["mtime"] == mtime:
        return _CACHE["corpora"]

    try:
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        _CACHE["mtime"] = mtime
        _CACHE["corpora"] = {}
        return {}

    corpora = {
        str(item["namespace"]): item
        for item in data.get("corpora", [])
        if isinstance(item, dict) and item.get("namespace")
    }
    _CACHE["mtime"] = mtime
    _CACHE["corpora"] = corpora
    return corpora


def registry(force: bool = False) -> Dict[str, Dict[str, Any]]:
    """Seluruh korpora terdaftar (namespace -> entri manifest)."""
    return _load(force)


def entry(project: Optional[str]) -> Optional[Dict[str, Any]]:
    """Entri manifest untuk satu namespace (``None`` bila tidak terdaftar)."""
    return _load().get(normalize(project))


def is_test(project: Optional[str]) -> bool:
    """True bila namespace khusus uji/probe (``test_*``)."""
    return bool(_TEST_RE.match(normalize(project)))


def is_canonical(project: Optional[str]) -> bool:
    """True bila namespace mengikuti grammar kanonik (belum tentu terdaftar)."""
    return bool(_CANONICAL_RE.match(normalize(project)))


def is_registered(project: Optional[str]) -> bool:
    """True bila namespace terdaftar di manifest."""
    return entry(project) is not None


def _allow_unregistered() -> bool:
    return os.getenv("KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT", "0").strip().lower() in _TRUTHY


def validate_project(project: Optional[str]) -> str:
    """Validasi namespace untuk operasi tulis (index/reindex).

    Raise :class:`NamespaceError` dengan kode ``INVALID_PROJECT`` atau
    ``UNREGISTERED_PROJECT``.
    """
    clean = normalize(project)
    if clean.lower() in FORBIDDEN_NAMESPACES or not _CHARSET_RE.match(clean):
        raise NamespaceError(
            "INVALID_PROJECT",
            "Nama project tidak valid (gunakan [A-Za-z0-9._:-], maks 64 karakter)",
        )
    if is_test(clean) or is_registered(clean):
        return clean
    if not is_canonical(clean):
        raise NamespaceError(
            "INVALID_PROJECT",
            f"Namespace '{clean}' bukan konvensi resmi (puu:*, ghs:*, shared_*, test_*)",
        )
    if _allow_unregistered():
        return clean
    raise NamespaceError(
        "UNREGISTERED_PROJECT",
        f"Namespace '{clean}' belum terdaftar di config/knowledge-namespaces.json",
    )


def registered_root(project: Optional[str]) -> Optional[Path]:
    """Root absolut dari manifest, atau ``None`` bila namespace tak terdaftar."""
    item = entry(project)
    if not item or not item.get("root"):
        return None
    return (REPO_ROOT / str(item["root"])).resolve()


def validate_root(project: Optional[str], resolved: Path) -> Optional[str]:
    """Pastikan ``resolved`` berada di dalam root manifest.

    Kembalikan kode ``ROOT_OUTSIDE_NAMESPACE`` bila melanggar, selain itu ``None``.
    Namespace ``test_*``/tak terdaftar tidak dibatasi di sini (sandbox tetap
    ditegakkan oleh ``security_primitives.resolve_safe_path``).
    """
    base = registered_root(project)
    if base is None:
        return None
    try:
        inside = resolved == base or resolved.is_relative_to(base)
    except (OSError, ValueError):
        inside = False
    return None if inside else "ROOT_OUTSIDE_NAMESPACE"
