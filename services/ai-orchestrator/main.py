import os
import asyncio
import sys
import time
import uuid
from pathlib import Path
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, Header, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import httpx

from shared.observability import orchestrator_metrics

# Load env (TASK-047 + TASK-051 fix)
# Tambahkan parent dir ke sys.path agar 'scripts.load_env' bisa di-import
_mcp_root = Path('/home/aseps/MCP')
if str(_mcp_root) not in sys.path:
    sys.path.insert(0, str(_mcp_root))
from scripts.load_env import load_env

# --------------------------------------------------------------------------------
# PII Sanitization Utilities
# --------------------------------------------------------------------------------
import re

def _sanitize_message(text: str) -> str:
    """Mask email addresses and phone numbers in the given text.
    Emails are replaced with ***@***.*** and phone numbers with ***-***-****.
    """
    if not text:
        return text
    # Mask emails
    email_pattern = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")
    text = email_pattern.sub("***@***.***", text)
    # Mask phone numbers (simple patterns of digits with separators)
    phone_pattern = re.compile(r"\b\d{2,4}[-\.\s]?\d{2,4}[-\.\s]?\d{2,4}\b")
    text = phone_pattern.sub("***-***-****", text)
    return text
load_env()


def _webhook_secret():
    """TASK-051: WEBHOOK_SECRET bisa didefine sebagai MCP_WEBHOOK_SECRET (konvensi baru)
    atau WEBHOOK_SECRET (legacy). Kode ini handle keduanya."""
    return os.getenv("MCP_WEBHOOK_SECRET") or os.getenv("WEBHOOK_SECRET")

# =============================================================================
# PATCH STABILITAS P1 (2026-07-19):
# - ORCHESTRATOR_TIMEOUT_SEC: batas waktu maksimal pipeline MAF per pesan.
# - WEBHOOK_MAX_RETRY: jumlah percobaan kirim balasan ke webhook bot.
# - MCP_BRIDGE_TOOLS / MCP_BRIDGE_ERROR: status discovery tool modular MCP
#   (mcp_bridge) untuk deep /health.
# =============================================================================
ORCHESTRATOR_TIMEOUT_SEC = float(os.getenv("ORCHESTRATOR_TIMEOUT_SEC", "38"))
WEBHOOK_MAX_EXTRACTED_CHARS = int(os.getenv("DOC_MAX_CHARS", "2000"))
WEBHOOK_MAX_RETRY = int(os.getenv("WEBHOOK_MAX_RETRY", "3"))
MCP_BRIDGE_TOOLS = 0
MCP_BRIDGE_ERROR = None

app = FastAPI(title="Unified AI Backend (MCP)")


