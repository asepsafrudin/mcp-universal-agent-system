"""Satria Cognitive Webhook — Layer 5 (Orchestration).

Webhook asinkron penghubung WA Baileys (services/whatsapp-bot-ai) ke ekosistem
MCP Legal Agent, mengikuti pola migrasi Strangler Fig.

Mode operasi (env SATRIA_MODE):
  - "shadow" (satu-satunya mode saat ini):
      Payload dari Baileys divalidasi lalu DITERUSKAN apa adanya ke
      ai-orchestrator produksi (SATRIA_UPSTREAM_URL, default :8001/api/v1/chat).
      Balasan ke pengguna tetap dikirim oleh ai-orchestrator, sehingga perilaku
      produksi tidak berubah. Secara paralel (background task), Satria
      mengklasifikasikan intent dan mencatat event ke JSONL untuk observasi
      sebelum cutover.

Port: 8105 (terdaftar di config/port-registry.json), bind 127.0.0.1.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap_path import ensure_paths

ensure_paths()  # MCP_ROOT + core/mcp-unified (audit P0-2)
from handlers.ocr_handler import satria_ocr
from handlers.shadow_observer import init_shadow_storage, shadow_observe
from memory_manager import satria_memory
from routers import chat_router, sandbox_router, tor_router, studio_router
from routers.common import accepted_secrets, secret_valid
from sandbox_executor import SatriaSandboxExecutor
from whatsapp_client import satria_wa_client
from whatsapp_decision_guard import satria_decision_guard
from maf_dispatcher import satria_maf_dispatcher
from handoff_manager import satria_handoff_manager
from track_hitl import (
    TRACK_HITL_TTL_SEC,
    build_track_choices,
    detect_track_ambiguity,
    track_hitl_enabled,
)
from quick_actions import (
    QUICK_ACTION_TTL_SEC,
    STUDIO_SERVER,
    build_quick_actions,
    quick_actions_poll_enabled,
    should_offer_quick_actions,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("satria_orchestrator")

# ---------------------------------------------------------------------------
# Konfigurasi (dimuat dari env; sumber: config/env/.env.core & .env.messaging)
# ---------------------------------------------------------------------------
SUPPORTED_MODES = {"shadow"}
SATRIA_MODE = os.getenv("SATRIA_MODE", "shadow").strip().lower()
SATRIA_HOST = os.getenv("SATRIA_HOST", "127.0.0.1")
SATRIA_PORT = int(os.getenv("SATRIA_PORT", "8105"))
UPSTREAM_URL = os.getenv("SATRIA_UPSTREAM_URL", "http://127.0.0.1:8001/api/v1/chat")
UPSTREAM_TIMEOUT = float(os.getenv("SATRIA_UPSTREAM_TIMEOUT", "12"))  # < timeout Baileys 15s


# ---------------------------------------------------------------------------
# Skema payload — selaras dengan axios.post di services/whatsapp-bot-ai/index.js
# ---------------------------------------------------------------------------
class WaPayload(BaseModel):
    model_config = ConfigDict(extra="allow")  # field baru dari Baileys tetap diteruskan

    platform: str = "whatsapp"
    user_id: str = Field(..., min_length=1, max_length=256)
    message: str = Field("", max_length=65536)
    webhook_url: str | None = None
    sender_id: str | None = None
    sender_name: str | None = "Anonim"
    group_name: str | None = None
    history: Any | None = None
    request_id: str | None = None
    media_path: str | None = None
    file_name: str | None = None


# ---------------------------------------------------------------------------
# Aplikasi & Lifecycle
# ---------------------------------------------------------------------------
_http: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    """Ambil HTTP client bersama atau inisialisasi bila belum ada/tutup."""
    global _http
    if _http is None or _http.is_closed:
        _http = httpx.AsyncClient(timeout=UPSTREAM_TIMEOUT)
    return _http


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Kelola siklus hidup HTTP client upstream & direktori log shadow."""
    client = get_http_client()
    log_path = init_shadow_storage()
    logger.info("Satria siap | mode=%s | upstream=%s | log=%s", SATRIA_MODE, UPSTREAM_URL, log_path)
    try:
        yield
    finally:
        await client.aclose()


app = FastAPI(
    title="Satria Cognitive Webhook",
    description="Webhook asinkron penghubung WA Baileys ke MCP Legal Agent (mode shadow)",
    version="2.2.0",
    lifespan=lifespan,
)

