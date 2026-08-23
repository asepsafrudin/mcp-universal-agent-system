import os
import asyncio
import sys
import uuid
from pathlib import Path
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx

# Load env (TASK-047 + TASK-051 fix)
# Tambahkan parent dir ke sys.path agar 'scripts.load_env' bisa di-import
_mcp_root = Path('/home/aseps/MCP')
if str(_mcp_root) not in sys.path:
    sys.path.insert(0, str(_mcp_root))
from scripts.load_env import load_env
load_env()


def _webhook_secret():
    """TASK-051: WEBHOOK_SECRET bisa didefine sebagai MCP_WEBHOOK_SECRET (konvensi baru)
    atau WEBHOOK_SECRET (legacy). Kode ini handle keduanya."""
    return os.getenv("MCP_WEBHOOK_SECRET") or os.getenv("WEBHOOK_SECRET")

# =============================================================================
# PATCH STABILITAS P1 (2026-07-19):
# - ORCHESTRATOR_TIMEOUT_SEC: batas waktu maksimal pipeline LangGraph per pesan.
# - WEBHOOK_MAX_RETRY: jumlah percobaan kirim balasan ke webhook bot.
# - MCP_INIT_OK / MCP_INIT_ERROR: status init MCP untuk deep /health.
# =============================================================================
ORCHESTRATOR_TIMEOUT_SEC = float(os.getenv("ORCHESTRATOR_TIMEOUT_SEC", "90"))
WEBHOOK_MAX_RETRY = int(os.getenv("WEBHOOK_MAX_RETRY", "3"))
MCP_INIT_OK = False
MCP_INIT_ERROR = None

app = FastAPI(title="Unified AI Backend (MCP)")

@app.on_event("startup")
async def startup_event():
    global MCP_INIT_OK, MCP_INIT_ERROR
    import sys
    import logging
    mcp_unified_path = "/home/aseps/MCP/core/mcp-unified"
    if mcp_unified_path not in sys.path:
        sys.path.insert(0, mcp_unified_path)
    print("[MCP Unified] Initializing ALL MCP tools inside AI Orchestrator...")
    try:
        from core.bootstrap import initialize_all_components
        await initialize_all_components()
        MCP_INIT_OK = True
        print("[MCP Unified] MCP tools initialized!")
    except Exception as e:
        MCP_INIT_ERROR = str(e)
        print(f"[MCP Unified] Error initializing tools: {e}")

from typing import Optional

class ChatRequest(BaseModel):
    platform: str # "telegram" or "whatsapp"
    user_id: str
    message: str
    webhook_url: str
    sender_id: Optional[str] = None
    sender_name: Optional[str] = None
    group_name: Optional[str] = None
    # TASK-047 Fase 1a: history dari Recent Conversation Memory (whatsapp-bot-ai)
    # Format: [{role: 'user'|'assistant'|'system', content: str}, ...]
    # Optional: jika None, fallback ke behavior stateless (hanya mengandalkan checkpoint).
    history: Optional[list] = None
    # TASK-050 Fase 1d: request_id (UUID) untuk idempotency round-trip ke webhook response.
    # Bot generate saat terima pesan user, echo ini di response webhook agar bot bisa
    # gunakan sebagai externalMessageId untuk saveAssistantResponse (dedup jika retry).
    request_id: Optional[str] = None
    context: Optional[str] = None

from graph import run_orchestrator, generate_briefing

# TASK-055 Fase 2: helper untuk /memory/extract
from memory_extract import extract_facts_from_history, generate_embedding_for_text


class ExtractRequest(BaseModel):
    """TASK-055 (Fase 2): Payload untuk /api/v1/memory/extract.
    Bot (whatsapp-bot-ai) panggil endpoint ini dengan chat history user.
    Orchestrator extract durable facts via LLM, embed via Ollama, simpan ke
    whatsapp_bot.memories (memory_type='durable')."""
    scope_type: str  # 'personal' | 'group'
    scope_id: str    # JID
    history: list    # [{role, content}, ...]  (max 20 turns)
    min_confidence: float = 0.6
    dry_run: bool = False


