"""
Suggestion Chips (Next-Turn Suggestions) untuk Web Studio Canvas.

Menyediakan:
- instruksi prompt agar MAF menutup jawaban dengan blok <suggestions>[...]</suggestions>,
- parser tangguh yang memisahkan blok tersebut dari teks tampilan,
- fallback statis per track (A = Perancang, B = Analis) bila model tidak patuh.
"""

from __future__ import annotations

import json
import os
import re
from typing import Optional

MAX_SUGGESTIONS = 3
MAX_CHIP_LEN = 80

SUGGESTIONS_INSTRUCTION = (
    "\n\n[INSTRUKSI FORMAT — jangan disebut ke pengguna] Setelah jawaban selesai, "
    "tambahkan tepat satu blok di baris terakhir: "
    '<suggestions>["pertanyaan lanjutan 1","pertanyaan lanjutan 2","pertanyaan lanjutan 3"]</suggestions> '
    "berisi 2-3 pertanyaan/instruksi lanjutan singkat (maks 80 karakter) yang logis "
    "dari sudut pandang pengguna."
)

_BLOCK_RE = re.compile(r"<suggestions>(.*?)</suggestions>", re.DOTALL | re.IGNORECASE)
_OPEN_TAIL_RE = re.compile(r"<suggestions>.*\Z", re.DOTALL | re.IGNORECASE)

_FALLBACKS = {
    "A": [
        "Harmonisasikan dengan peraturan sektor terkait",
        "Periksa kesesuaian dengan asas AUPB",
        "Rapikan rumusan pasal sesuai teknik penyusunan PUU",
    ],
    "B": [
        "Cari rujukan UU sektor yang relevan",
        "Identifikasi potensi disharmoni norma",
        "Buat ringkasan eksekutif telaah ini",
    ],
}


def studio_suggestions_enabled() -> bool:
    return os.environ.get("SATRIA_STUDIO_SUGGESTIONS", "1").strip() not in {"0", "false", "off"}


def _clean(items: list) -> list[str]:
    out: list[str] = []
    for it in items:
        if not isinstance(it, str):
            continue
        s = " ".join(it.split()).strip()
        if not s:
            continue
        if len(s) > MAX_CHIP_LEN:
            s = s[: MAX_CHIP_LEN - 1].rstrip() + "…"
        if s not in out:
            out.append(s)
        if len(out) >= MAX_SUGGESTIONS:
            break
    return out


def extract_suggestions(text: str) -> tuple[str, list[str]]:
    """Kembalikan (teks_bersih, daftar_saran). Tidak pernah melempar exception."""
    if not text:
        return "", []
    suggestions: list[str] = []
    match = _BLOCK_RE.search(text)
    if match:
        try:
            parsed = json.loads(match.group(1).strip())
            if isinstance(parsed, list):
                suggestions = _clean(parsed)
        except (ValueError, TypeError):
            suggestions = []
    clean = _BLOCK_RE.sub("", text)
    clean = _OPEN_TAIL_RE.sub("", clean)  # blok terpotong/tidak tertutup
    return clean.rstrip(), suggestions


def fallback_suggestions(track: Optional[str]) -> list[str]:
    key = (track or "").strip().upper()[:1]
    return list(_FALLBACKS.get(key, _FALLBACKS["B"]))