# Integrasi Frontend Studio & Akses Lintas Asal (CORS) (doc 07 Fase 3)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registrasi Router Modular (Audit Fase 2 §4.5)
app.include_router(sandbox_router)
app.include_router(chat_router)
app.include_router(tor_router)
app.include_router(studio_router)

# TASK-273: akses web (fitur di balik flag; perilaku produksi tidak berubah)
if os.getenv("SATRIA_ACCESS_V2", "0") == "1":
    from routers.access import router as access_router

    app.include_router(access_router)


@app.post("/webhook/wa")
async def wa_webhook(
    payload: WaPayload,
    background_tasks: BackgroundTasks,
    x_webhook_secret: str | None = Header(None),
):
    """Endpoint yang ditembak Baileys.

    Mengintegrasikan Satria Decision Guard (Layer 5 HITL & Document Triage).
    Mode shadow: proxy ke ai-orchestrator, lalu observasi di background.
    """
    if not secret_valid(x_webhook_secret):
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    # 1. Evaluasi Pesan Masuk dengan Decision Guard (Layer 5)
    triage_res = satria_decision_guard.verify_and_triage(
        user_id=payload.user_id,
        message=payload.message,
        media_path=payload.media_path,
        file_name=getattr(payload, "file_name", None),
    )

    # Kasus A: Butuh Konfirmasi / Pilihan Interaktif (Ambiguitas, Risiko Kritis, atau Berkas Tanpa Caption)
    if triage_res.get("action") == "PROMPT_HITL":
        logger.info(
            "[%s] Triage HITL terpicu untuk user=%s | risk=%s | is_doc=%s",
            payload.request_id,
            payload.user_id,
            triage_res.get("risk_level"),
            triage_res.get("is_document_triage", False),
        )
        # Kirim WhatsApp Native Poll + pesan interaktif langsung ke pengguna
        await satria_wa_client.send_message(
            user_id=payload.user_id,
            message=triage_res.get("formatted_text", ""),
            poll=triage_res.get("poll"),
            request_id=payload.request_id,
        )
        return JSONResponse(
            status_code=200,
            content={
                "status": "hitl_prompted",
                "poll_sent": True,
                "is_document_triage": triage_res.get("is_document_triage", False),
            },
        )

    # Kasus B: Pengguna Membatalkan Pilihan Tertunda (Opsi 0 / Batal)
    if triage_res.get("action") == "CANCELLED":
        logger.info("[%s] HITL dibatalkan oleh user=%s", payload.request_id, payload.user_id)
        await satria_wa_client.send_message(
            user_id=payload.user_id,
            message=triage_res.get("message", "Aksi dibatalkan."),
            request_id=payload.request_id,
        )
        return JSONResponse(
            status_code=200,
            content={"status": "cancelled", "message": triage_res.get("message")},
        )

    # Kasus B2: Pengguna Menutup Konteks Dokumen Aktif
    if triage_res.get("action") == "DOC_CONTEXT_CLEARED":
        logger.info("[%s] Konteks dokumen aktif ditutup oleh user=%s", payload.request_id, payload.user_id)
        await satria_wa_client.send_message(
            user_id=payload.user_id,
            message=triage_res.get("message", "Konteks dokumen aktif telah ditutup."),
            request_id=payload.request_id,
        )
        return JSONResponse(
            status_code=200,
            content={"status": "doc_cleared", "message": triage_res.get("message")},
        )

    # Kasus B3: Perintah Terlarang Mutlak (Sudo / Invariant Guard)
    if triage_res.get("action") == "BLOCKED":
        logger.warning(
            "[%s] Perintah diblokir untuk user=%s: %s",
            payload.request_id,
            payload.user_id,
            triage_res.get("message"),
        )
        await satria_wa_client.send_message(
            user_id=payload.user_id,
            message=triage_res.get("message", "Perintah tidak diizinkan oleh kebijakan keamanan."),
            request_id=payload.request_id,
        )
        return JSONResponse(
            status_code=403,
            content={"status": "blocked", "message": triage_res.get("message")},
        )

    forced_track: str | None = None

    # Kasus C: Pengguna Mengonfirmasi Pilihan Tertunda (Misal memilih 1..4)
    if triage_res.get("action") == "CONFIRMED":
        logger.info(
            "[%s] HITL dikonfirmasi oleh user=%s ➔ target=%s",
            payload.request_id,
            payload.user_id,
            triage_res.get("target_label"),
        )
        # Quick Action: Buka Web Studio → buat Magic Link dari balasan terakhir, tanpa panggil MAF
        if triage_res.get("target_server") == STUDIO_SERVER:
            studio_text = triage_res.get("handoff_content") or ""
            try:
                handoff = satria_handoff_manager.create_session(
                    user_id=payload.user_id,
                    content=studio_text,
                    title="Telaah Regulasi & Kebijakan SATRIA",
                    metadata={
                        "request_id": payload.request_id,
                        "sender_name": getattr(payload, "user_name", None),
                    },
                )
                link_msg = (
                    f"🔗 *Web Studio siap:*\n{handoff['url']}\n"
                    f"_(Tautan aman sesi aktif selama 30 menit)_"
                )
            except Exception as handoff_err:
                logger.warning(f"[QuickAction] Gagal membuat magic link: {handoff_err}")
                link_msg = "Maaf, tautan Web Studio belum dapat dibuat. Silakan coba lagi."
            await satria_wa_client.send_message(
                user_id=payload.user_id, message=link_msg, request_id=payload.request_id
            )
            return JSONResponse(status_code=200, content={"status": "quick_action_studio"})

        forced_track = triage_res.get("track")
        # Suntikkan action_prompt yang tervalidasi dan lampirkan kembali media_path
        action_prompt = triage_res.get("action_prompt") or triage_res.get("original_task") or payload.message
        payload.message = action_prompt
        if triage_res.get("media_path"):
            payload.media_path = triage_res.get("media_path")
            if not getattr(payload, "file_name", None) and triage_res.get("file_name"):
                payload.file_name = triage_res.get("file_name")

    # Kasus D: Pertanyaan Lanjutan Multi-Turn terhadap Dokumen Aktif
    if triage_res.get("is_multi_turn_doc"):
        if not payload.media_path and triage_res.get("media_path"):
            payload.media_path = triage_res.get("media_path")
            if not getattr(payload, "file_name", None) and triage_res.get("file_name"):
                payload.file_name = triage_res.get("file_name")
        logger.info(
            "[%s] Multi-turn dokumen aktif untuk user=%s ➔ lampirkan %s (%s)",
            payload.request_id,
            payload.user_id,
            payload.media_path,
            triage_res.get("file_name"),
        )

    # Kasus E: Ambiguitas Track A vs B → tanya pengguna (HITL) sebelum memanggil MAF
    if (
        track_hitl_enabled()
        and forced_track is None
        and triage_res.get("action") != "CONFIRMED"
        and not payload.media_path
        and not triage_res.get("is_multi_turn_doc")
        and not satria_decision_guard.has_pending_choice(payload.user_id)
    ):
        ambiguity = detect_track_ambiguity(payload.message)
        if ambiguity:
            tc = build_track_choices(payload.message)
            if satria_decision_guard.register_track_choice(
                user_id=payload.user_id,
                choices=tc["choices"],
                poll_values=tc["poll_values"],
                original_message=payload.message,
                ttl_seconds=TRACK_HITL_TTL_SEC,
            ):
                logger.info(
                    "[%s] Ambiguitas track %s untuk user=%s → HITL",
                    payload.request_id, ambiguity["scores"], payload.user_id,
                )
                await satria_wa_client.send_message(
                    user_id=payload.user_id, message=tc["text"], request_id=payload.request_id
                )
                await satria_wa_client.send_message(
                    user_id=payload.user_id,
                    message="",
                    poll=tc["poll"],
                    request_id=f"{payload.request_id}_track",
                )
                return JSONResponse(
                    status_code=200,
                    content={"status": "hitl_prompted", "poll_sent": True, "track_choice": True},
                )

    # 2. Eksekusi Kognitif melalui Satria MAF Dispatcher (In-Process MAF Native / Fallback Proxy)
    client = get_http_client()
    started = time.perf_counter()
    content = await satria_maf_dispatcher.dispatch(
        user_id=payload.user_id,
        message=payload.message,
        user_name=getattr(payload, "user_name", None),
        media_path=payload.media_path,
        file_name=getattr(payload, "file_name", None),
        request_id=payload.request_id,
        x_webhook_secret=x_webhook_secret,
        http_client=client,
        forced_track=forced_track,
    )
    latency = (time.perf_counter() - started) * 1000
    status_code = 200 if content.get("status") != "error" else 502

    # Kirim balasan outbound ke WhatsApp via Baileys bila diproses langsung oleh MAF Native
    if content.get("engine") == "maf_native" and content.get("reply"):
        reply_msg = content["reply"]
        raw_text = content.get("raw_text") or reply_msg

        # Omnichannel Handoff (TASK-303): Generate Magic Link jika telaah komprehensif
        is_error = "Mohon maaf" in raw_text and ("kendala" in raw_text or "lonjakan" in raw_text)
        if (not is_error) and (len(raw_text) > 400 or content.get("executive_summary")):
            try:
                handoff = satria_handoff_manager.create_session(
                    user_id=payload.user_id,
                    content=raw_text,
                    session_id=content.get("session_id"),
                    title="Telaah Regulasi & Kebijakan SATRIA",
                    track=content.get("track"),
                    intent=content.get("intent"),
                    persona_used=content.get("persona_used"),
                    metadata={
                        "request_id": payload.request_id,
                        "sender_name": getattr(payload, "user_name", None),
                    },
                )
                reply_msg += (
                    f"\n\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🔗 *Buka Telaah Lengkap & Tabel Interaktif di Web Studio:*\n"
                    f"{handoff['url']}\n"
                    f"_(Tautan aman sesi aktif selama 30 menit)_"
                )
            except Exception as handoff_err:
                logger.warning(f"[Handoff] Gagal membuat magic link: {handoff_err}")

        # Quick Actions (menu aksi cepat bernomor; Poll opsional)
        qa = None
        if should_offer_quick_actions(
            raw_text, is_error, satria_decision_guard.has_pending_choice(payload.user_id)
        ):
            qa = build_quick_actions(raw_text, include_studio_link="Web Studio:*" not in reply_msg)
            if satria_decision_guard.register_quick_actions(
                user_id=payload.user_id,
                choices=qa["choices"],
                poll_values=qa["poll"]["values"],
                ttl_seconds=QUICK_ACTION_TTL_SEC,
            ):
                reply_msg += "\n" + qa["footer"]
            else:
                qa = None

        await satria_wa_client.send_message(
            user_id=payload.user_id,
            message=reply_msg,
            request_id=payload.request_id,
        )
        if qa and quick_actions_poll_enabled():
            await satria_wa_client.send_message(
                user_id=payload.user_id,
                message="",
                poll=qa["poll"],
                request_id=f"{payload.request_id}_qa",
            )

    background_tasks.add_task(shadow_observe, payload, status_code, latency)
    return JSONResponse(status_code=status_code, content=content)