async def _run_orchestrator_for_request(req: ChatRequest) -> str:
    """
    TASK-120: Helper bersama untuk menjalankan LangGraph dan menghasilkan response_text.
    Digunakan oleh process_ai_task (async background) maupun process_ai_task_sync.
    """
    print(f"[{req.platform.upper()}] Processing message from {req.user_id}: {req.message}")
    history_len = len(req.history) if req.history else 0
    print(f"[{req.platform.upper()}] TASK-047: history length = {history_len} turns")

    try:
        response_text = await asyncio.wait_for(
            run_orchestrator(
                req.user_id,
                req.platform,
                req.message,
                sender_id=req.sender_id,
                sender_name=req.sender_name,
                group_name=req.group_name,
                history=req.history,  # TASK-047: pass history dari whatsapp-bot-ai memory
                conversation_id=req.request_id,  # TASK-050: request_id sebagai conversation_id
            ),
            timeout=ORCHESTRATOR_TIMEOUT_SEC,
        )
    except asyncio.TimeoutError:
        print(f"[{req.platform.upper()}] ⏱️ Orchestrator TIMEOUT {ORCHESTRATOR_TIMEOUT_SEC}s (request_id={req.request_id})")
        response_text = "⚠️ Maaf, permintaan Anda memakan waktu terlalu lama. Coba lagi dengan pertanyaan yang lebih singkat."
    except Exception as e:
        print(f"[{req.platform.upper()}] ❌ Orchestrator error (request_id={req.request_id}): {e!r}")
        response_text = "⚠️ Maaf, terjadi gangguan saat memproses pesan Anda. Silakan coba lagi."

    if not response_text:
        response_text = "⚠️ Maaf, saya tidak mendapatkan jawaban. Silakan coba lagi."

    print(f"[DEBUG RESPONSE] Isi balasan AI: {response_text[:200]}...")
    return response_text


async def process_ai_task(req: ChatRequest):
    """
    Background task: LangGraph Orchestrator
    This acts as the main kitchen/brain for processing requests asynchronously.

    PATCH STABILITAS P1:
    - run_orchestrator dibatasi asyncio.wait_for (ORCHESTRATOR_TIMEOUT_SEC).
    - SEMUA exception ditangkap dan SELALU menghasilkan balasan ke user
      (tidak ada lagi kegagalan diam-diam: ack "Sedang memproses..." menggantung).
    """
    response_text = await _run_orchestrator_for_request(req)
    # Send back to Client (dengan retry)
    await _deliver_response_with_retry(req, response_text)


async def process_ai_task_sync(req: ChatRequest) -> str:
    """
    TASK-120: Synchronous variant for IDE/agent callers.
    Runs LangGraph and returns the response text directly WITHOUT webhook delivery.
    """
    return await _run_orchestrator_for_request(req)


async def _deliver_response_with_retry(req: ChatRequest, response_text: str):
    """Kirim balasan ke platform dengan retry + exponential backoff.

    PATCH STABILITAS P1: sebelumnya hanya 1x percobaan — jika bot webhook sedang
    restart/reconnect, balasan hilang permanen dan user tidak menerima apa pun.
    """
    last_err = None
    for attempt in range(1, WEBHOOK_MAX_RETRY + 1):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if req.platform == "telegram":
                    # req.webhook_url contains the message_id to edit
                    TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
                    tg_url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/editMessageText"
                    tg_payload = {
                        "chat_id": req.user_id,
                        "message_id": int(req.webhook_url),
                        "text": response_text,
                        "parse_mode": "HTML"
                    }
                    res = await client.post(tg_url, json=tg_payload)
                    res.raise_for_status()
                    print(f"[TELEGRAM] Response sent, status: {res.status_code}")
                    return

                elif req.platform == "whatsapp":
                    # Normal webhook — TASK-050: echo request_id untuk idempotency
                    webhook_payload = {
                        "user_id": req.user_id,
                        "response": response_text,
                        "status": "success",
                    }
                    if req.request_id:
                        webhook_payload["request_id"] = req.request_id
                    if req.sender_id:
                        webhook_payload["sender_id"] = req.sender_id
                    res = await client.post(
                        req.webhook_url,
                        json=webhook_payload,
                        headers={"X-Webhook-Secret": _webhook_secret()},
                    )
                    res.raise_for_status()
                    print(f"[WHATSAPP] Webhook sent, status: {res.status_code} (request_id={req.request_id})")
                    return
                else:
                    print(f"[{req.platform.upper()}] Platform tidak dikenal, skip delivery.")
                    return
        except Exception as e:
            last_err = e
            print(f"[{req.platform.upper()}] ⚠️ Delivery attempt {attempt}/{WEBHOOK_MAX_RETRY} gagal: {e}")
            if attempt < WEBHOOK_MAX_RETRY:
                await asyncio.sleep(2 ** attempt)  # backoff: 2s, 4s, ...

    # Semua percobaan gagal — log keras agar mudah dideteksi di journal
    print(f"[{req.platform.upper()}] ❌ DELIVERY FAILED TOTAL ke {req.webhook_url} "
          f"(request_id={req.request_id}, user={req.user_id}): {last_err!r}")


