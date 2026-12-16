"""
WhatsApp Client — Layer 5 (Outbound Communication Client)
Satria Cognitive Assistant

Klien HTTP asinkron untuk mengirim pesan keluar (balasan, notifikasi proaktif,
dan lampiran dokumen) ke pengguna WhatsApp melalui Baileys Gateway (port 3001).

Sesuai Spesifikasi:
- 02-TDD-Satria-Bot.md §2: "Pesan Keluar: Bot mengirim reply ke WhatsApp via HTTP POST"
- 02-TDD-Satria-Bot.md §4: "Non-Blocking: Komunikasi HTTP ke WA API wajib async/await (httpx.AsyncClient)"
- Port Registry: port 3001 (/services/whatsapp-bot-ai)
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any

import httpx

# Bootstrap path terpusat (audit P0-2) — lihat src/_bootstrap_path.py.
from _bootstrap_path import ensure_env, ensure_paths

ensure_paths()

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ImportError:
    load_runtime_secrets = ensure_env

logger = logging.getLogger("satria_wa_client")

DEFAULT_GATEWAY_URL = "http://127.0.0.1:3001/webhook/whatsapp"
DEFAULT_TIMEOUT_SEC = 10.0


class SatriaWhatsAppClient:
    """
    Klien Outbound HTTP untuk berkomunikasi dengan WhatsApp Baileys Gateway.
    """

    def __init__(
        self,
        gateway_url: str | None = None,
        webhook_secret: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SEC,
    ):
        load_runtime_secrets()
        self.gateway_url = (
            gateway_url
            or os.getenv("WHATSAPP_GATEWAY_URL")
            or DEFAULT_GATEWAY_URL
        ).strip()
        self.webhook_secret = (
            webhook_secret
            or os.getenv("WHATSAPP_WEBHOOK_SECRET")
            or os.getenv("WEBHOOK_SECRET")
            or os.getenv("MCP_WEBHOOK_SECRET")
            or ""
        ).strip()
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        """Tutup koneksi HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
        }
        if self.webhook_secret:
            headers["X-Webhook-Secret"] = self.webhook_secret
        return headers

    async def check_gateway_health(self) -> dict[str, Any]:
        """Cek apakah gateway Baileys port 3001 aktif."""
        try:
            base_url = self.gateway_url.split("/webhook")[0]
            client = await self._get_client()
            r = await client.get(f"{base_url}/health", timeout=3.0)
            is_ok = r.status_code == 200
            return {
                "status": "ok" if is_ok else "unhealthy",
                "status_code": r.status_code,
                "gateway_url": self.gateway_url,
                "reachable": True,
            }
        except Exception as e:
            logger.warning(f"Baileys gateway check error: {e}")
            return {
                "status": "unreachable",
                "gateway_url": self.gateway_url,
                "reachable": False,
                "error": str(e),
            }

    async def send_message(
        self,
        user_id: str,
        message: str,
        request_id: str | None = None,
        sender_id: str | None = None,
        document_path: str | None = None,
        document_name: str | None = None,
        document_mimetype: str | None = None,
        message_type: str = "service",
    ) -> dict[str, Any]:
        """
        Kirim pesan teks atau pesan dengan dokumen ke pengguna WhatsApp.

        Args:
            user_id           : WhatsApp JID tujuan (e.g. '62812345678@s.whatsapp.net' atau group ID '@g.us')
            message           : Isi pesan teks (mendukung format *bold*, _italic_, kode, dll.)
            request_id        : ID penelusuran request unik (opsional)
            sender_id         : ID pengirim asli jika di dalam grup untuk mention (opsional)
            document_path     : Path absolut ke file lampiran di disk (opsional)
            document_name     : Nama file yang ditampilkan di WhatsApp (opsional)
            document_mimetype : Tipe MIME dokumen (opsional, e.g. 'application/pdf', 'text/html')
            message_type      : 'service' (bawaan, balasan percakapan) | 'notification' |
                                'otp' | 'poll'. Menentukan kuota & jendela jam di gateway.

        Returns:
            Dict berisi status pengiriman {success: bool, status_code: int, duration_ms: float, ...}
        """
        if not user_id:
            return {"success": False, "error": "user_id tidak boleh kosong"}

        payload: dict[str, Any] = {
            "user_id": user_id,
            "response": message,
            "request_id": request_id or f"satria_out_{int(time.time() * 1000)}",
            # R-01/K-5: SATRIA adalah asisten percakapan -> bawaannya 'service'
            # (respons atas pesan masuk, dikecualikan dari kuota broadcast).
            # Untuk notifikasi proaktif, pemanggil WAJIB mengisi message_type lain.
            "message_type": message_type or "service",
        }
        if sender_id:
            payload["sender_id"] = sender_id
        if document_path:
            payload["document_path"] = str(document_path)
        if document_name:
            payload["document_name"] = str(document_name)
        if document_mimetype:
            payload["document_mimetype"] = str(document_mimetype)

        start_t = time.perf_counter()
        headers = self._get_headers()

        try:
            client = await self._get_client()
            resp = await client.post(
                self.gateway_url,
                json=payload,
                headers=headers,
            )
            duration_ms = (time.perf_counter() - start_t) * 1000

            if resp.status_code == 200:
                logger.info(
                    f"[WA Outbound] Berhasil kirim ke {user_id} "
                    f"(request_id={payload['request_id']}) dalam {duration_ms:.1f} ms"
                )
                try:
                    data = resp.json()
                except Exception:
                    data = {"text": resp.text}
                return {
                    "success": True,
                    "status_code": 200,
                    "duration_ms": round(duration_ms, 1),
                    "request_id": payload["request_id"],
                    "data": data,
                }
            else:
                logger.warning(
                    f"[WA Outbound Warning] Gateway mengembalikan status {resp.status_code}: {resp.text[:200]}"
                )
                return {
                    "success": False,
                    "status_code": resp.status_code,
                    "duration_ms": round(duration_ms, 1),
                    "request_id": payload["request_id"],
                    "error": f"Gateway status {resp.status_code}: {resp.text[:200]}",
                }

        except httpx.TimeoutException as te:
            duration_ms = (time.perf_counter() - start_t) * 1000
            logger.error(f"[WA Outbound Timeout] Kirim ke {user_id} timeout setelah {duration_ms:.1f} ms: {te}")
            return {
                "success": False,
                "status_code": 504,
                "duration_ms": round(duration_ms, 1),
                "error": "Gateway timeout",
            }
        except Exception as e:
            duration_ms = (time.perf_counter() - start_t) * 1000
            logger.error(f"[WA Outbound Error] Gagal kirim ke {user_id}: {e}")
            return {
                "success": False,
                "status_code": 500,
                "duration_ms": round(duration_ms, 1),
                "error": str(e),
            }

    async def send_document(
        self,
        user_id: str,
        document_path: str | Path,
        caption: str = "",
        document_name: str | None = None,
        mimetype: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """Kirim berkas lampiran dengan caption ke pengguna WhatsApp."""
        path_obj = Path(document_path)
        if not path_obj.exists():
            return {"success": False, "error": f"File tidak ditemukan di disk: {document_path}"}

        doc_name = document_name or path_obj.name
        return await self.send_message(
            user_id=user_id,
            message=caption,
            request_id=request_id,
            document_path=str(path_obj.resolve()),
            document_name=doc_name,
            document_mimetype=mimetype,
        )


# Singleton instance WhatsApp client
satria_wa_client = SatriaWhatsAppClient()