@app.get("/health")
async def health_check():
    """Health check dinamis (audit P0-1): setiap flag dihitung dari kondisi nyata,

    bukan literal — kegagalan LTM/OCR/outbound harus terlihat di sini.
    """
    client = get_http_client()

    async def _probe_upstream() -> bool:
        try:
            base = UPSTREAM_URL.split("/api/")[0]
            r = await client.get(f"{base}/health", timeout=3)
            return r.status_code < 500
        except Exception:
            return False

    upstream_ok, outbound = await asyncio.gather(
        _probe_upstream(),
        satria_wa_client.check_gateway_health(),
    )
    return {
        "status": "ok",
        "agent": "satria_cognitive_hub",
        "mode": SATRIA_MODE,
        "backend_engine": satria_maf_dispatcher.engine_mode,
        "maf_engine_active": satria_maf_dispatcher.is_maf_active,
        "upstream": UPSTREAM_URL,
        "upstream_reachable": upstream_ok,
        "ltm_namespace": satria_memory.namespace,
        "ltm_active": satria_memory.ensure_ready(),
        "ocr_endpoint": satria_ocr.ocr_endpoint_id,
        "ocr_active": satria_ocr.ensure_ready(),
        "outbound_gateway": satria_wa_client.gateway_url,
        "outbound_active": bool(outbound.get("reachable")),
        "sandbox_active": hasattr(SatriaSandboxExecutor, "execute_command_stream"),
        "sandbox_tiers": ["tier1_virtualenv", "streaming_shell"],
    }


def _preflight() -> None:
    if SATRIA_MODE not in SUPPORTED_MODES:
        sys.exit(f"[Init] FATAL: SATRIA_MODE='{SATRIA_MODE}' tidak didukung. Pilihan: {sorted(SUPPORTED_MODES)}")
    if not accepted_secrets():
        sys.exit(
            "[Init] FATAL: WEBHOOK_SECRET / MCP_WEBHOOK_SECRET tidak diset. "
            "Source config/env/.env.core & .env.messaging terlebih dahulu."
        )


if __name__ == "__main__":
    _preflight()
    uvicorn.run(app, host=SATRIA_HOST, port=SATRIA_PORT, log_level="info")
