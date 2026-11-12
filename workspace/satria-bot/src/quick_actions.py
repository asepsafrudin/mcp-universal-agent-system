"""
Quick Actions (menu aksi cepat) untuk balasan Satria di WhatsApp.

Baileys buttonsMessage/listMessage tidak andal di akun non-Business, sehingga aksi cepat
dirender sebagai menu teks bernomor (+ opsional Poll native). Pilihan didaftarkan sebagai
PendingChoiceState "strict" di WhatsAppDecisionGuard: hanya angka persis atau label persis
yang dianggap pilihan, jadi pesan biasa pengguna tidak pernah terbajak.

Env:
  SATRIA_WA_QUICK_ACTIONS=1        (default aktif; 0/false/off untuk menonaktifkan)
  SATRIA_WA_QUICK_ACTIONS_POLL=0   (default mati; 1 untuk kirim Poll tambahan)
"""

from __future__ import annotations

import os
from typing import Any

MIN_REPLY_CHARS = 200
QUICK_ACTION_TTL_SEC = 600.0

STUDIO_SERVER = "studio_link"

_NOTA_DINAS = {
    "server": "document",
    "label": "Buat Nota Dinas",
    "action_prompt": (
        "Berdasarkan telaah/jawaban Anda sebelumnya dalam percakapan ini, susun draf Nota Dinas "
        "sesuai tata naskah dinas Kemendagri (Yth., Dari, Hal, Tanggal, uraian, saran tindak)."
    ),
    "keywords": [],
    "probability_percent": 100.0,
}
_AUPB = {
    "server": "document",
    "label": "Cek Asas AUPB",
    "action_prompt": (
        "Berdasarkan telaah/jawaban Anda sebelumnya dalam percakapan ini, periksa kesesuaiannya "
        "dengan Asas-Asas Umum Pemerintahan yang Baik (AUPB) per asas, beri catatan dan rekomendasi."
    ),
    "keywords": [],
    "probability_percent": 100.0,
}


def quick_actions_enabled() -> bool:
    return os.environ.get("SATRIA_WA_QUICK_ACTIONS", "1").strip().lower() not in {"0", "false", "off"}


def quick_actions_poll_enabled() -> bool:
    return os.environ.get("SATRIA_WA_QUICK_ACTIONS_POLL", "0").strip().lower() in {"1", "true", "on"}


def should_offer_quick_actions(raw_text: str, is_error: bool, has_pending: bool) -> bool:
    if not quick_actions_enabled() or is_error or has_pending:
        return False
    return len(raw_text or "") >= MIN_REPLY_CHARS


def build_quick_actions(raw_text: str, include_studio_link: bool) -> dict[str, Any]:
    """Susun choices + footer teks + data poll. Studio link hanya bila belum ada tautan di balasan."""
    choices: list[dict[str, Any]] = []
    if include_studio_link:
        choices.append({
            "server": STUDIO_SERVER,
            "label": "Buka Web Studio",
            "handoff_content": raw_text,
            "keywords": [],
            "probability_percent": 100.0,
        })
    choices.extend([dict(_NOTA_DINAS), dict(_AUPB)])

    lines = ["", "━━━━━━━━━━━━━━━━━━━━━━━━", "⚡ *Aksi cepat* — balas angka:"]
    for i, c in enumerate(choices, 1):
        lines.append(f"*{i}.* {c['label']}")
    poll_values = [f"{i}. {c['label']}" for i, c in enumerate(choices, 1)]
    return {
        "choices": choices,
        "footer": "\n".join(lines),
        "poll": {"name": "Aksi cepat SATRIA", "values": poll_values, "selectable_count": 1},
    }

