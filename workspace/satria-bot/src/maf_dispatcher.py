"""
Satria MAF Dispatcher (Layer 5 to Microsoft Agent Framework Native Bridge).

Menjembatani webhook WhatsApp Satria langsung ke Microsoft Agent Framework (MAF)
secara in-process tanpa ketergantungan HTTP hop ke layanan eksternal.
Mendukung Dual-Track Legal (Track A Perancang PUU & Track B Analis Hukum) serta
fallback dinamis ke proxy bila diperlukan.
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
MAF_ROOT = REPO_ROOT / "core" / "agent-framework"
CORE_UNIFIED = REPO_ROOT / "core" / "mcp-unified"

for p in (CORE_UNIFIED, MAF_ROOT, REPO_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

try:
    from channel_router import ChannelMessage, ChannelResponse, MultiChannelRouter
    _MAF_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as exc:
    logging.getLogger("satria.maf_dispatcher").warning(
        "[MAFDispatcher] MAF channel_router tidak dapat dimuat: %s. Fallback ke proxy aktif.", exc
    )
    _MAF_AVAILABLE = False
    MultiChannelRouter = None  # type: ignore
    ChannelMessage = None      # type: ignore
    ChannelResponse = None     # type: ignore

logger = logging.getLogger("satria.maf_dispatcher")


class SatriaMAFDispatcher:
    """
    Dispatcher kognitif Satria yang menghubungkan pesan WhatsApp terverifikasi
    ke Microsoft Agent Framework (MAF) in-process.
    """

    def __init__(
        self,
        fallback_upstream_url: str | None = None,
        default_engine: str | None = None,
    ) -> None:
        self.fallback_upstream_url = fallback_upstream_url or os.getenv(
            "UPSTREAM_URL", "http://localhost:8001/api/v1/chat"
        )
        self.engine_mode = default_engine or os.getenv("SATRIA_BACKEND_ENGINE", "maf").lower()
        self._router: MultiChannelRouter | None = None

        if _MAF_AVAILABLE and MultiChannelRouter is not None:
            try:
                self._router = MultiChannelRouter()
                logger.info("[MAFDispatcher] ✅ MultiChannelRouter in-process berhasil diinisialisasi.")
            except Exception as e:
                logger.error("[MAFDispatcher] ❌ Gagal menginisialisasi MultiChannelRouter: %s", e)
                self._router = None

    @property
    def is_maf_active(self) -> bool:
        """Cek apakah MAF siap melayani secara in-process."""
        return _MAF_AVAILABLE and self._router is not None and self.engine_mode == "maf"

    async def dispatch(
        self,
        user_id: str,
        message: str,
        user_name: str | None = None,
        media_path: str | None = None,
        file_name: str | None = None,
        request_id: str | None = None,
        x_webhook_secret: str | None = None,
        http_client: httpx.AsyncClient | None = None,
        forced_track: str | None = None,
    ) -> dict[str, Any]:
        """
        Mengeksekusi pemrosesan pesan melalui MAF in-process atau proxy fallback.
        `forced_track` (hasil pilihan HITL Track A/B) menimpa klasifikasi leksikon.
        """
        started = time.perf_counter()

        # 1. Jalur Utama: In-Process MAF Native
        if self.is_maf_active and self._router is not None:
            try:
                logger.info(
                    "[%s] Mengirim pesan ke MAF Native in-process untuk user=%s",
                    request_id or "REQ-MAF",
                    user_id,
                )

                # Siapkan metadata pengayaan (termasuk berkas lampiran jika ada)
                metadata: dict[str, Any] = {
                    "request_id": request_id,
                    "media_path": media_path,
                    "file_name": file_name,
                }
                if media_path:
                    metadata["attached_media_context"] = f"Berkas terlampir: {file_name or media_path} (Path: {media_path})"

                channel_msg = ChannelMessage(
                    channel="whatsapp",
                    user_id=user_id,
                    text=message,
                    user_name=user_name,
                    metadata=metadata,
                )

                # Eksekusi dispatch MAF
                dispatch_kwargs: dict[str, Any] = {}
                if forced_track:
                    from track_hitl import override_for_track

                    ov = override_for_track(forced_track)
                    if ov:
                        metadata["intent_type"] = ov["intent"]
                        dispatch_kwargs = {"track": forced_track, "persona_key": ov["persona"]}
                maf_res: ChannelResponse = await self._router.dispatch(channel_msg, **dispatch_kwargs)
                duration_ms = (time.perf_counter() - started) * 1000

                reply_text = maf_res.formatted_text or maf_res.raw_text
                return {
                    "status": "success",
                    "engine": "maf_native",
                    "reply": reply_text,
                    "raw_text": maf_res.raw_text,
                    "executive_summary": maf_res.executive_summary,
                    "track": maf_res.track,
                    "intent": maf_res.intent,
                    "persona_used": maf_res.persona_used,
                    "session_id": maf_res.unified_session_id,
                    "duration_ms": duration_ms,
                }
            except Exception as exc:
                logger.error(
                    "[%s] ⚠️ Eksekusi MAF Native gagal: %s. Mencoba fallback ke upstream proxy...",
                    request_id or "REQ-MAF",
                    exc,
                )

        # 2. Jalur Fallback: Upstream Proxy (:8001)
        return await self._dispatch_upstream_proxy(
            user_id=user_id,
            message=message,
            user_name=user_name,
            media_path=media_path,
            file_name=file_name,
            request_id=request_id,
            x_webhook_secret=x_webhook_secret,
            http_client=http_client,
            started=started,
        )

    async def _dispatch_upstream_proxy(
        self,
        user_id: str,
        message: str,
        user_name: str | None,
        media_path: str | None,
        file_name: str | None,
        request_id: str | None,
        x_webhook_secret: str | None,
        http_client: httpx.AsyncClient | None,
        started: float,
    ) -> dict[str, Any]:
        """Fallback HTTP proxy ke upstream orchestrator lama."""
        client = http_client or httpx.AsyncClient(timeout=60.0)
        body = {
            "platform": "whatsapp",
            "user_id": user_id,
            "message": message,
            "user_name": user_name,
            "media_path": media_path,
            "file_name": file_name,
            "request_id": request_id,
        }
        headers = {}
        if x_webhook_secret:
            headers["X-Webhook-Secret"] = x_webhook_secret

        try:
            resp = await client.post(self.fallback_upstream_url, json=body, headers=headers)
            duration_ms = (time.perf_counter() - started) * 1000
            try:
                content = resp.json()
            except ValueError:
                content = {"reply": resp.text[:1000]}

            content["engine"] = "upstream_proxy"
            content["duration_ms"] = duration_ms
            return content
        except Exception as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            logger.error("[%s] ❌ Upstream proxy juga gagal: %s", request_id, exc)
            return {
                "status": "error",
                "engine": "failed",
                "detail": f"Gagal mengeksekusi MAF Native dan upstream proxy: {exc}",
                "duration_ms": duration_ms,
            }


# Global singleton instance untuk Satria Bot
satria_maf_dispatcher = SatriaMAFDispatcher()
