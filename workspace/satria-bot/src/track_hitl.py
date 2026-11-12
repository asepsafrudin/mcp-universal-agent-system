"""
HITL disambiguasi Track A (Perancang PUU) vs Track B (Analis Hukum) di WhatsApp.

Bila klasifikasi leksikon `classify_legal_intent` mendapat skor hampir seri untuk kedua track,
Satria bertanya lewat menu bernomor + Poll alih-alih diam-diam memilih Track B (perilaku seri
bawaan classifier). Pilihan pengguna diteruskan ke MAF sebagai override track + persona.

Env: SATRIA_WA_TRACK_HITL=1 (default aktif; 0/false/off untuk menonaktifkan)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Optional

_MAF_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "core" / "agent-framework"
if str(_MAF_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAF_ROOT))

try:
    from channel_router import classify_legal_intent
except Exception:  # pragma: no cover - MAF tidak termuat: fitur nonaktif aman
    classify_legal_intent = None  # type: ignore

TRACK_A = "TRACK_A_PERANCANG"
TRACK_B = "TRACK_B_ANALIS"
TRACK_HITL_TTL_SEC = 300.0
MAX_SCORE_GAP = 1
MIN_MESSAGE_CHARS = 12

# Override per track: persona default (Madya) + intent yang konsisten dengan track terpilih
TRACK_OVERRIDES: dict[str, dict[str, str]] = {
    TRACK_A: {"persona": "PERANCANG_PUU_AHLI_MADYA", "intent": "draft_peraturan_perda"},
    TRACK_B: {"persona": "ANALIS_HUKUM_AHLI_MADYA", "intent": "legal_opinion_irac"},
}


def track_hitl_enabled() -> bool:
    return os.environ.get("SATRIA_WA_TRACK_HITL", "1").strip().lower() not in {"0", "false", "off"}


def detect_track_ambiguity(message: str) -> Optional[dict[str, Any]]:
    """Kembalikan {scores, leading_track} bila kedua track berskor dan selisih <= MAX_SCORE_GAP."""
    if classify_legal_intent is None or not message or len(message.strip()) < MIN_MESSAGE_CHARS:
        return None
    try:
        res = classify_legal_intent(message)
    except Exception:
        return None
    scores = res.get("scores") or {}
    a, b = scores.get("A", 0), scores.get("B", 0)
    if a > 0 and b > 0 and abs(a - b) <= MAX_SCORE_GAP:
        return {"scores": {"A": a, "B": b}, "leading_track": res.get("track")}
    return None


def build_track_choices(original_message: str) -> dict[str, Any]:
    """Susun choices (strict state), teks menu, dan data poll."""
    choices = [
        {
            "server": "track",
            "track": TRACK_A,
            "label": "Track A — Perancang PUU",
            "hint": "menyusun / merumuskan / harmonisasi draf peraturan",
            "action_prompt": original_message,
            "probability_percent": 50.0,
        },
        {
            "server": "track",
            "track": TRACK_B,
            "label": "Track B — Analis Hukum",
            "hint": "telaah, opini hukum, AUPB, kontrak, litigasi",
            "action_prompt": original_message,
            "probability_percent": 50.0,
        },
    ]
    lines = [
        "🧭 *SATRIA AI — Pilih Jalur Layanan*",
        "━━━━━━━━━━━━━━━━━━━━━━━━",
        "Permintaan Anda bisa ditangani dua jalur. Mana yang Anda maksud?",
        "",
    ]
    for i, c in enumerate(choices, 1):
        lines.append(f"*{i}.* {c['label']} — _{c['hint']}_")
    lines += ["*0.* Batal", "", "👉 _Pilih pada polling atau balas angka 1/2/0._"]
    poll_values = [f"{i}. {c['label']}" for i, c in enumerate(choices, 1)] + ["0. Batal"]
    return {
        "choices": choices,
        "text": "\n".join(lines),
        "poll": {"name": "Pilih jalur layanan SATRIA", "values": poll_values, "selectable_count": 1},
        "poll_values": poll_values,
    }


def override_for_track(track: Optional[str]) -> Optional[dict[str, str]]:
    return TRACK_OVERRIDES.get(track or "")

