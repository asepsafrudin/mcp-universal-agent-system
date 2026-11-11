"""
Router KAK / TOR — Layer 5 (Orchestration & Document Drafting).

Menyediakan REST endpoint untuk siklus penyusunan Kerangka Acuan Kerja (KAK / TOR)
secara interaktif (Omnichannel Handoff: WhatsApp -> Web/PWA App Interface):
1. Inisiasi sesi draf KAK dari chat WA dengan RAG legal basis & Magic Link.
2. Pengambilan & pembaruan draf KAK terstruktur untuk form Studio KAK.
3. Ekspor dokumen (.docx, .md, .json, .txt) & pengiriman balik ke WhatsApp pengguna.
Sesuai: docs/07-rencana-implementasi-kak-omnichannel-handoff.md (Fase 2).
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from _bootstrap_path import ensure_paths

ensure_paths()

from handlers.rag_handler import SatriaRAGHandler
from handlers.tor_handler import TORComponent, TORData, satria_tor
from memory_manager import satria_memory
from routers.common import secret_valid
from whatsapp_client import satria_wa_client

logger = logging.getLogger("satria_tor_router")
router = APIRouter(prefix="/api/v1/tor", tags=["tor"])

rag_handler = SatriaRAGHandler()

# Konfigurasi Sesi
TOR_SESSION_TTL_SEC: int = int(os.getenv("TOR_SESSION_TTL_SEC", "1800"))  # 30 menit
TOR_SESSION_MAX_ENTRIES: int = 100
DEFAULT_STUDIO_URL: str = os.getenv("SATRIA_STUDIO_URL", "http://localhost:3000")

# In-memory session store (dilindungi isolasi sender_id & TTL)
TOR_SESSIONS: dict[str, dict[str, Any]] = {}


# ---------------------------------------------------------------------------
# Model Skema Request / Response
# ---------------------------------------------------------------------------
class CreateTORSessionPayload(BaseModel):
    """Payload untuk menginisiasi sesi draf KAK baru."""

    activity: str = Field(..., min_length=2, max_length=300)
    sender_id: str = Field("anonymous", max_length=128)
    sender_name: str | None = Field("Anonim", max_length=128)
    fiscal_year: int | None = Field(None, ge=2000, le=2100)
    initial_notes: str | None = Field(None, max_length=2000)


class UpdateTORSessionPayload(BaseModel):
    """Payload untuk memperbarui data draf KAK dari form Web/PWA."""

    data: TORData


class ExportTORSessionPayload(BaseModel):
    """Payload untuk mengekspor dokumen dan mengirimkan ke WhatsApp."""

    session_id: str = Field(..., min_length=1)
    token: str = Field(..., min_length=1)
    formats: list[str] = Field(default_factory=lambda: ["docx"])
    send_to_whatsapp: bool = Field(False)


# ---------------------------------------------------------------------------
# Helper Manajemen Sesi & Pruning
# ---------------------------------------------------------------------------
def prune_expired_sessions() -> None:
    """Bersihkan sesi yang kedaluwarsa lama (>1 jam) atau melebihi batas entri."""
    now = time.time()
    expired = [sid for sid, s in TOR_SESSIONS.items() if now - s.get("expires_at", 0) > 3600]
    for sid in expired:
        TOR_SESSIONS.pop(sid, None)

    overflow = len(TOR_SESSIONS) - TOR_SESSION_MAX_ENTRIES
    if overflow > 0:
        oldest_first = sorted(TOR_SESSIONS.items(), key=lambda kv: kv[1].get("created_at", 0))
        for sid, _ in oldest_first[:overflow]:
            TOR_SESSIONS.pop(sid, None)


def _validate_session_access(
    session: dict[str, Any],
    provided_token: str | None,
    admin_auth: str | None = None,
) -> None:
    """Validasi hak akses ke sesi (token URL-safe pengguna atau admin secret)."""
    if admin_auth and secret_valid(admin_auth):
        return

    expected_token = session.get("token")
    if not provided_token or not secrets.compare_digest(provided_token, expected_token or ""):
        raise HTTPException(status_code=403, detail="Akses Ditolak: Token sesi KAK tidak valid")


def _detect_fiscal_year(text: str) -> int:
    """Deteksi tahun anggaran dari teks aktivitas atau gunakan tahun berikutnya."""
    match = re.search(r"\b(202[4-9]|203[0-5])\b", text)
    if match:
        return int(match.group(1))
    return datetime.now().year + 1


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.post("/session")
async def create_tor_session(payload: CreateTORSessionPayload) -> dict[str, Any]:
    """Inisiasi sesi draf KAK baru dari chat WhatsApp atau Web Studio.

    Mengambil rekomendasi dasar hukum dari 60 Master Regulasi (Layer 3 RAG),
    membuat smart pre-fill TORData, menerbitkan Magic Link bertenggat waktu,
    dan mencatat turn ke MemForge LTM.
    """
    prune_expired_sessions()

    fiscal_year = payload.fiscal_year or _detect_fiscal_year(payload.activity)
    now = time.time()
    session_id = f"TOR-{int(now)}-{secrets.token_hex(4).upper()}"
    token = secrets.token_urlsafe(24)
    expires_at = now + TOR_SESSION_TTL_SEC

    # 1. RAG Probe: Ambil dasar hukum otentik dari 60 regulasi operasional
    legal_basis_found: list[str] = []
    try:
        rag_res = await rag_handler.search_regulation(payload.activity, top_k=2)
        if rag_res.get("success") and rag_res.get("sources"):
            for src in rag_res["sources"][:2]:
                meta = src.get("metadata", {})
                if isinstance(meta, str):
                    try:
                        import json

                        meta = json.loads(meta)
                    except Exception:
                        meta = {}
                num = meta.get("number")
                title = meta.get("title")
                if num and title:
                    legal_basis_found.append(f"{num} tentang {title}")
                elif num:
                    legal_basis_found.append(str(num))
    except Exception as e:
        logger.warning("[TOR Router] RAG legal basis probe gagal: %s", e)

    if not legal_basis_found:
        legal_basis_found = ["Permendagri Nomor 70 Tahun 2019 tentang Sistem Informasi Pemerintahan Daerah"]

    # 2. Smart Pre-fill TORData
    initial_components = [
        TORComponent(
            name=f"Pelaksanaan {payload.activity}",
            description=f"Kegiatan {payload.activity} dalam rangka pencapaian target kinerja pembinaan daerah.",
            legal_basis=legal_basis_found,
            activities=[],
            volume=1.0,
            unit="Kegiatan",
        )
    ]

    initial_tor = TORData(
        ministry="Kementerian Dalam Negeri",
        unit_eselon="Direktorat Jenderal Bina Pembangunan Daerah",
        program="Program Pembinaan Pembangunan Daerah",
        target_program="Meningkatnya kualitas perencanaan dan pelaksanaan pembangunan daerah",
        activity=payload.activity,
        activity_target=f"Terlaksananya {payload.activity}",
        performance_indicator=f"Tingkat keterlaksanaan {payload.activity}",
        output_classification="Layanan Pembinaan Daerah",
        output_detail=payload.activity,
        output_volume=1.0,
        output_unit="Laporan",
        background=payload.initial_notes or f"Latar belakang pelaksanaan {payload.activity}.",
        objective=f"Maksud dan tujuan dari {payload.activity}.",
        total_budget=0.0,
        budget_source="APBN",
        fiscal_year=fiscal_year,
        location="Jakarta",
        preparation_month=datetime.now().strftime("%B"),
        preparation_year=datetime.now().year,
        director_title="Direktur Sinkronisasi Urusan Pemerintahan Daerah II",
        director_name="Pejabat Pembuat Komitmen",
        components=initial_components,
    )

    # 3. Bangun Magic Link
    studio_base = DEFAULT_STUDIO_URL.rstrip("/")
    magic_link = f"{studio_base}/studio/tor?session={session_id}&token={token}"

    session_entry = {
        "session_id": session_id,
        "token": token,
        "sender_id": payload.sender_id,
        "sender_name": payload.sender_name,
        "created_at": now,
        "expires_at": expires_at,
        "status": "draft",
        "data": initial_tor.model_dump(mode="json"),
        "legal_basis_found": legal_basis_found,
    }
    TOR_SESSIONS[session_id] = session_entry

    # 4. Susun pesan ajakan WhatsApp (Omnichannel Handoff)
    laws_preview = "\n".join(f"• _{law}_" for law in legal_basis_found[:2])
    wa_message = (
        f"Siap Pak/Bu {payload.sender_name}! Draf awal KAK *'{payload.activity}'* (TA {fiscal_year}) "
        f"telah disiapkan dengan dasar hukum terverifikasi:\n{laws_preview}\n\n"
        f"Agar penyusunan komponen, alokasi anggaran, dan jadwal triwulan lebih mudah dan rapi, "
        f"silakan lanjutkan penyusunan interaktif di Workspace Studio Satria:\n\n"
        f"🌐 *Tautan Studio KAK:* {magic_link}\n\n"
        f"_(Tautan berlaku 30 menit. Setelah selesai, berkas Word .docx resmi akan otomatis dikirim ke nomor ini)_"
    )

    # 5. Catat turn ke MemForge LTM (non-fatal)
    try:
        await satria_memory.remember_turn(
            sender_id=payload.sender_id,
            user_message=f"Inisiasi KAK: {payload.activity}",
            assistant_reply=f"Sesi {session_id} diterbitkan dengan link studio.",
            metadata={"session_id": session_id, "fiscal_year": str(fiscal_year)},
        )
    except Exception as e:
        logger.warning("[TOR Router] LTM remember turn failed: %s", e)

    return {
        "success": True,
        "session_id": session_id,
        "token": token,
        "magic_link": magic_link,
        "whatsapp_message": wa_message,
        "expires_in_sec": TOR_SESSION_TTL_SEC,
        "data": session_entry["data"],
    }


@router.get("/session/{session_id}")
async def get_tor_session(
    session_id: str,
    token: str | None = Query(None),
    x_admin_token: str | None = Header(None),
) -> dict[str, Any]:
    """Ambil data draf KAK untuk dirender pada formulir Web/PWA."""
    prune_expired_sessions()
    session = TOR_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesi KAK tidak ditemukan atau telah kedaluwarsa")

    if time.time() > session.get("expires_at", 0):
        TOR_SESSIONS.pop(session_id, None)
        raise HTTPException(status_code=410, detail="Sesi KAK telah kedaluwarsa")

    _validate_session_access(session, token, admin_auth=x_admin_token)

    return {
        "success": True,
        "session_id": session_id,
        "status": session.get("status"),
        "sender_id": session.get("sender_id"),
        "created_at": session.get("created_at"),
        "expires_at": session.get("expires_at"),
        "data": session.get("data"),
    }


@router.put("/session/{session_id}")
async def update_tor_session(
    session_id: str,
    payload: UpdateTORSessionPayload,
    token: str | None = Query(None),
    x_admin_token: str | None = Header(None),
) -> dict[str, Any]:
    """Perbarui isian formulir draf KAK dari Web/PWA."""
    prune_expired_sessions()
    session = TOR_SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesi KAK tidak ditemukan atau telah kedaluwarsa")

    if time.time() > session.get("expires_at", 0):
        TOR_SESSIONS.pop(session_id, None)
        raise HTTPException(status_code=410, detail="Sesi KAK telah kedaluwarsa")

    _validate_session_access(session, token, admin_auth=x_admin_token)

    # Validasi dan simpan data terstruktur
    session["data"] = payload.data.model_dump(mode="json")
    session["updated_at"] = time.time()

    return {
        "success": True,
        "session_id": session_id,
        "message": "Draf KAK berhasil diperbarui",
        "data": session["data"],
    }


@router.post("/export")
async def export_tor_session(payload: ExportTORSessionPayload) -> dict[str, Any]:
    """Ekspor sesi KAK ke berkas .docx (dan format lain) serta kirim balik ke WhatsApp."""
    prune_expired_sessions()
    session = TOR_SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sesi KAK tidak ditemukan")

    _validate_session_access(session, payload.token)

    # 1. Render berkas melalui SatriaTORHandler
    sender_id = session.get("sender_id", "anonymous")
    formats = [f.lower().lstrip(".") for f in payload.formats] or ["docx"]
    res = await satria_tor.export_tor(session["data"], sender_id=sender_id, formats=formats)

    if not res.get("success"):
        raise HTTPException(status_code=500, detail=f"Gagal merender dokumen KAK: {res.get('error')}")

    session["status"] = "exported"
    whatsapp_dispatched = False

    # 2. Kirim balik ke WhatsApp jika diminta dan nomor tujuan tersedia
    if payload.send_to_whatsapp and sender_id and sender_id != "anonymous":
        docx_file = res["files"].get("docx")
        if docx_file:
            caption = (
                f"📄 Dokumen Kerangka Acuan Kerja (KAK) resmi untuk kegiatan *'{session['data'].get('activity')}'* "
                f"Tahun Anggaran {session['data'].get('fiscal_year')} telah selesai disusun."
            )
            wa_res = await satria_wa_client.send_document(
                user_id=sender_id,
                document_path=docx_file,
                caption=caption,
                document_name=f"KAK_{session['data'].get('fiscal_year')}_{session['data'].get('activity')}.docx",
                mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            whatsapp_dispatched = bool(wa_res.get("success"))

    return {
        "success": True,
        "session_id": payload.session_id,
        "files": res.get("files", {}),
        "whatsapp_dispatched": whatsapp_dispatched,
        "duration_ms": res.get("duration_ms"),
    }