@app.post("/api/v1/chat")
async def chat_endpoint(req: ChatRequest, background_tasks: BackgroundTasks, x_webhook_secret: str = Header(None)):
    """
    Entrypoint for all platforms (Telegram/WhatsApp)
    Returns instantly, processing happens in background.
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    # TASK-050 + verifikasi Ronde-4: pastikan conversation_id selalu terisi
    # agar token_usage.task_id memiliki nilai yang bermakna untuk observability.
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
        print(f"[MAIN] Generated request_id={req.request_id} untuk {req.platform}/{req.user_id}")

    background_tasks.add_task(process_ai_task, req)
    return {"status": "queued", "message": "Pesan diterima, sedang diproses di dapur AI."}

@app.post("/api/v1/chat/sync")
async def chat_sync_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """
    TASK-120: Synchronous entrypoint for Agentic IDE (Cline/Kimi).
    Runs the LangGraph orchestrator inline and returns the response directly.
    Does NOT trigger webhook delivery — caller receives the response in the HTTP body.
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    if not req.request_id:
        req.request_id = str(uuid.uuid4())
        print(f"[MAIN/SYNC] Generated request_id={req.request_id} untuk {req.platform}/{req.user_id}")

    response_text = await process_ai_task_sync(req)
    return {
        "status": "ok",
        "response": response_text,
        "request_id": req.request_id,
    }

@app.get("/health")
async def health_check():
    """PATCH STABILITAS P1: deep health check.

    Sebelumnya selalu return ok — service terlihat hidup padahal tidak mampu
    merespons (API key kosong / init MCP gagal). Kini return 503 saat degraded
    agar monitoring (dan start-whatsapp-bot.sh) bisa mendeteksi.
    """
    groq_ok = bool(
        os.getenv("GROQ_API_KEY")
        or os.getenv("GROQ_API_KEY_BOT_WHATSAPP")
        or os.getenv("GROQ_API_KEY_BOT_TELEGRAM")
    )
    checks = {
        "groq_api_key": groq_ok,
        "mcp_init": MCP_INIT_OK,
        "webhook_secret_set": bool(_webhook_secret()),
    }
    healthy = all(checks.values())
    payload = {"status": "ok" if healthy else "degraded", "service": "Unified AI Orchestrator", "checks": checks}
    if MCP_INIT_ERROR:
        payload["mcp_init_error"] = MCP_INIT_ERROR
    return JSONResponse(status_code=200 if healthy else 503, content=payload)


