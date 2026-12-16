"""Bridge terisolasi (feature-flagged) antara Satria Webhook (:8105) dan ULA SOP Discovery."""

from __future__ import annotations

import logging
import os
import sys
from typing import Any

from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

logger = logging.getLogger("satria_ula_discovery")

_ULA_SRC_DIR = MCP_ROOT / "workspace" / "ula-sop-discovery" / "src"
if _ULA_SRC_DIR.exists() and str(_ULA_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_ULA_SRC_DIR))


def is_ula_discovery_enabled() -> bool:
    """Cek apakah integrasi wawancara aktif ULA dihidupkan via env SATRIA_ULA_DISCOVERY=1."""
    return os.getenv("SATRIA_ULA_DISCOVERY", "0").strip() == "1"


def _load_engine():
    from ula_discovery.interview_engine import ULAInterviewEngine  # type: ignore[import-not-found]
    from ula_discovery.store import ULADiscoveryStore  # type: ignore[import-not-found]

    store = ULADiscoveryStore()
    return ULAInterviewEngine(store)


def ula_discovery_ready() -> bool:
    """Status kesiapan modul ULA Discovery untuk pelaporan /health dinamis."""
    if not is_ula_discovery_enabled():
        return False
    try:
        _load_engine()
        return True
    except Exception as exc:
        logger.warning("ULA Discovery belum siap: %s", exc)
        return False


async def try_handle_ula_reply(payload: Any, wa_client: Any) -> dict[str, Any] | None:
    """Intersep pesan masuk HANYA jika feature flag aktif dan pengirim memiliki sesi ULA aktif.

    Mengembalikan dict hasil untuk HTTP 200 bila ditangani, atau None agar alur
    webhook dilanjutkan ke upstream normal.
    """
    if not is_ula_discovery_enabled():
        return None

    user_id = getattr(payload, "user_id", "") or ""
    if not user_id or user_id.endswith("@g.us"):
        return None

    try:
        engine = _load_engine()
        action = await engine.handle_message(
            user_id,
            getattr(payload, "message", "") or "",
            attachment_path=getattr(payload, "media_path", None),
        )
    except Exception as exc:
        logger.error("Gagal memproses wawancara ULA untuk %s: %s", user_id, exc)
        return None

    if not action.intercepted or not action.reply_text:
        return None

    outbound = await wa_client.send_message(
        user_id=user_id,
        message=action.reply_text,
        request_id=getattr(payload, "request_id", None),
        sender_id=getattr(payload, "sender_id", None),
    )
    return {
        "status": "ula_discovery_handled",
        "session_id": action.session.session_id if action.session else None,
        "completed": action.completed,
        "needs_follow_up": action.needs_follow_up,
        "outbound_sent": bool(outbound.get("success")),
    }

