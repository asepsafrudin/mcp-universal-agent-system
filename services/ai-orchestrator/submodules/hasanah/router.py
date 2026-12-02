"""
Router & Dispatcher untuk Sub-Modul Hasanah Bot (Perumahan Griya Hasanah Sukaasih / GHS).
Mengelola:
1. Deteksi deterministik apakah suatu request milik ranah Hasanah Bot (is_hasanah_context)
2. Pengiriman command operasional pos satpam & kas RT ke Backend GHS Port 8088
3. Fallback percakapan bebas warga/petugas GHS ke run_hasanah_orchestrator
"""

import asyncio
import os
from typing import Optional, Any
import httpx
from rbac import USER_SEGMENTS
from .graph import run_hasanah_orchestrator
from .menu_policy import (
    PESAN_MENU_TIDAK_TERSEDIA,
    is_menu_command,
    menu_only_applies,
)

GHS_GROUP_KEYWORDS = ("griya hasanah", "ghs", "sukaasih")
# URL backend GHS. Di WSL, 127.0.0.1 dapat dialihkan policy route ke host;
# karena itu dapat dioverride ke IP WSL yang stabil (mis. 10.255.255.254).
GHS_BACKEND_URL = os.getenv("GHS_BACKEND_URL", "http://127.0.0.1:8088").rstrip("/")
HASANAH_EXPLICIT_TRIGGERS = ("!hasanah", "@hasanah", "hasanahbot", "!hasanahbot", "!ghs")
GHS_PASSTHROUGH_PREFIXES = (
    "!hadir",
    "!alpha",
    "!tamu",
    "!patroli",
    "!mutasi",
    "!pindah",
    "!izin",
    "!satpam",
    "!menu",
    "!bantuan",
)
GHS_PRIVATE_CMD_PREFIXES = (
    "klaim ",
    "berhenti",
    "ghs ",
    "!tahan ",
    "!buka ",
    "setuju aud-",
    "tolak aud-",
    "jawab aud-",
)
SATRIA_EXPLICIT_OVERRIDES = ("!satria", "@satria", "tanya satria", "satria:", "!telaah", "!kaji")


def _is_group_request(req: Any) -> bool:
    group_name = getattr(req, "group_name", None)
    user_id = getattr(req, "user_id", "") or ""
    return bool((group_name and str(group_name).strip()) or user_id.endswith("@g.us"))


def _resolve_user_segment(sender_phone: Optional[str], user_id: str) -> str:
    raw = (USER_SEGMENTS.get(sender_phone) if sender_phone else None) or USER_SEGMENTS.get(user_id, "default")
    if isinstance(raw, dict):
        return raw.get("segment", "default")
    return raw or "default"


def is_hasanah_context(
    user_id: str,
    sender_id: Optional[str],
    group_name: Optional[str],
    message: str,
    platform: str = "whatsapp",
) -> bool:
    """
    Menentukan secara deterministik apakah pesan masuk termasuk domain Hasanah Bot (GHS).
    """
    if (platform or "").lower() != "whatsapp":
        return False

    sender_phone = sender_id or user_id
    is_group = bool((group_name and group_name.strip()) or (user_id or "").endswith("@g.us"))
    text_lower = (message or "").lower().strip()
    grp_lower = (group_name or "").lower()

    is_ghs_group = any(k in grp_lower for k in GHS_GROUP_KEYWORDS)
    is_hasanah_cmd = any(k in text_lower for k in HASANAH_EXPLICIT_TRIGGERS)
    is_ghs_passthrough = any(text_lower.startswith(p) for p in GHS_PASSTHROUGH_PREFIXES)
    is_ghs_private_cmd = any(text_lower.startswith(p) for p in GHS_PRIVATE_CMD_PREFIXES)

    if is_hasanah_cmd or is_ghs_passthrough or (is_group and is_ghs_group) or (not is_group and is_ghs_private_cmd):
        return True

    # Jika di chat pribadi dan pengirim terdaftar di segmen 'ghs' (mis. Bang Wawan atau warga GHS),
    # rutekan ke Hasanah Bot kecuali ia memanggil eksplisit !satria
    if not is_group:
        user_seg = _resolve_user_segment(sender_phone, user_id)
        is_explicit_satria = any(p in text_lower for p in SATRIA_EXPLICIT_OVERRIDES)
        if user_seg == "ghs" and not is_explicit_satria:
            return True

    return False


def evaluate_menu_check(
    *,
    user_id: str,
    sender_id: Optional[str],
    group_name: Optional[str],
    message: Optional[str],
    platform: str = "whatsapp",
    media_path: Optional[str] = None,
) -> dict:
    """
    Keputusan preflight untuk gateway: apakah pesan Japri harus disupresi
    sebelum ACK/forward? Sumber kebijakan tetap menu_policy + is_hasanah_context.
    """
    is_group = bool(
        (group_name and str(group_name).strip())
        or (user_id or "").endswith("@g.us")
    )
    in_hasanah = is_hasanah_context(
        user_id=user_id,
        sender_id=sender_id,
        group_name=group_name,
        message=message or "",
        platform=platform,
    )
    if not in_hasanah:
        return {"submodule": "satria", "suppress": False, "reason": "not_hasanah"}
    if not menu_only_applies(is_group):
        return {"submodule": "hasanah", "suppress": False, "reason": "menu_only_off"}
    if media_path:
        return {"submodule": "hasanah", "suppress": False, "reason": "media"}
    if is_menu_command(message):
        return {"submodule": "hasanah", "suppress": False, "reason": "menu_command"}
    return {"submodule": "hasanah", "suppress": True, "reason": "menu_only_free_text"}


