"""Loader katalog kurasi domain *.go.id dan hasil probe observed untuk `satria-mcp`."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = REPO_ROOT / "config" / "go_id_source_catalog.json"
PROBE_PATH = REPO_ROOT / "storage" / "reports" / "go_id_probe_results.json"


@lru_cache(maxsize=1)
def load_go_id_catalog() -> dict[str, dict[str, Any]]:
    """Memuat katalog domain *.go.id dan menggabungkan tag observed jika tersedia."""
    sites_by_domain: dict[str, dict[str, Any]] = {}
    if CATALOG_PATH.is_file():
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        for entry in data.get("sites", []):
            domain = str(entry.get("domain", "")).strip().lower()
            if domain:
                sites_by_domain[domain] = dict(entry)

    if PROBE_PATH.is_file():
        probe = json.loads(PROBE_PATH.read_text(encoding="utf-8"))
        for item in probe.get("results", []):
            domain = str(item.get("domain", "")).strip().lower()
            if domain in sites_by_domain and item.get("observed_tags"):
                merged = sorted(
                    set(sites_by_domain[domain].get("tags", []))
                    | set(item.get("observed_tags", []))
                )
                sites_by_domain[domain]["tags"] = merged
                sites_by_domain[domain]["evidence_status"] = item.get(
                    "evidence_status", sites_by_domain[domain].get("evidence_status")
                )
    return sites_by_domain


def lookup_site_by_url(url: str) -> dict[str, Any] | None:
    """Mencari entri katalog yang cocok dengan host URL (termasuk subdomain)."""
    host = (urlparse(url).hostname or "").strip().lower()
    if not host:
        return None
    catalog = load_go_id_catalog()
    if host in catalog:
        return catalog[host]
    for domain, entry in catalog.items():
        if host.endswith(f".{domain}"):
            return entry
    return None


def is_tos_restricted(url: str) -> tuple[bool, str | None]:
    """True bila domain ditandai `ethics:tos-restricted` di katalog kurasi."""
    entry = lookup_site_by_url(url)
    if not entry:
        return False, None
    tags = entry.get("tags", [])
    if "ethics:tos-restricted" in tags:
        note = entry.get("note") or "Gunakan API atau kanal resmi yang diizinkan ToS."
        return True, str(note)
    return False, None


def suggest_sources(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Mengembalikan kandidat domain *.go.id terkurasi yang relevan dengan kueri."""
    tokens = [t for t in query.lower().split() if len(t) >= 3]
    if not tokens:
        return []
    matches: list[tuple[int, dict[str, Any]]] = []
    for entry in load_go_id_catalog().values():
        haystack = " ".join(
            [
                str(entry.get("domain", "")),
                str(entry.get("jenis", "")),
                str(entry.get("source_ref", "")),
                " ".join(entry.get("tags", [])),
            ]
        ).lower()
        score = sum(1 for tok in tokens if tok in haystack)
        if score > 0:
            matches.append(
                (
                    score,
                    {
                        "domain": entry["domain"],
                        "jenis": entry.get("jenis"),
                        "tags": entry.get("tags", []),
                        "evidence_status": entry.get("evidence_status"),
                    },
                )
            )
    matches.sort(key=lambda pair: (-pair[0], pair[1]["domain"]))
    return [item for _, item in matches[:limit]]
