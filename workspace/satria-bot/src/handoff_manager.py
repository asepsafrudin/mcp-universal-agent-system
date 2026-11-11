"""
Handoff Manager — Layer 5 Omnichannel Bridge (WhatsApp to Web Studio).
Mengelola pembuatan tautan aman (Magic Link), registrasi sesi handoff bertenggat waktu (TTL),
dan sinkronisasi state naskah antara WhatsApp dan Web Canvas.
Sesuai RFC-Agentic-02 & TASK-303 / TASK-273.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger("satria.handoff_manager")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
STORAGE_STATE = REPO_ROOT / "storage" / "state"
STUDIO_SESSIONS_FILE = STORAGE_STATE / "studio_sessions.json"

DEFAULT_TTL_SECONDS = 1800  # 30 menit
DEFAULT_STUDIO_URL = os.getenv("STUDIO_BASE_URL", "https://uu23.supd2.net")


@dataclass
class StudioSession:
    session_id: str
    user_id: str
    token: str
    title: str
    content: str
    track: Optional[str]
    intent: Optional[str]
    persona_used: Optional[str]
    created_at: float
    expires_at: float
    metadata: Dict[str, Any]


class SatriaHandoffManager:
    """
    Mengelola Magic Link Handoff dari bot WhatsApp ke Web Studio Canvas.
    """

    def __init__(
        self,
        storage_file: Optional[Path] = None,
        base_url: Optional[str] = None,
        default_ttl: int = DEFAULT_TTL_SECONDS,
    ):
        self.storage_file = storage_file or STUDIO_SESSIONS_FILE
        self.base_url = (base_url or os.getenv("STUDIO_BASE_URL") or DEFAULT_STUDIO_URL).rstrip("/")
        self.default_ttl = default_ttl
        self._cache: Dict[str, StudioSession] = {}
        self._init_storage()

    def _init_storage(self) -> None:
        """Inisialisasi direktori storage dan muat cache dari disk bila ada."""
        try:
            self.storage_file.parent.mkdir(parents=True, exist_ok=True)
            if self.storage_file.exists():
                with open(self.storage_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    now = time.time()
                    for sid, sdata in data.items():
                        if sdata.get("expires_at", 0) > now:
                            self._cache[sid] = StudioSession(**sdata)
            self._prune_expired()
        except Exception as exc:
            logger.warning("[HandoffManager] Gagal memuat studio_sessions.json: %s", exc)

    def _save_to_disk(self) -> None:
        """Simpan sesi aktif ke storage/state/studio_sessions.json."""
        try:
            now = time.time()
            active_data = {
                sid: asdict(sess)
                for sid, sess in self._cache.items()
                if sess.expires_at > now
            }
            with open(self.storage_file, "w", encoding="utf-8") as f:
                json.dump(active_data, f, indent=2, ensure_ascii=False)
        except Exception as exc:
            logger.error("[HandoffManager] Gagal menyimpan ke disk: %s", exc)

    def _prune_expired(self) -> None:
        """Hapus sesi yang telah melewati TTL."""
        now = time.time()
        expired_ids = [sid for sid, s in self._cache.items() if s.expires_at <= now]
        for sid in expired_ids:
            self._cache.pop(sid, None)
        if expired_ids:
            self._save_to_disk()

    def create_session(
        self,
        user_id: str,
        content: str,
        session_id: Optional[str] = None,
        title: Optional[str] = None,
        track: Optional[str] = None,
        intent: Optional[str] = None,
        persona_used: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        ttl_seconds: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Mendaftarkan sesi handoff baru dan menghasilkan tautan Magic Link.
        """
        self._prune_expired()
        now = time.time()
        ttl = ttl_seconds or self.default_ttl
        token = secrets.token_urlsafe(24)
        sid = session_id or f"sess_{int(now)}_{secrets.token_hex(4)}"
        sess_title = title or "Telaah Regulasi & Matriks Kebijakan"

        session = StudioSession(
            session_id=sid,
            user_id=user_id,
            token=token,
            title=sess_title,
            content=content,
            track=track,
            intent=intent,
            persona_used=persona_used,
            created_at=now,
            expires_at=now + ttl,
            metadata=metadata or {},
        )

        self._cache[sid] = session
        self._save_to_disk()

        magic_url = f"{self.base_url}/studio?s={sid}&t={token}"
        logger.info(
            "[HandoffManager] 🔗 Magic Link dibuat untuk user=%s | sid=%s | ttl=%ds",
            user_id,
            sid,
            ttl,
        )

        return {
            "session_id": sid,
            "token": token,
            "url": magic_url,
            "expires_in_sec": ttl,
            "title": sess_title,
        }

    def get_session(self, session_id: str, token: str) -> Optional[Dict[str, Any]]:
        """
        Validasi token dan ambil state sesi naskah.
        """
        self._prune_expired()
        sess = self._cache.get(session_id)
        if not sess:
            return None

        # Constant-time token comparison untuk mencegah timing attack
        if not secrets.compare_digest(sess.token, token):
            logger.warning("[HandoffManager] Token mismatch untuk sid=%s", session_id)
            return None

        if sess.expires_at <= time.time():
            self._cache.pop(session_id, None)
            return None

        return asdict(sess)

    def update_session_content(
        self,
        session_id: str,
        token: str,
        new_content: str,
        new_title: Optional[str] = None,
    ) -> bool:
        """
        Memperbarui isi naskah yang telah disunting di Web Studio Canvas.
        """
        sess = self._cache.get(session_id)
        if not sess or not secrets.compare_digest(sess.token, token):
            return False

        sess.content = new_content
        if new_title:
            sess.title = new_title
        self._save_to_disk()
        return True


# Singleton instance
satria_handoff_manager = SatriaHandoffManager()