async def dispatch_to_ghs_backend(req: Any) -> Optional[str]:
    """
    Meneruskan command operasional pos satpam/kas RT ke Backend GHS Port 8088.
    Mengembalikan:
    - str (termasuk "" jika IGNORED) bila sudah ditangani penuh oleh backend :8088.
    - None bila pesan berupa percakapan bebas (action == "ACK") atau tidak perlu ke :8088,
      sehingga harus dijawab oleh MAF Workflow Hasanah Bot.
    """
    sender_phone = req.sender_id or req.user_id
    is_group = bool((req.group_name and req.group_name.strip()) or (req.user_id or "").endswith("@g.us"))
    text_lower = (req.message or "").lower().strip()
    grp_lower = (req.group_name or "").lower()

    is_ghs_group = any(k in grp_lower for k in GHS_GROUP_KEYWORDS)
    is_hasanah_cmd = any(k in text_lower for k in HASANAH_EXPLICIT_TRIGGERS)
    is_ghs_passthrough = any(text_lower.startswith(p) for p in GHS_PASSTHROUGH_PREFIXES)
    is_ghs_private_cmd = any(text_lower.startswith(p) for p in GHS_PRIVATE_CMD_PREFIXES)

    if not (is_hasanah_cmd or is_ghs_passthrough or (is_group and is_ghs_group) or (not is_group and is_ghs_private_cmd)):
        return None

    print(f"[Hasanah/Dispatcher] 🏡 Routing GHS/HasanahBot message from {sender_phone} to GHS Backend Port 8088")
    try:
        clean_phone = (
            sender_phone.replace("@c.us", "")
            .replace("@s.whatsapp.net", "")
            .replace("@lid", "")
            .replace("+", "")
            .strip()
        )
        # Normalisasi WhatsApp LID Bang Wawan Keamanan & Sampah ke nomor kanoniknya
        if clean_phone == "247871219699963":
            clean_phone = "6288294969615"

        payload_ghs = {
            "sender": clean_phone,
            "is_group": is_group,
            "group_id": req.user_id if is_group else None,
            "group_name": req.group_name,
            "text": req.message,
            "image_url": req.media_path,
            "caption": req.message,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp_ghs = await client.post(
                f"{GHS_BACKEND_URL}/api/satria/webhook/incoming",
                json=payload_ghs,
                headers={
                    "x-webhook-secret": os.getenv("WEBHOOK_SECRET")
                    or os.getenv("MCP_WEBHOOK_SECRET")
                    or ""
                },
            )
            if resp_ghs.status_code == 200:
                ghs_data = resp_ghs.json()
                action_ghs = ghs_data.get("action")
                reply = ghs_data.get("reply") or ghs_data.get("message")
                if action_ghs == "IGNORED":
                    return ""
                # Jika action == "ACK" (pesan percakapan bebas di Japri), lanjutkan ke Hasanah MAF
                if reply and action_ghs != "ACK":
                    return reply
    except Exception as ghs_err:
        print(f"[Hasanah/Dispatcher] ⚠️ Gagal menghubungi Backend GHS Port 8088: {ghs_err}")

    return None


async def handle_hasanah_request(req: Any, timeout_sec: float = 38.0) -> str:
    """
    Handler utama Sub-Modul Hasanah Bot:
    1. Coba eksekusi command deterministik di Backend GHS Port 8088.
    2. Bila menu-only aktif (Japri), teks bebas diabaikan tanpa memanggil LLM.
    3. Jika bukan command deterministik (atau di-ACK), jalankan MAF Workflow Hasanah Bot.
    """
    backend_reply = await dispatch_to_ghs_backend(req)
    if backend_reply is not None:
        return backend_reply

    is_group = _is_group_request(req)
    media_path = getattr(req, "media_path", None)
    if menu_only_applies(is_group) and not media_path:
        sender = getattr(req, "sender_id", None) or getattr(req, "user_id", "unknown")
        if is_menu_command(req.message):
            # Command menu valid tetapi GHS tidak membalas (mis. layanan mati).
            # Jangan lempar ke LLM agar tidak ada jawaban bebas/halusinasi.
            print(f"[Hasanah/MenuOnly] ⚠️ Menu tidak tersedia untuk {sender}")
            return PESAN_MENU_TIDAK_TERSEDIA
        print(f"[Hasanah/MenuOnly] ⏭️ Menyembunyikan teks bebas Japri dari {sender}")
        return ""

    return await asyncio.wait_for(
        run_hasanah_orchestrator(
            user_id=req.user_id,
            platform=req.platform,
            message=req.message,
            sender_id=req.sender_id,
            sender_name=req.sender_name,
            group_name=req.group_name,
            history=req.history,
            conversation_id=req.request_id,
        ),
        timeout=timeout_sec,
    )