def _configure_maf_logging() -> None:
    """TASK-355 Fase F: route logger `maf.*` ke berkas log observabilitas."""
    import logging
    from logging.handlers import RotatingFileHandler

    log_path = Path("/home/aseps/MCP/logs/mcp-orchestrator-server.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)

    maf_logger = logging.getLogger("maf")
    for handler in maf_logger.handlers:
        if getattr(handler, "baseFilename", "") == str(log_path):
            return

    handler = RotatingFileHandler(str(log_path), maxBytes=5_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    maf_logger.setLevel(logging.INFO)
    maf_logger.propagate = False
    maf_logger.addHandler(handler)
    maf_logger.info("MAF harness logging routed")


@app.on_event("startup")
async def startup_event():
    """TASK-355 Fase A: discovery tool modular via mcp_bridge (tanpa monolit mcp-unified)."""
    global MCP_BRIDGE_TOOLS, MCP_BRIDGE_ERROR
    _configure_maf_logging()
    print("[MCP Bridge] Initializing modular MCP tools inside AI Orchestrator...")
    try:
        from mcp_bridge import get_registered_tool_count
        MCP_BRIDGE_TOOLS = get_registered_tool_count()
        print(f"[MCP Bridge] Modular MCP tools discovered: {MCP_BRIDGE_TOOLS}")
    except Exception as e:
        MCP_BRIDGE_ERROR = str(e)
        print(f"[MCP Bridge] Error discovering modular tools: {e}")

from typing import Optional

class ChatRequest(BaseModel):
    platform: str # "telegram" or "whatsapp"
    user_id: str
    message: str
    webhook_url: str
    sender_id: Optional[str] = None
    sender_name: Optional[str] = None
    group_name: Optional[str] = None
    media_path: Optional[str] = None  # Berkas lampiran PDF/DOCX
    # TASK-047 Fase 1a: history dari Recent Conversation Memory (whatsapp-bot-ai)
    # Format: [{role: 'user'|'assistant'|'system', content: str}, ...]
    # Optional: jika None, fallback ke behavior stateless (hanya mengandalkan checkpoint).
    history: Optional[list] = None
    # TASK-050 Fase 1d: request_id (UUID) untuk idempotency round-trip ke webhook response.
    # Bot generate saat terima pesan user, echo ini di response webhook agar bot bisa
    # gunakan sebagai externalMessageId untuk saveAssistantResponse (dedup jika retry).
    request_id: Optional[str] = None
    context: Optional[str] = None
    document_path: Optional[str] = None
    document_name: Optional[str] = None
    document_mimetype: Optional[str] = None

class MenuCheckRequest(BaseModel):
    """Preflight gateway: keputusan supresi pesan Japri sebelum ACK/forward."""
    platform: str = "whatsapp"
    user_id: str
    sender_id: Optional[str] = None
    group_name: Optional[str] = None
    message: str = ""
    media_path: Optional[str] = None

from graph import run_orchestrator, generate_briefing
from submodules.hasanah.router import (
    evaluate_menu_check,
    handle_hasanah_request,
    is_hasanah_context,
)
from submodules.satria.router import handle_satria_request

# QUICK WIN #1: Import document intelligence pipeline
# Mengekstrak teks PDF/DOCX/XLSX dari media_path sebelum dikirim ke MAF Orchestrator.
from document_intelligence import enrich_message_with_document, MAX_DOC_SIZE
from loop_guard import backend_loop_guard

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


async def _run_orchestrator_for_request(req: ChatRequest, forced_submodule: Optional[str] = None) -> str:
    """
    Thin Ingress Dispatcher (Arsitektur Sub-Modul v2):
    1. Menjalankan Document Intelligence (bila ada media_path).
    2. Menentukan konteks domain secara deterministik dan mendelegasikan ke:
       - submodules.hasanah (Warga & Keamanan Perumahan GHS)
       - submodules.satria  (Kedinasan Ditjen Bina Bangda Kemendagri & Umum)
    """
    print(f"[{req.platform.upper()}] Processing message from {req.user_id}: {_sanitize_message(req.message)} (media_path={req.media_path})")
    history_len = len(req.history) if req.history else 0
    print(f"[{req.platform.upper()}] TASK-047: history length = {history_len} turns")

    if req.media_path:
        try:
            enriched_msg, _ = enrich_message_with_document(req.message, req.media_path)
            req = req.copy(update={"message": enriched_msg})
        except Exception as doc_err:
            print(f"[DocIntel] ⚠️ Error during document enrichment (non-fatal): {doc_err}")

    route_to_hasanah = (
        forced_submodule == "hasanah"
        or (
            forced_submodule != "satria"
            and is_hasanah_context(
                user_id=req.user_id,
                sender_id=req.sender_id,
                group_name=req.group_name,
                message=req.message,
                platform=req.platform,
            )
        )
    )

    if req.media_path and not route_to_hasanah:
        try:
            from shared.wa_upload_bridge import mirror_wa_media_to_user_uploads

            mirrored = mirror_wa_media_to_user_uploads(
                req.media_path,
                whatsapp_id=req.sender_id or req.user_id,
            )
            if mirrored is not None:
                print(f"[WA-Bridge] 📎 Lampiran disalin ke ruang kerja user: {mirrored.name}")
        except Exception as bridge_err:
            print(f"[WA-Bridge] ⚠️ Gagal mirror lampiran WA (non-fatal): {bridge_err}")

    started_at = time.perf_counter()
    submodule = "hasanah" if route_to_hasanah else "satria"
    outcome = "ok"

    try:
        if route_to_hasanah:
            response_text = await handle_hasanah_request(req, timeout_sec=ORCHESTRATOR_TIMEOUT_SEC)
            if response_text == "":
                outcome = "ignored"
                return ""
        else:
            response_text = await handle_satria_request(req, timeout_sec=ORCHESTRATOR_TIMEOUT_SEC)
    except asyncio.TimeoutError:
        outcome = "timeout"
        print(f"[{req.platform.upper()}] ⏱️ Orchestrator TIMEOUT {ORCHESTRATOR_TIMEOUT_SEC}s (request_id={req.request_id})")
        response_text = "⚠️ Maaf, permintaan Anda memakan waktu terlalu lama. Coba lagi dengan pertanyaan yang lebih singkat."
    except Exception as e:
        outcome = "error"
        print(f"[{req.platform.upper()}] ❌ Orchestrator error (request_id={req.request_id}): {e!r}")
        response_text = "⚠️ Maaf, terjadi gangguan saat memproses pesan Anda. Silakan coba lagi."
    finally:
        orchestrator_metrics.observe(
            "orchestrator_request_seconds",
            time.perf_counter() - started_at,
            status=submodule,
        )
        orchestrator_metrics.increment(
            "orchestrator_requests_total",
            submodule=submodule,
            outcome=outcome,
        )

    if not response_text:
        response_text = "⚠️ Maaf, saya tidak mendapatkan jawaban. Silakan coba lagi."

    print(f"[DEBUG RESPONSE] Isi balasan AI: {response_text[:200]}...")
    return response_text


# Concurrency Semaphore untuk menjaga beban CPU/GPU saat lonjakan trafik berkas/OCR
HEAVY_MEDIA_SEMAPHORE = asyncio.Semaphore(3)

# Batas konkurensi & antrean task teks (P3-10) agar lonjakan pesan tidak
# membanjiri provider LLM.
AI_TASK_MAX_CONCURRENT = int(os.getenv("ORCHESTRATOR_MAX_CONCURRENT_TASKS", "4"))
AI_TASK_MAX_PENDING = int(os.getenv("ORCHESTRATOR_MAX_PENDING_TASKS", "50"))
AI_TASK_SEMAPHORE = asyncio.Semaphore(AI_TASK_MAX_CONCURRENT)
AI_TASK_REGISTRY: set = set()
orchestrator_metrics.set_gauge("orchestrator_pending_tasks", 0)


async def _notify_ignored(req: ChatRequest) -> None:
    """
    Beri tahu gateway WhatsApp bahwa pesan sengaja TIDAK dijawab (IGNORED / diblokir guard)
    supaya watchdog 60 detik di gateway dimatikan. Tanpa sinyal ini gateway akan mengirim
    '⚠️ Respons AI terlalu lama' palsu ke grup. Tidak ada teks yang dikirim ke pengguna.
    """
    if req.platform != "whatsapp" or not req.request_id or not req.webhook_url:
        return
    try:
        target_url = req.webhook_url.replace("://localhost:", "://127.0.0.1:")
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                target_url,
                json={
                    "user_id": req.user_id,
                    "response": "",
                    "status": "ignored",
                    "request_id": req.request_id,
                },
                headers={"X-Webhook-Secret": _webhook_secret()},
            )
    except Exception as e:
        print(f"[MAIN/BG] ⚠️ Gagal mengirim sinyal ignored ke gateway (non-fatal): {e!r}")


async def process_ai_task(req: ChatRequest, forced_submodule: Optional[str] = None, _guard_checked: bool = False):
    """
    Background task: MAF Orchestrator
    This acts as the main kitchen/brain for processing requests asynchronously.
    """
    try:
        # Loop Guard: Proteksi lapis kedua sebelum eksekusi AI berat
        # (dilewati bila ingress /api/v1/chat sudah memeriksa agar tidak terhitung ganda)
        if not _guard_checked:
            is_blocked, block_reason = backend_loop_guard.inspect(
                platform=req.platform,
                user_id=req.user_id,
                message=req.message,
                sender_id=req.sender_id,
            )
            if is_blocked:
                print(f"[MAIN/BG] 🛑 [LoopGuard] Task dihentikan: {block_reason} (user_id={req.user_id}, req_id={req.request_id})")
                await _notify_ignored(req)
                return

        print(f"[MAIN/BG] 🚀 Starting process_ai_task for {req.platform}/{req.user_id} (req_id={req.request_id}, submodule={forced_submodule or 'auto'})")
        if req.media_path:
            async with HEAVY_MEDIA_SEMAPHORE:
                response_text = await _run_orchestrator_for_request(req, forced_submodule=forced_submodule)
        else:
            response_text = await _run_orchestrator_for_request(req, forced_submodule=forced_submodule)
        if response_text == "":
            print(f"[MAIN/BG] ⏭️ Skipping webhook delivery (IGNORED empty response) for {req.user_id}")
            await _notify_ignored(req)
            return
        # Send back to Client (dengan retry)
        await _deliver_response_with_retry(req, response_text)
        print(f"[MAIN/BG] ✅ Finished process_ai_task for {req.platform}/{req.user_id} (req_id={req.request_id})")
    except Exception as e:
        print(f"[MAIN/BG] ❌ Fatal error in process_ai_task for {req.platform}/{req.user_id}: {e!r}")
        import traceback
        traceback.print_exc()


async def _run_ai_task_guarded(req: ChatRequest, forced_submodule: Optional[str], guard_checked: bool) -> None:
    async with AI_TASK_SEMAPHORE:
        await process_ai_task(req, forced_submodule=forced_submodule, _guard_checked=guard_checked)


def _spawn_ai_task(
    req: ChatRequest,
    forced_submodule: Optional[str] = None,
    guard_checked: bool = False,
):
    """Jadwalkan process_ai_task dengan batas konkurensi + registry anti-GC."""
    if len(AI_TASK_REGISTRY) >= AI_TASK_MAX_PENDING:
        orchestrator_metrics.increment("orchestrator_tasks_rejected_total", reason="queue_full")
        print(
            f"[MAIN] ⚠️ Antrean task penuh ({len(AI_TASK_REGISTRY)}/{AI_TASK_MAX_PENDING}); "
            "request ditolak."
        )
        return None

    task = asyncio.create_task(_run_ai_task_guarded(req, forced_submodule, guard_checked))
    AI_TASK_REGISTRY.add(task)
    orchestrator_metrics.set_gauge("orchestrator_pending_tasks", len(AI_TASK_REGISTRY))

    def _done(finished) -> None:
        AI_TASK_REGISTRY.discard(finished)
        orchestrator_metrics.set_gauge("orchestrator_pending_tasks", len(AI_TASK_REGISTRY))

    task.add_done_callback(_done)
    return task


async def process_ai_task_sync(req: ChatRequest, forced_submodule: Optional[str] = None) -> str:
    """

    TASK-120: Synchronous variant for IDE/agent callers.
    Runs MAF Orchestrator and returns the response text directly WITHOUT webhook delivery.
    """
    return await _run_orchestrator_for_request(req, forced_submodule=forced_submodule)


def _extract_generated_document_attachment(response_text: str) -> tuple[str, Optional[str], Optional[str], Optional[str]]:
    """
    TASK-161: Mendeteksi keberadaan path berkas (.docx, .pdf, .xlsx) yang digenerasi di
    /home/aseps/MCP/storage/ pada teks balasan AI.
    Jika file tersebut ada di disk, kembalikan (cleaned_response_text, doc_path, doc_name, doc_mimetype).
    """
    if not response_text:
        return response_text, None, None, None

    import re as _re
    m = _re.search(r"(/home/aseps/MCP/storage/[^\s`\"'\)]+\.(?:docx|pdf|xlsx))", response_text)
    if not m:
        return response_text, None, None, None

    cand_path = m.group(1).strip()
    if not os.path.isfile(cand_path):
        return response_text, None, None, None

    doc_name = os.path.basename(cand_path)
    ext = os.path.splitext(doc_name)[1].lower()
    mime_map = {
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".pdf": "application/pdf",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    doc_mime = mime_map.get(ext, "application/octet-stream")

    # Ganti baris `Path: /home/aseps/MCP/...` atau `File: /home/aseps/MCP/...` menjadi nama file yang rapi
    cleaned_text = _re.sub(
        r"(?:Path|File)\s*:\s*`?" + _re.escape(cand_path) + r"`?",
        f"📎 Lampiran Berkas: `{doc_name}` *(dikirim otomatis di bawah pesan ini)*",
        response_text,
    )
    return cleaned_text, cand_path, doc_name, doc_mime


async def _deliver_response_with_retry(req: ChatRequest, response_text: str):
    """Kirim balasan ke platform dengan retry + exponential backoff.

    PATCH STABILITAS P1: sebelumnya hanya 1x percobaan — jika bot webhook sedang
    restart/reconnect, balasan hilang permanen dan user tidak menerima apa pun.
    """
    # TASK-161: Auto-extract generated .docx/.pdf/.xlsx attachment dari response_text jika req.document_path kosong
    if not getattr(req, "document_path", None):
        cleaned_resp, auto_path, auto_name, auto_mime = _extract_generated_document_attachment(response_text)
        if auto_path:
            response_text = cleaned_resp
            req.document_path = auto_path
            req.document_name = auto_name
            req.document_mimetype = auto_mime
            print(f"[TASK-161] 📄 Auto-attaching generated document to webhook: {auto_name} ({auto_mime})")

    # Anti self-echo: catat teks final yang akan dikirim agar echo-nya diblokir.
    backend_loop_guard.register_outbound(response_text)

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
                    if getattr(req, "document_path", None):
                        webhook_payload["document_path"] = req.document_path
                    if getattr(req, "document_name", None):
                        webhook_payload["document_name"] = req.document_name
                    if getattr(req, "document_mimetype", None):
                        webhook_payload["document_mimetype"] = req.document_mimetype
                    
                    # Normalize localhost to 127.0.0.1 to avoid IPv6 connection refused issues on Linux/WSL
                    target_url = req.webhook_url
                    if "localhost" in target_url:
                        target_url = target_url.replace("://localhost:", "://127.0.0.1:").replace("://localhost/", "://127.0.0.1/")

                    res = await client.post(
                        target_url,
                        json=webhook_payload,
                        headers={"X-Webhook-Secret": _webhook_secret()},
                    )
                    res.raise_for_status()
                    print(f"[WHATSAPP] Webhook sent to {target_url}, status: {res.status_code} (request_id={req.request_id})")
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
async def chat_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """
    Entrypoint for all platforms (Telegram/WhatsApp)
    Returns instantly, processing happens in background via asyncio.create_task.
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    # TASK-050 + verifikasi Ronde-4: pastikan conversation_id selalu terisi
    # agar token_usage.task_id memiliki nilai yang bermakna untuk observability.
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
        print(f"[MAIN] Generated request_id={req.request_id} untuk {req.platform}/{req.user_id}")

    # Defense-in-Depth Loop Guard: Deteksi self-sender, penanda bot, dan banjir pesan di pintu masuk
    is_blocked, block_reason = backend_loop_guard.inspect(
        platform=req.platform,
        user_id=req.user_id,
        message=req.message,
        sender_id=req.sender_id,
    )
    if is_blocked:
        print(f"[{req.platform.upper()}] 🛑 [LoopGuard] Ingress ditolak: {block_reason} (request_id={req.request_id})")
        asyncio.create_task(_notify_ignored(req))
        return {
            "status": "dropped",
            "message": "Pesan diabaikan oleh Backend Loop Guard untuk mencegah perulangan/loop otomatis.",
            "reason": block_reason,
            "request_id": req.request_id
        }

    # Immediate background task scheduling on event loop (dibatasi semaphore)
    if _spawn_ai_task(req, guard_checked=True) is None:
        return JSONResponse(
            status_code=429,
            content={"status": "busy", "message": "Server AI sedang sibuk. Silakan coba lagi."},
        )
    return {"status": "queued", "message": "Pesan diterima, sedang diproses di dapur AI."}

@app.post("/api/v1/chat/sync")
async def chat_sync_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """
    TASK-120: Synchronous entrypoint for Agentic IDE (Cline/Kimi).
    Runs the MAF orchestrator inline and returns the response directly.
    Does NOT trigger webhook delivery — caller receives the response in the HTTP body.
    """
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")

    if not req.request_id:
        req.request_id = str(uuid.uuid4())
        print(f"[MAIN/SYNC] Generated request_id={req.request_id} untuk {req.platform}/{req.user_id}")

    # Defense-in-Depth Loop Guard: Cek di ingress sinkron
    is_blocked, block_reason = backend_loop_guard.inspect(
        platform=req.platform,
        user_id=req.user_id,
        message=req.message,
        sender_id=req.sender_id,
    )
    if is_blocked:
        print(f"[{req.platform.upper()}/SYNC] 🛑 [LoopGuard] Ingress sync ditolak: {block_reason} (request_id={req.request_id})")
        return {
            "status": "dropped",
            "message": f"Pesan diabaikan oleh Backend Loop Guard: {block_reason}",
            "request_id": req.request_id,
        }

    async with AI_TASK_SEMAPHORE:
        response_text = await process_ai_task_sync(req)
    return {
        "status": "ok",
        "message": response_text,
        "request_id": req.request_id,
    }


@app.get("/api/v1/loop-guard/stats")
async def get_loop_guard_stats():
    """Observability endpoint untuk memantau aktivitas Backend Loop Guard."""
    return backend_loop_guard.get_stats()


@app.post("/api/v1/satria/chat")
async def satria_chat_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """Endpoint terdedikasi untuk Sub-Modul Satria Bot (Kedinasan Ditjen Bina Bangda)."""
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
    if _spawn_ai_task(req, forced_submodule="satria") is None:
        return JSONResponse(
            status_code=429,
            content={"status": "busy", "submodule": "satria", "message": "Server AI sedang sibuk."},
        )
    return {"status": "queued", "submodule": "satria", "message": "Pesan diterima oleh Sub-Modul Satria."}


@app.post("/api/v1/satria/chat/sync")
async def satria_chat_sync_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """Endpoint sinkron terdedikasi untuk Sub-Modul Satria Bot."""
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
    async with AI_TASK_SEMAPHORE:
        response_text = await process_ai_task_sync(req, forced_submodule="satria")
    return {"status": "ok", "submodule": "satria", "message": response_text, "request_id": req.request_id}


@app.post("/api/v1/hasanah/chat")
async def hasanah_chat_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """Endpoint terdedikasi untuk Sub-Modul Hasanah Bot (Perumahan Griya Hasanah Sukaasih)."""
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
    if _spawn_ai_task(req, forced_submodule="hasanah") is None:
        return JSONResponse(
            status_code=429,
            content={"status": "busy", "submodule": "hasanah", "message": "Server AI sedang sibuk."},
        )
    return {"status": "queued", "submodule": "hasanah", "message": "Pesan diterima oleh Sub-Modul Hasanah."}


@app.post("/api/v1/hasanah/chat/sync")
async def hasanah_chat_sync_endpoint(req: ChatRequest, x_webhook_secret: str = Header(None)):
    """Endpoint sinkron terdedikasi untuk Sub-Modul Hasanah Bot."""
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    if not req.request_id:
        req.request_id = str(uuid.uuid4())
    async with AI_TASK_SEMAPHORE:
        response_text = await process_ai_task_sync(req, forced_submodule="hasanah")
    return {"status": "ok", "submodule": "hasanah", "message": response_text, "request_id": req.request_id}


@app.post("/api/v1/hasanah/menu-check")
async def hasanah_menu_check(req: MenuCheckRequest, x_webhook_secret: str = Header(None)):
    """Preflight gateway: apakah pesan Japri harus disupresi sebelum ACK/forward."""
    if x_webhook_secret != _webhook_secret():
        raise HTTPException(status_code=403, detail="Akses Ditolak: Webhook Secret Tidak Valid")
    return evaluate_menu_check(
        user_id=req.user_id,
        sender_id=req.sender_id,
        group_name=req.group_name,
        message=req.message,
        platform=req.platform,
        media_path=req.media_path,
    )


@app.get("/health")
async def health_check():
    """PATCH STABILITAS P1: deep health check.

    Sebelumnya selalu return ok — service terlihat hidup padahal tidak mampu
    merespons (API key kosong / discovery tool MCP gagal). Kini return 503 saat
    degraded agar monitoring (dan start-whatsapp-bot.sh) bisa mendeteksi.
    """
    groq_ok = bool(
        os.getenv("GROQ_API_KEY")
        or os.getenv("GROQ_API_KEY_BOT_WHATSAPP")
        or os.getenv("GROQ_API_KEY_BOT_TELEGRAM")
    )
    checks = {
        "groq_api_key": groq_ok,
        "webhook_secret_set": bool(_webhook_secret()),
        "maf_runtime": True,
        # Discovery tool modular via mcp_bridge; kegagalannya TIDAK mematikan jalur MAF.
        "mcp_bridge_tools": MCP_BRIDGE_TOOLS,
    }
    healthy = groq_ok and checks["webhook_secret_set"]
    payload = {
        "status": "ok" if healthy else "degraded",
        "service": "Unified AI Orchestrator",
        "runtime": "maf",
        "submodules": ["satria", "hasanah"],
        "checks": checks,
    }
    if MCP_BRIDGE_ERROR:
        payload["mcp_bridge_error"] = MCP_BRIDGE_ERROR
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
    Background task: generate konten briefing via MAF Orchestrator,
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


@app.get("/metrics")
async def prometheus_metrics():
    """Prometheus metrics: latensi node orkestrator, token LLM, dan MemForge."""
    metrics_parts = []

    # 1. Latensi & route orkestrator (Hasanah/Satria)
    try:
        metrics_parts.append(orchestrator_metrics.export_prometheus_metrics())
    except Exception as e:
        metrics_parts.append(f"# Orchestrator metrics error: {e}\n")

    # 2. Pemakaian token LLM (SQLite, penulis latar)
    try:
        from memory.token_tracker import get_token_tracker
        metrics_parts.append(get_token_tracker().export_prometheus_metrics())
    except Exception as e:
        metrics_parts.append(f"# Token metrics error: {e}\n")

    # 3. TASK-116 Epic 3 (116-M): MemForge Native Memory telemetry
    try:
        from memory.metrics import memforge_metrics
        memforge_text = memforge_metrics.export_prometheus_metrics()
        if memforge_text.strip():
            metrics_parts.append(memforge_text)
    except Exception as e:
        metrics_parts.append(f"# MemForge metrics error: {e}\n")

    full_text = "\n".join(metrics_parts)
    return Response(content=full_text, media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/metrics/summary")
async def metrics_summary(hours: int = 24):
    """Ringkasan JSON (latensi p50/p95, token, memori) untuk audit cepat."""
    payload = {}
    try:
        payload["orchestrator"] = orchestrator_metrics.get_summary()
    except Exception as e:
        payload["orchestrator"] = {"status": "error", "error": str(e)}
    try:
        from memory.token_tracker import get_token_tracker
        payload["tokens"] = get_token_tracker().get_summary(hours=hours)
    except Exception as e:
        payload["tokens"] = {"status": "error", "error": str(e)}
    try:
        from memory.metrics import memforge_metrics
        payload["memforge"] = memforge_metrics.get_summary()
    except Exception as e:
        payload["memforge"] = {"status": "error", "error": str(e)}
    return payload


@app.get("/api/v1/memory/stats")
async def get_memforge_memory_stats():
    """
    TASK-116 Epic 3 (116-M): Endpoint status & observability MemForge Native Memory.
    Menyajikan metrik operasional in-memory dan ringkasan namespace memori.
    """
    try:
        from memory.metrics import memforge_metrics
        from memory.namespace_map import list_registered_agents, NAMESPACE_MAP
        summary = memforge_metrics.get_summary()
        summary["registered_agents"] = list_registered_agents()
        summary["total_namespaces"] = len(NAMESPACE_MAP)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch memory stats: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
