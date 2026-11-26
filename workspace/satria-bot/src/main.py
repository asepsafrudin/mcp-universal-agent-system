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
from handlers.ula_discovery_handler import try_handle_ula_reply, ula_discovery_ready
from memory_manager import satria_memory
from routers import chat_router, sandbox_router, tor_router
from routers.common import accepted_secrets, secret_valid
from sandbox_executor import SatriaSandboxExecutor
from webhook_guard import WebhookGuard
from whatsapp_client import satria_wa_client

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

# S1-8: penjaga laju & idempotensi webhook (in-memory per proses).
_WEBHOOK_GUARD = WebhookGuard.from_env()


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

def _cors_origins() -> list[str]:
    """Allowlist origin eksplisit untuk webhook/akses (S1-6).

    ``SATRIA_CORS_ORIGINS`` (dipisah koma) menimpa default. Wildcard ``*``
    selalu dibuang agar konfigurasi tidak pernah kembali ke mode terbuka.
    """
    raw = os.getenv("SATRIA_CORS_ORIGINS", "")
    candidates = [item.strip() for item in raw.split(",") if item.strip()] if raw.strip() else [
        "http://127.0.0.1:8105",
        "http://localhost:8105",
        "https://satria.supd2.net",
    ]
    return [origin for origin in candidates if "*" not in origin]


def _cors_allow_credentials() -> bool:
    return os.getenv("SATRIA_CORS_ALLOW_CREDENTIALS", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


# Integrasi Frontend Studio & Akses Lintas Asal (CORS) (doc 07 Fase 3)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=_cors_allow_credentials(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=[
        "authorization",
        "content-type",
        "x-admin-token",
        "x-webhook-secret",
        "x-request-id",
    ],
    max_age=600,
)

# Registrasi Router Modular (Audit Fase 2 §4.5)
app.include_router(sandbox_router)
app.include_router(chat_router)
app.include_router(tor_router)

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

    Mode shadow: proxy ke ai-orchestrator, lalu observasi di background.
    """
    if not secret_valid(x_webhook_secret):
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    allowed, reason = _WEBHOOK_GUARD.check(payload.user_id, payload.request_id)
    if not allowed:
        if reason == "duplicate":
            if _WEBHOOK_GUARD.dedup_mode == "reject":
                raise HTTPException(status_code=409, detail="request_id duplikat")
            return JSONResponse(
                status_code=200,
                content={"status": "duplicate_ignored", "request_id": payload.request_id},
            )
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak permintaan webhook; coba lagi nanti.",
            headers={"Retry-After": str(int(_WEBHOOK_GUARD.window_seconds))},
        )

    ula_result = await try_handle_ula_reply(payload, satria_wa_client)
    if ula_result is not None:
        return JSONResponse(status_code=200, content=ula_result)

    client = get_http_client()
    body = payload.model_dump(exclude_none=False)
    started = time.perf_counter()
    try:
        resp = await client.post(UPSTREAM_URL, json=body, headers={"X-Webhook-Secret": x_webhook_secret})
    except httpx.HTTPError as exc:
        latency = (time.perf_counter() - started) * 1000
        logger.error("[%s] Upstream tidak terjangkau: %s", payload.request_id, exc)
        background_tasks.add_task(shadow_observe, payload, 502, latency)
        return JSONResponse(
            status_code=502,
            content={"status": "error", "detail": "Upstream orchestrator tidak terjangkau"},
        )

    latency = (time.perf_counter() - started) * 1000
    background_tasks.add_task(shadow_observe, payload, resp.status_code, latency)
    try:
        content = resp.json()
    except ValueError:
        content = {"status": "upstream_non_json", "body": resp.text[:500]}
    return JSONResponse(status_code=resp.status_code, content=content)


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
    ltm_active = satria_memory.ensure_ready()
    return {
        "status": "ok",
        "agent": "satria_cognitive_hub",
        "mode": SATRIA_MODE,
        "upstream": UPSTREAM_URL,
        "upstream_reachable": upstream_ok,
        # S2-7: laporkan transport nyata agar tidak ada klaim sehat yang palsu.
        "ltm_transport": "direct_sqlite",
        "ltm_namespace": satria_memory.namespace,
        "ltm_active": ltm_active,
        "ltm_degraded": not ltm_active,
        "ocr_endpoint": satria_ocr.ocr_endpoint_id,
        "ocr_active": satria_ocr.ensure_ready(),
        "outbound_gateway": satria_wa_client.gateway_url,
        "outbound_active": bool(outbound.get("reachable")),
        "ula_discovery_active": ula_discovery_ready(),
        "sandbox_active": hasattr(SatriaSandboxExecutor, "execute_command_stream"),
        "sandbox_tiers": ["tier1_virtualenv", "streaming_shell"],
        "webhook_guard": _WEBHOOK_GUARD.stats(),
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