@app.post("/api/v1/briefing")
async def briefing_endpoint(req: ChatRequest, background_tasks: BackgroundTasks, x_webhook_secret: str = Header(None)):
    """
    Endpoint khusus untuk generate & mengirim briefing pagi.
    Menerima payload dengan webhook_url, lalu mengirim hasil ke Node.js webhook.
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    background_tasks.add_task(process_briefing_task, req)
    return {"status": "queued", "message": "Briefing pagi sedang diproses di dapur AI."}


async def process_briefing_task(req: ChatRequest):
    """
    Background task: generate konten briefing via LangGraph Orchestrator,
    lalu kirim kembali ke Node.js webhook.
    """
    print(f"[BRIEFING] Processing briefing for group: {req.user_id}")

    try:
        # Generate konten briefing dari ai-orchestrator (dengan timeout)
        response_text = await asyncio.wait_for(
            generate_briefing(context=req.context),
            timeout=ORCHESTRATOR_TIMEOUT_SEC,
        )
        print(f"[BRIEFING] Konten generated: {response_text[:200]}...")

        # Kirim balasan ke WhatsApp via webhook Node.js (dengan retry)
        await _deliver_response_with_retry(req, response_text)

    except asyncio.TimeoutError:
        print(f"[BRIEFING] ⏱️ Generate briefing TIMEOUT {ORCHESTRATOR_TIMEOUT_SEC}s")
    except Exception as e:
        print(f"[BRIEFING] Failed to process briefing: {e}")


@app.post("/api/v1/memory/extract")
async def memory_extract_endpoint(req: ExtractRequest, x_webhook_secret: str = Header(None)):
    """TASK-055 (Fase 2): Ekstrak durable facts dari chat history.

    Dipanggil oleh whatsapp-bot-ai via cron / on-demand setelah chat selesai.
    LLM (Groq) extract fakta → embed via Ollama → simpan ke whatsapp_bot.memories
    dengan memory_type='durable'.

    PATCH STABILITAS P1: httpx sinkron di dalam endpoint async diganti
    AsyncClient (sebelumnya mem-block event loop per fakta yang disimpan).

    Returns:
        {status, extracted_count, saved_count, facts: [...]}
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    if not req.history:
        return {"status": "noop", "extracted_count": 0, "saved_count": 0, "facts": []}

    try:
        # 1) Extract fakta via LLM
        facts = await extract_facts_from_history(
            history=req.history,
            min_confidence=req.min_confidence,
        )
        extracted_count = len(facts)
        saved_count = 0

        if req.dry_run:
            return {
                "status": "dry_run",
                "extracted_count": extracted_count,
                "saved_count": 0,
                "facts": facts,
            }

        # 2) Untuk setiap fakta: embed + simpan ke whatsapp_bot.memories via HTTP ke bot
        # (supaya consistency: ID & schema tetap di sisi bot; orchestrator tidak langsung
        #  akses DB schema whatsapp_bot.memories — sudah ada HTTP boundary)
        WHATSAPP_BOT_URL = os.getenv("WHATSAPP_BOT_URL", "http://localhost:3001")
        async with httpx.AsyncClient(timeout=10.0) as client:
            for fact in facts:
                try:
                    # Generate embedding via Ollama (atau fallback ke simple hash)
                    embedding = await generate_embedding_for_text(fact["content"])
                    # POST ke bot endpoint /memory/save_durable
                    resp = await client.post(
                        f"{WHATSAPP_BOT_URL}/memory/save_durable",
                        json={
                            "scope_type": req.scope_type,
                            "scope_id": req.scope_id,
                            "content": fact["content"],
                            "embedding": embedding,
                            "source_memory_ids": fact.get("source_turns", []),
                            "metadata": {
                                "extraction_method": "llm_groq",
                                "extraction_confidence": fact.get("confidence", 0.0),
                                "category": fact.get("category", "general"),
                            },
                        },
                        headers={"X-Webhook-Secret": _webhook_secret()},
                    )
                    if resp.status_code == 200:
                        saved_count += 1
                    else:
                        print(f"[memory/extract] save_durable HTTP {resp.status_code}: {resp.text[:200]}")
                except Exception as e:
                    print(f"[memory/extract] ❌ save_durable error: {e}")

        return {
            "status": "ok",
            "extracted_count": extracted_count,
            "saved_count": saved_count,
            "facts": facts,
        }
    except Exception as e:
        print(f"[memory/extract] ❌ error: {e}")
        raise HTTPException(status_code=500, detail=f"memory/extract failed: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
