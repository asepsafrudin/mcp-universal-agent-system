"""Router Chat Completions — Layer 5 (Orchestration).

OpenAI-compatible Chat Completions Endpoint dengan dukungan SSE streaming.
Mengalirkan hasil perintah CLI atau penalaran kognitif ke klien Android.
RFC-004.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from handlers.rag_handler import SatriaRAGHandler
from sandbox_executor import SatriaSandboxExecutor
from routers.common import collect_result, issue_hitl_ticket, sse_chunk, verify_admin_auth

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])
logger = logging.getLogger("satria_chat")
rag_handler = SatriaRAGHandler()


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionPayload(BaseModel):
    model: str | None = "satria-admin-agent"
    messages: list[ChatMessage]
    stream: bool | None = False
    temperature: float | None = 0.2
    # S1-7: tidak ada default superadmin. Identitas wajib dikirim eksplisit dan
    # diverifikasi terhadap profil (bukan klaim bebas).
    user_id: str | None = None


@router.post("/completions")
async def chat_completions(
    payload: ChatCompletionPayload,
    _auth: Annotated[bool, Depends(verify_admin_auth)],
) -> Any:
    """OpenAI-compatible Chat Completions Endpoint dengan dukungan SSE streaming.

    Mengalirkan hasil perintah CLI atau penalaran kognitif ke klien Android.
    """
    if not payload.user_id or not payload.user_id.strip():
        raise HTTPException(
            status_code=403,
            detail="Akses Ditolak: user_id wajib diisi dan terverifikasi sebagai Superadmin",
        )
    if not SatriaSandboxExecutor.verify_rbac(payload.user_id):
        raise HTTPException(status_code=403, detail="Akses Ditolak: Identitas bukan Superadmin Asep")

    user_msg = payload.messages[-1].content.strip() if payload.messages else ""
    chat_id = f"chatcmpl-{int(time.time())}-{uuid.uuid4().hex[:6]}"

    # Deteksi apakah pesan adalah perintah terminal eksplisit atau implisit
    is_cli_cmd = False
    cmd_to_run = user_msg

    if user_msg.startswith("!cli ") or user_msg.startswith("!sh "):
        is_cli_cmd = True
        cmd_to_run = user_msg.split(" ", 1)[1].strip()
    elif any(
        user_msg.startswith(prefix)
        for prefix in ("git ", "python3 ", "df ", "free ", "ps ", "systemctl ", "ls ", "cat ")
    ):
        is_cli_cmd = True
        cmd_to_run = user_msg

    if payload.stream:

        async def sse_generator():
            if is_cli_cmd:
                validation = SatriaSandboxExecutor.validate_command(cmd_to_run)
                if not validation.is_valid:
                    yield sse_chunk(chat_id, f"❌ {validation.reason}\n")
                    yield "data: [DONE]\n\n"
                    return

                if validation.needs_hitl:
                    ticket_id = issue_hitl_ticket(
                        command=cmd_to_run,
                        desc=validation.hitl_action_desc,
                        user_id=payload.user_id,
                    )
                    hitl_msg = (
                        f"⚠️ **Persetujuan Diperlukan (HITL)**\n\n"
                        f"Perintah: `{cmd_to_run}`\n"
                        f"Tindakan: {validation.hitl_action_desc}\n\n"
                        f"Ticket ID: `{ticket_id}`\n"
                        f"Gunakan endpoint `/api/v1/sandbox/confirm` untuk menyetujui.\n"
                    )
                    yield sse_chunk(chat_id, hitl_msg)
                    yield "data: [DONE]\n\n"
                    return

                # Header output terminal
                header_text = f"⚡ *Menjalankan di Sandbox:* `{cmd_to_run}`\n\n```bash\n"
                yield sse_chunk(chat_id, header_text)

                async for event in SatriaSandboxExecutor.execute_command_stream(cmd_to_run, timeout_seconds=30):
                    ev_text = event.get("text", "")
                    if event["type"] in ("stdout", "stderr", "error"):
                        yield sse_chunk(chat_id, ev_text)

                yield sse_chunk(chat_id, "```\n")
                yield "data: [DONE]\n\n"

            else:
                # Percakapan Kognitif biasa (RAG probe & upstream info)
                greeting_text = f"Halo Pak Asep. Pertanyaan: '{user_msg}'\n\n"
                yield sse_chunk(chat_id, greeting_text)

                try:
                    rag_res = await rag_handler.search_regulation(user_msg, top_k=1)
                    if rag_res.get("success") and rag_res.get("top_match"):
                        top = rag_res["top_match"]
                        meta = top.get("metadata", {})
                        if isinstance(meta, str):
                            meta = json.loads(meta)
                        reg_title = meta.get("title", "")
                        reg_number = meta.get("number", "")
                        reg_info = f"📚 *Referensi Regulasi Terkait:* {reg_number} - {reg_title}\n\n"
                        yield sse_chunk(chat_id, reg_info)
                except Exception:
                    logger.warning("RAG probe pada SSE gagal", exc_info=True)

                closing_text = "Sistem Satria siap menerima instruksi CLI atau kueri regulasi berikutnya."
                yield sse_chunk(chat_id, closing_text)
                yield "data: [DONE]\n\n"

        return StreamingResponse(
            sse_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # Non-streaming JSON response
    if is_cli_cmd:
        validation = SatriaSandboxExecutor.validate_command(cmd_to_run)
        if not validation.is_valid:
            return JSONResponse(status_code=400, content={"error": validation.reason})

        events: list[dict[str, Any]] = []
        async for ev in SatriaSandboxExecutor.execute_command_stream(cmd_to_run, timeout_seconds=30):
            events.append(ev)

        result = collect_result(events)
        body = result["stdout"] or result["stderr"]
        reply_text = f"```bash\n{body}\n```"
    else:
        reply_text = f"Halo Pak Asep, pesan '{user_msg}' diterima di Satria Cognitive Hub."

    return {
        "id": chat_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": payload.model,
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": reply_text},
            "finish_reason": "stop",
        }],
    }
