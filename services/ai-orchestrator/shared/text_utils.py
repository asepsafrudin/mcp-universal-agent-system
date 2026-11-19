"""
Utilitas Teks, Sanitasi PII, Heuristik Sapaan, dan Token Manager Bersama.
"""

import os
import re
import sys

try:
    _mcp_unified = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../core/mcp-unified"))
    if _mcp_unified not in sys.path:
        sys.path.append(_mcp_unified)
    from memory.token_manager import token_manager
except Exception:
    class _FallbackTM:
        def count_tokens(self, text):
            return max(1, len(text or "") // 4)

    token_manager = _FallbackTM()


def _truncate_prompt(text: str, max_chars: int = 15000) -> str:
    """Memotong teks/prompt yang terlalu panjang agar aman dari token limit LLM."""
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n[...truncated...]"


def _sanitize_message(text: str) -> str:
    """Mask email addresses and phone numbers in the given text."""
    if not text:
        return text
    email_pattern = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
    text = email_pattern.sub("***@***.***", text)
    phone_pattern = re.compile(r"\b\d{2,4}[-\.\s]?\d{2,4}[-\.\s]?\d{2,4}\b")
    text = phone_pattern.sub("***-***-****", text)
    return text


def is_simple_greeting(text: str) -> bool:
    """Heuristik 105-D: Pesan pendek (<= 5 kata) yang bukan query kompleks."""
    if not text or not isinstance(text, str):
        return False
    normalized = text.strip().lower()
    if not normalized:
        return True

    words = normalized.split()
    greeting_phrases = {
        "hai", "halo", "hi", "pagi", "siang", "malam", "assalamualaikum",
        "assalamu'alaikum", "selamat pagi", "selamat siang", "selamat malam",
        "terima kasih", "makasih", "ok", "oke", "mantap", "sip", "baik",
    }

    if normalized in greeting_phrases:
        return True

    if len(normalized) <= 4 and all(not ch.isalnum() for ch in normalized):
        return True

    if len(words) <= 5:
        complex_indicators = [
            "jam", "hari", "tanggal", "sekarang", "waktu", "date", "time",
            "status", "backend", "cek", "cari", "buat", "update", "hapus", "sync",
            "apa", "siapa", "bagaimana", "dimana", "kapan", "kenapa", "mengapa",
            "uu", "pasal", "perda", "aturan", "kontak", "memori", "ltm", "ingest",
            "ronda", "iuran", "kas", "tamu", "patroli", "mutasi", "warga", "pengumuman",
            "agent", "specialist", "jalankan", "tampilkan", "daftar",
        ]
        if not any(ci in normalized for ci in complex_indicators):
            return True

    return False


def is_greeting(text: str) -> bool:
    if not text:
        return False
    t = text.strip().lower()
    return t in ["halo", "hi", "hello", "p", "test", "tes", "ping", "oy", "oi", "halo!", "hi!"]
