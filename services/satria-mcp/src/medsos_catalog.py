"""Loader indeks akun resmi Instagram (`ig_official_accounts.json`) untuk `satria-mcp`.

Membaca berkas hasil discovery pasif di `storage/reports/medsos/ig_official_accounts.json`
secara aman (tanpa menyentuh Remote Chrome atau sesi login browser).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
IG_ACCOUNTS_PATH = REPO_ROOT / "storage" / "reports" / "medsos" / "ig_official_accounts.json"

_STOPWORDS = frozenset(
    {"di", "ke", "dari", "yang", "dan", "atau", "untuk", "resmi", "akun", "instagram", "ig"}
)

_cache_mtime_ns: int = -1
_cache_records: list[dict[str, Any]] = []


def load_ig_official_accounts(path: Path = IG_ACCOUNTS_PATH) -> list[dict[str, Any]]:
    """Muat daftar akun resmi Instagram dengan invalidasi otomatis berdasarkan mtime berkas."""
    global _cache_mtime_ns, _cache_records
    if not path.is_file():
        return []
    stat = path.stat()
    if path == IG_ACCOUNTS_PATH and stat.st_mtime_ns == _cache_mtime_ns:
        return _cache_records

    data = json.loads(path.read_text(encoding="utf-8"))
    records = [dict(r) for r in data.get("records", []) if isinstance(r, dict)]
    if path == IG_ACCOUNTS_PATH:
        _cache_mtime_ns = stat.st_mtime_ns
        _cache_records = records
    return records


def suggest_ig_accounts(
    query: str,
    *,
    limit: int = 5,
    tier: str | None = None,
    path: Path = IG_ACCOUNTS_PATH,
) -> list[dict[str, Any]]:
    """Cari kandidat akun resmi Instagram yang relevan dengan kueri riset."""
    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", query.lower())
        if len(t) >= 2 and t not in _STOPWORDS
    ]
    if not tokens:
        return []

    matches: list[tuple[int, dict[str, Any]]] = []
    for rec in load_ig_official_accounts(path=path):
        if tier and rec.get("tier") != tier:
            continue
        best = rec.get("best_match") or rec.get("verified_match")
        if not isinstance(best, dict) or not best.get("username"):
            continue

        haystack = " ".join(
            [
                str(rec.get("key", "")),
                str(rec.get("domain", "")),
                str(rec.get("label", "")),
                str(rec.get("query", "")),
                str(best.get("username", "")),
                str(best.get("display_name", "")),
                str(best.get("subtitle", "")),
            ]
        ).lower()

        matched = sum(1 for tok in tokens if tok in haystack)
        if matched == 0:
            continue

        score = matched * 3 + (2 if best.get("verified") else 0)
        matches.append(
            (
                score,
                {
                    "key": rec.get("key", ""),
                    "domain": rec.get("domain", ""),
                    "tier": rec.get("tier", ""),
                    "label": rec.get("label", ""),
                    "username": best["username"],
                    "verified": bool(best.get("verified")),
                    "profile_url": best.get("profile_url", ""),
                },
            )
        )

    matches.sort(key=lambda pair: (-pair[0], pair[1]["username"]))
    return [item for _, item in matches[:limit]]
