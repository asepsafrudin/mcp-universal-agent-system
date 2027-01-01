#!/usr/bin/env python3
"""
scripts/satria_notifier.py — Modul Notifikasi Terpadu via Bot WhatsApp SATRIA
Digunakan oleh cron job (BPK, GOID, Srikandi, dsb.) untuk mengirimkan
laporan START dan FINISH secara real-time ke admin.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (
    REPO_ROOT,
    REPO_ROOT / "core",
    REPO_ROOT / "apps" / "satria-bot" / "src",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

try:
    from scripts.load_env import load_env
    load_env(verbose=False)
except Exception:
    pass

logger = logging.getLogger("satria_notifier")

# Batas tunggu pengiriman saat send_satria_message dipanggil dari event loop aktif.
_SYNC_SEND_TIMEOUT_S = 30.0

# Target Admin JID
ADMIN_PHONE = os.getenv("MCP_ALERT_PHONE", "+6285717223889")
clean_num = "".join(filter(str.isdigit, ADMIN_PHONE))
if clean_num.startswith("0"):
    clean_num = "62" + clean_num[1:]
elif not clean_num.startswith("62"):
    clean_num = "62" + clean_num
DEFAULT_RECIPIENT_JID = f"{clean_num}@s.whatsapp.net"


def _format_time(dt: Optional[datetime] = None) -> str:
    now = dt or datetime.now()
    return now.strftime("%A, %d %b %Y pukul %H:%M WIB")


async def send_satria_message_async(
    text: str,
    recipient_jid: str = DEFAULT_RECIPIENT_JID,
    message_type: str = "notification",
) -> bool:
    """Mengirimkan pesan melalui Baileys Webhook SATRIA (port 3001).

    Default ``message_type="notification"`` agar notifikasi cron tunduk pada
    jendela jam dan kuota anti-spam gateway (bukan ``service``).
    """
    try:
        from whatsapp_client import SatriaWhatsAppClient
        wa_client = SatriaWhatsAppClient()
        try:
            res = await wa_client.send_message(
                user_id=recipient_jid,
                message=text,
                message_type=message_type,
            )
            return bool(res and res.get("success", False))
        finally:
            await wa_client.close()
    except Exception as e:
        logger.warning(f"Gagal mengirim pesan via SATRIA Bot: {e}")
        return False


def send_satria_message(
    text: str,
    recipient_jid: str = DEFAULT_RECIPIENT_JID,
    message_type: str = "notification",
) -> bool:
    """Versi sinkron untuk send_satria_message_async.

    Selalu mengembalikan status kirim yang sebenarnya. Bila dipanggil dari dalam
    event loop aktif, pengiriman dijalankan di thread pekerja dengan loop sendiri
    dan ditunggu maksimal `_SYNC_SEND_TIMEOUT_S` detik (timeout dianggap gagal).
    """

    def _run() -> bool:
        return asyncio.run(
            send_satria_message_async(text, recipient_jid, message_type=message_type)
        )

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return _run()

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="satria-send")
    try:
        return bool(pool.submit(_run).result(timeout=_SYNC_SEND_TIMEOUT_S))
    except Exception as exc:  # noqa: BLE001 - termasuk TimeoutError
        logger.warning(
            "Pengiriman SATRIA gagal/timeout di jalur event-loop: %s", type(exc).__name__
        )
        return False
    finally:
        # Jangan ikut menunggu thread yang macet setelah timeout.
        pool.shutdown(wait=False)


def notify_cron_start(service_name: str, target_info: str = "", extra_notes: str = "") -> bool:
    """
    Mengirimkan notifikasi saat siklus cron job dimulai (START).
    """
    msg = (
        f"🚀 *SATRIA BOT — CRON JOB DIMULAI*\n\n"
        f"Halo Pak Asep,\n"
        f"Pipeline pemantauan regulasi resmi dimulai:\n"
        f"• *Layanan:* {service_name}\n"
        f"• *Waktu Mulai:* {_format_time()}\n"
        f"• *Target Pemindaian:* {target_info or 'Tahun 2025–2026'}\n"
        f"• *Engine:* Vane AI + Lightpanda Turbo (Port 9222)\n"
    )
    if extra_notes:
        msg += f"• *Catatan:* {extra_notes}\n"
    msg += "\n_Ekstraksi naskah & sintesis pgvector sedang berjalan di latar belakang..._"

    logger.info(f"Mengirim notifikasi START ke SATRIA: {service_name}")
    return send_satria_message(msg)


def notify_cron_finish(
    service_name: str,
    total_processed: int,
    total_downloaded: int,
    total_pages: int,
    duration_seconds: float,
    total_in_db: int,
    extra_stats: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Mengirimkan notifikasi saat siklus cron job selesai (FINISH).
    """
    duration_min = round(duration_seconds / 60, 2)
    msg = (
        f"✅ *SATRIA BOT — CRON JOB SELESAI*\n\n"
        f"Halo Pak Asep,\n"
        f"Pipeline pemantauan regulasi telah tuntas dieksekusi:\n"
        f"• *Layanan:* {service_name}\n"
        f"• *Waktu Selesai:* {_format_time()}\n"
        f"• *Durasi Total:* {duration_min} menit ({duration_seconds:.1f} detik)\n"
        f"• *Regulasi Diproses:* {total_processed} naskah\n"
        f"• *PDF Diunduh:* {total_downloaded} berkas\n"
        f"• *Halaman Diekstrak:* {total_pages} halaman\n"
        f"• *Total Database:* {total_in_db} regulasi terindeks di pgvector\n"
    )

    if extra_stats:
        for k, v in extra_stats.items():
            msg += f"• *{k}:* {v}\n"

    msg += "\n_Basis data pengetahuan hukum MemForge Native telah termutakhirkan._"

    logger.info(f"Mengirim notifikasi FINISH ke SATRIA: {service_name}")
    return send_satria_message(msg)


def notify_cron_error(service_name: str, error_message: str) -> bool:
    """
    Mengirimkan peringatan jika cron job mengalami kegagalan/error.
    """
    msg = (
        f"⚠️ *SATRIA BOT — PERINGATAN CRON JOB*\n\n"
        f"Halo Pak Asep,\n"
        f"Terjadi kendala pada eksekusi background:\n"
        f"• *Layanan:* {service_name}\n"
        f"• *Waktu:* {_format_time()}\n"
        f"• *Pesan Kendala:* {error_message[:400]}\n\n"
        f"_Silakan periksa log server untuk investigasi lebih lanjut._"
    )
    logger.warning(f"Mengirim notifikasi ERROR ke SATRIA: {service_name}")
    return send_satria_message(msg)

