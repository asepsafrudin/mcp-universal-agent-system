"""
submodules/hasanah/menu_policy.py
Kebijakan "menu-only" HasanahBot untuk chat Japri.

Hanya pesan yang cocok dengan perintah/menu terdaftar yang boleh dijawab;
teks bebas diabaikan (tidak diteruskan ke LLM). Grup tidak dibatasi secara
bawaan (scope=private) agar percakapan grup tetap berjalan sesuai kebijakan
HASANAH_GROUP_LLM_ENABLED.
"""

from __future__ import annotations

import os
import re
from typing import Optional

PESAN_MENU_TIDAK_TERSEDIA = (
    "⚠️ Layanan menu HasanahBot sedang tidak tersedia. "
    "Silakan coba lagi beberapa saat lagi."
)

_MENU_PATTERNS = (
    r"^!(menu|satpam|bantuan)$",
    r"^(menu|panduan)\s+satpam$",
    r"^!(tamu|patroli|mutasi|hadir|alpha)\s+\S.*$",
    r"^!(tahan|buka)\s+\S.*$",
    r"^!(?:hasanah\s+)?cron(?:\s+(?:list|status|test|pause|resume))?(?:\s+[a-z0-9_-]+)?$",
    r"^!(?:hasanah\s+)?pindah\s+ronda\s+\d{4}-\d{2}-\d{2}\s+ke\s+\d{4}-\d{2}-\d{2}\b.*$",
    r"^!(?:hasanah\s+)?izin\s+ronda\s+\d{4}-\d{2}-\d{2}\b.*$",
    r"^(?:!hasanah\s+)?(?:ronda\s+saya|giliran\s+ronda)$",
    r"^(?:!hasanah\s+)?(?:jadwal\s+ronda|ronda\s+malam\s+ini)$",
    r"^(setuju|tolak|jawab)\s+aud-[a-z0-9]{4,8}\b.*$",
    r"^klaim\s+[a-e]\d{1,2}\s+\S.*$",
    r"^berhenti$",
)

_MENU_REGEXES = tuple(
    re.compile(pattern, re.IGNORECASE | re.DOTALL) for pattern in _MENU_PATTERNS
)


def menu_only_enabled() -> bool:
    """True bila HASANAH_MENU_ONLY diaktifkan (default: nonaktif)."""
    return os.getenv("HASANAH_MENU_ONLY", "0").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def menu_only_applies(is_group: bool) -> bool:
    """True bila kebijakan menu-only berlaku untuk jenis chat ini."""
    if not menu_only_enabled():
        return False
    scope = os.getenv("HASANAH_MENU_ONLY_SCOPE", "private").strip().lower()
    if scope == "all":
        return True
    return not is_group


def is_menu_command(message: Optional[str]) -> bool:
    """True bila pesan persis cocok dengan salah satu perintah/menu terdaftar."""
    text = (message or "").strip()
    if not text:
        return False
    return any(regex.fullmatch(text) for regex in _MENU_REGEXES)
