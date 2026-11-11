"""
Router Web Studio & Canvas Handoff — Layer 5 (Orchestration).
Menyediakan endpoint untuk membaca sesi naskah dari Magic Link, streaming chat SSE MAF,
dan ekspor balik dokumen hasil penyuntingan ke WhatsApp pemohon.
Sesuai TASK-303 & RFC-Agentic-02.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from handoff_manager import satria_handoff_manager
from patch_protocol import (
    PATCH_INSTRUCTION,
    extract_patches,
    studio_patches_enabled,
)
from selection_context import SelectionPayload, build_selection_context
from suggestions import (
    SUGGESTIONS_INSTRUCTION,
    extract_suggestions,
    fallback_suggestions,
    studio_suggestions_enabled,
)
from whatsapp_client import satria_wa_client

logger = logging.getLogger("satria.studio_router")
router = APIRouter(prefix="/api/v1/studio", tags=["studio"])

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
OUTBOX_DIR = REPO_ROOT / "storage" / "reports" / "wa_reports"
OUTBOX_DIR.mkdir(parents=True, exist_ok=True)


class UpdateSessionPayload(BaseModel):
    token: str = Field(..., min_length=10)
    content: str = Field(..., min_length=1)
    title: Optional[str] = None


class StudioChatPayload(BaseModel):
    session_id: str
    token: str
    message: str
    selection: Optional[SelectionPayload] = None


class ExportToWaPayload(BaseModel):
    session_id: str
    token: str
    format: str = "docx"  # docx | html | txt
    custom_caption: Optional[str] = None


def _sse_chunk(event_type: str, data: Any) -> str:
    """Format SSE chunk standard."""
    payload_str = json.dumps(data) if isinstance(data, (dict, list)) else str(data)
    return f"event: {event_type}\ndata: {payload_str}\n\n"


@router.get("/session/{session_id}")
async def get_studio_session(
    session_id: str,
    t: str = Query(..., description="Access token URL-safe"),
) -> dict[str, Any]:
    """
    Mengambil data naskah lengkap dari sesi Magic Link untuk dirender di Web Canvas.
    """
    session_data = satria_handoff_manager.get_session(session_id=session_id, token=t)
    if not session_data:
        raise HTTPException(
            status_code=403,
            detail="Tautan sesi tidak valid atau telah kedaluwarsa. Silakan minta tautan baru dari WhatsApp.",
        )

    return {
        "status": "success",
        "session": session_data,
    }


@router.put("/session/{session_id}")
async def update_studio_session(
    session_id: str,
    payload: UpdateSessionPayload,
) -> dict[str, Any]:
    """
    Menyimpan perubahan naskah yang disunting langsung oleh pengguna di Web Canvas.
    """
    ok = satria_handoff_manager.update_session_content(
        session_id=session_id,
        token=payload.token,
        new_content=payload.content,
        new_title=payload.title,
    )
    if not ok:
        raise HTTPException(status_code=403, detail="Gagal memperbarui sesi: token tidak valid atau kedaluwarsa.")

    return {"status": "success", "message": "Naskah berhasil disimpan ke sesi aktif."}


@router.post("/chat")
async def studio_chat_stream(payload: StudioChatPayload):
    """
    Percakapan lanjutan interaktif di Web Studio dengan dukungan streaming SSE langsung dari MAF.
    """
    session_data = satria_handoff_manager.get_session(session_id=payload.session_id, token=payload.token)
    if not session_data:
        raise HTTPException(status_code=403, detail="Sesi tidak sah atau telah kedaluwarsa.")

    from maf_dispatcher import satria_maf_dispatcher

    async def event_generator():
        yield _sse_chunk("start", {"status": "processing", "session_id": payload.session_id})

        try:
            # Panggil MAF Dispatcher in-process
            suggest_on = studio_suggestions_enabled()
            patch_on = studio_patches_enabled() and payload.selection is not None
            res = await satria_maf_dispatcher.dispatch(
                user_id=session_data["user_id"],
                message=(
                    build_selection_context(payload.selection, session_data.get("content", ""))
                    + payload.message
                    + (PATCH_INSTRUCTION if patch_on else "")
                    + (SUGGESTIONS_INSTRUCTION if suggest_on else "")
                ),
                user_name=session_data.get("metadata", {}).get("sender_name"),
            )

            reply_text = res.get("reply") or res.get("raw_text") or "Tidak ada respons dari sistem."
            patches: list[dict[str, Any]] = []
            if patch_on:
                reply_text, patches = extract_patches(
                    reply_text,
                    document=session_data.get("content", ""),
                    selection_text=payload.selection.text,
                )
            suggestions: list[str] = []
            if suggest_on:
                reply_text, suggestions = extract_suggestions(reply_text)
                if not suggestions:
                    track = (session_data.get("metadata") or {}).get("track")
                    suggestions = fallback_suggestions(track)

            # Streaming per-kalimat/paragraf untuk UX yang halus
            paragraphs = reply_text.split("\n\n")
            for para in paragraphs:
                yield _sse_chunk("token", {"chunk": para + "\n\n"})

            if patches:
                yield _sse_chunk("patches", {"items": patches})
            if suggestions:
                yield _sse_chunk("suggestions", {"items": suggestions})

            yield _sse_chunk("done", {
                "status": "completed",
                "executive_summary": res.get("executive_summary"),
                "persona_used": res.get("persona_used"),
            })
        except Exception as exc:
            logger.error("[StudioChat] Gagal mengeksekusi streaming chat: %s", exc)
            yield _sse_chunk("error", {"error": str(exc)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/export_to_wa")
async def export_to_whatsapp(payload: ExportToWaPayload) -> dict[str, Any]:
    """
    Loop Umpan Balik: Merender dokumen resmi dan mengirimkannya langsung ke chat WhatsApp pengguna.
    """
    session_data = satria_handoff_manager.get_session(session_id=payload.session_id, token=payload.token)
    if not session_data:
        raise HTTPException(status_code=403, detail="Sesi tidak sah atau telah kedaluwarsa.")

    user_id = session_data["user_id"]
    content = session_data["content"]
    title = session_data.get("title", "Laporan Telaah Regulasi SATRIA")
    ts = int(time.time() * 1000)

    # 1. Render file berdasarkan format yang diminta
    target_ext = payload.format.lower()
    if target_ext not in ("docx", "html", "txt", "md"):
        target_ext = "docx"

    file_name = f"Telaah_SATRIA_{ts}.{target_ext}"
    output_path = OUTBOX_DIR / file_name

    try:
        if target_ext == "docx":
            try:
                import docx
                doc = docx.Document()
                doc.add_heading(title, level=0)
                doc.add_paragraph("Direktorat Jenderal Bina Pembangunan Daerah - Kementerian Dalam Negeri RI")
                doc.add_paragraph(f"Waktu Ekspor: {time.strftime('%Y-%m-%d %H:%M:%S WIB')}")
                doc.add_paragraph("-" * 40)
                for line in content.split("\n"):
                    doc.add_paragraph(line)
                doc.save(str(output_path))
                mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            except ImportError:
                # Fallback teks biasa jika python-docx belum terload
                output_path = OUTBOX_DIR / f"Telaah_SATRIA_{ts}.txt"
                file_name = f"Telaah_SATRIA_{ts}.txt"
                with open(output_path, "w", encoding="utf-8") as f:
                    f.write(content)
                mimetype = "text/plain"

        elif target_ext == "html":
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"<html><head><title>{title}</title></head><body><h1>{title}</h1><pre>{content}</pre></body></html>")
            mimetype = "text/html"
        else:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(content)
            mimetype = "text/plain"

        # 2. Kirim berkas langsung ke WhatsApp pengguna via satria_wa_client
        caption = payload.custom_caption or (
            f"📄 *DOKUMEN TELAAH FINAL RESMI DARI WEB STUDIO*\n"
            f"• Judul: *{title}*\n"
            f"• Format: *.{target_ext.upper()}*\n\n"
            f"_Dokumen hasil telaah dan kurasi Anda di Web Studio telah berhasil diekspor dan diarsipkan._"
        )

        send_res = await satria_wa_client.send_document(
            user_id=user_id,
            document_path=output_path,
            caption=caption,
            document_name=file_name,
            mimetype=mimetype,
            request_id=f"export_{payload.session_id}_{ts}",
        )

        if not send_res.get("success"):
            return {
                "status": "partial_success",
                "message": f"Dokumen berhasil dirender tetapi pengiriman ke WhatsApp mengalami kendala: {send_res.get('error')}",
                "file_path": str(output_path),
            }

        return {
            "status": "success",
            "message": "Dokumen resmi berhasil diekspor dan dikirimkan langsung ke WhatsApp Anda.",
            "file_name": file_name,
            "user_id": user_id,
        }

    except Exception as exc:
        logger.error("[StudioExport] Gagal mengekspor dokumen: %s", exc)
        raise HTTPException(status_code=500, detail=f"Gagal mengekspor naskah: {exc}")

