"""Shadow Observer — Layer 5 (Orchestration).

Modul observasi latar belakang (non-blocking) untuk mode shadow:
mengklasifikasikan intent, menjalankan probe RAG/OCR/LTM, dan mencatat event ke JSONL.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

from _bootstrap_path import MCP_ROOT
from handlers.ocr_handler import satria_ocr
from handlers.rag_handler import SatriaRAGHandler
from intent_router import IntentRouter
from memory_manager import satria_memory

logger = logging.getLogger("satria_shadow")

SHADOW_LOG_PATH = Path(
    os.getenv(
        "SATRIA_SHADOW_LOG",
        str(MCP_ROOT / "storage" / "admin_data" / "satria_shadow" / "shadow_events.jsonl"),
    )
)
PREVIEW_CHARS = 120  # batasi isi pesan yang tercatat (minimasi data pribadi)

rag_handler = SatriaRAGHandler()


def init_shadow_storage() -> Path:
    """Pastikan direktori shadow log tersedia."""
    SHADOW_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    return SHADOW_LOG_PATH


def append_shadow_event(event: dict[str, Any]) -> None:
    """Tulis satu event shadow ke file JSONL."""
    with SHADOW_LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


async def shadow_observe(payload: Any, upstream_status: int, latency_ms: float) -> None:
    """Background task (non-blocking): klasifikasi intent + probe RAG/OCR/LTM + catat event shadow.

    Tidak mengirim balasan apa pun ke pengguna.
    """
    try:
        intent = await IntentRouter.route(payload.message or "", payload.media_path is not None)
        rag_match = None

        if intent in ("legal_rag_search", "tor_drafting"):
            try:
                res = await rag_handler.search_regulation(payload.message or "", top_k=1)
                if res.get("success") and res.get("top_match"):
                    top = res["top_match"]
                    meta = top.get("metadata", {})
                    if isinstance(meta, str):
                        try:
                            meta = json.loads(meta)
                        except Exception:
                            meta = {}
                    rag_match = {
                        "id": top.get("id"),
                        "number": meta.get("number"),
                        "title": meta.get("title"),
                        "similarity": round(top.get("similarity", 0), 4),
                    }
            except Exception as e:
                logger.warning("RAG shadow probe failed: %s", e)

        # Probe OCR RunPod (jika ada lampiran dokumen/gambar)
        ocr_match = None
        if intent == "ocr_extraction" or payload.media_path:
            try:
                ocr_res = await satria_ocr.process_document(
                    file_path=payload.media_path,
                    sender_id=payload.user_id,
                    save_to_memory=False,
                )
                if ocr_res.get("success"):
                    ocr_match = {
                        "file_name": ocr_res.get("file_name"),
                        "engine": ocr_res.get("engine"),
                        "duration_sec": ocr_res.get("duration_sec"),
                        "preview": (ocr_res.get("text") or "")[:120].replace("\n", " "),
                    }
            except Exception as e:
                logger.warning("OCR shadow probe failed: %s", e)

        # Probe Recall LTM (MemForge Native per user)
        ltm_recalled = None
        try:
            mem_res = await satria_memory.recall_context(
                sender_id=payload.user_id,
                current_query=payload.message or "",
                top_k=2,
            )
            if mem_res.get("success") and mem_res.get("user_count", 0) > 0:
                ltm_recalled = {
                    "count": mem_res["user_count"],
                    "context_preview": (mem_res["context"] or "")[:120],
                }
        except Exception as e:
            logger.warning("LTM shadow recall probe failed: %s", e)

        # Catat turn ini ke LTM (asinkron) jika pesan bermakna
        try:
            msg_text = (payload.message or "").strip()
            if len(msg_text) > 5:
                await satria_memory.remember_turn(
                    sender_id=payload.user_id,
                    user_message=msg_text,
                    assistant_reply=f"Upstream status {upstream_status}",
                    metadata={
                        "request_id": payload.request_id,
                        "group": payload.group_name,
                        "sender_name": payload.sender_name,
                    },
                )
        except Exception as e:
            logger.warning("LTM shadow remember failed: %s", e)

        event = {
            "ts": datetime.now(UTC).isoformat(),
            "request_id": payload.request_id,
            "user_id": payload.user_id,
            "sender_name": payload.sender_name,
            "group": payload.group_name,
            "has_media": payload.media_path is not None,
            "message_len": len(payload.message or ""),
            "message_preview": (payload.message or "")[:PREVIEW_CHARS],
            "intent": intent,
            "rag_match": rag_match,
            "ocr_match": ocr_match,
            "ltm_recalled": ltm_recalled,
            "tor_match": (intent == "tor_drafting"),
            "upstream_status": upstream_status,
            "upstream_latency_ms": round(latency_ms, 1),
        }
        append_shadow_event(event)
        match_str = f" [{rag_match['number']} ({rag_match['similarity']})]" if rag_match else ""
        ocr_str = f" [OCR:{ocr_match['engine']}]" if ocr_match else ""
        mem_str = f" [LTM:{ltm_recalled['count']}]" if ltm_recalled else ""
        tor_str = " [TOR]" if intent == "tor_drafting" else ""
        logger.info(
            "[%s] shadow intent=%s%s%s%s%s upstream=%s (%.0f ms) dari %s",
            payload.request_id,
            intent,
            match_str,
            ocr_str,
            mem_str,
            tor_str,
            upstream_status,
            latency_ms,
            payload.sender_name,
        )
    except Exception:  # observasi tidak boleh pernah mengganggu jalur produksi
        logger.exception("Gagal mencatat shadow event")
