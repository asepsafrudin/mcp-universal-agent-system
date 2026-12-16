"""
REST API Router untuk Interfacing Database Operasional ULA.

Menyediakan endpoint HTTP standar (JSON) untuk frontend web, dashboard monitoring,
dan aplikasi klien pegawai ULA Ditjen Bina Bangda.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from servers.ula.tools.db import (
    get_single_intake,
    get_ula_db,
    init_ula_db_schema,
    query_audit_logs,
    query_intake_records,
    update_intake_status,
)
from servers.ula.tools.srikandi_archive import search_srikandi_archive
from servers.ula.tools.supabase_client import (
    fetch_cloud_intakes,
    search_cloud_archive,
    update_supabase_intake_status,
)
from servers.ula.tools.supabase_realtime import get_realtime_status

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["ULA Database API"])


class UpdateIntakePayload(BaseModel):
    """Payload untuk memperbarui status naskah intake ULA."""
    status_sync_srikandi: Optional[str] = Field(
        default=None,
        description="PENDING_SRIKANDI_UPLOAD | SYNCED_TO_SRIKANDI | SELESAI_DISPOSISI | DITOLAK",
    )
    nomor_agenda_srikandi: Optional[str] = Field(
        default=None,
        description="Nomor registrasi resmi yang diterbitkan SRIKANDI",
    )
    catatan_loket: Optional[str] = Field(
        default=None,
        description="Catatan pembaruan dari petugas loket/verifikator",
    )


@router.get("/intake", summary="Daftar Tiket Intake Naskah Masuk")
async def list_intake_records(
    status: Optional[str] = Query(default=None, description="Filter status_sync_srikandi"),
    kanal: Optional[str] = Query(default=None, description="Filter kanal asal: FISIK_LOKET, KURIR, WHATSAPP"),
    unit: Optional[str] = Query(default=None, description="Filter unit tujuan"),
    search: Optional[str] = Query(default=None, description="Kata kunci pencarian"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Mengambil daftar tiket intake naskah masuk non-SRIKANDI dengan filter & paginasi."""
    res = await asyncio.to_thread(
        query_intake_records,
        status=status,
        kanal=kanal,
        unit=unit,
        search=search,
        limit=limit,
        offset=offset,
    )
    return res


@router.get("/intake/{intake_id}", summary="Detail Satu Tiket Intake")
async def get_intake_detail(intake_id: str):
    """Mengambil detail lengkap satu tiket intake termasuk metadata PDF hasil ekstraksi."""
    record = await asyncio.to_thread(get_single_intake, intake_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Tiket intake '{intake_id}' tidak ditemukan")
    return record


@router.patch("/intake/{intake_id}", summary="Perbarui Status Intake / Agenda SRIKANDI")
async def patch_intake_status(intake_id: str, payload: UpdateIntakePayload):
    """Memperbarui status sinkronisasi SRIKANDI, nomor agenda resmi, atau catatan berkas."""
    updated = await asyncio.to_thread(
        update_intake_status,
        intake_id,
        status_sync_srikandi=payload.status_sync_srikandi,
        nomor_agenda_srikandi=payload.nomor_agenda_srikandi,
        catatan_loket=payload.catatan_loket,
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Tiket intake '{intake_id}' tidak ditemukan")

    # Sinkronisasi pembaruan ke Supabase Cloud secara asinkron
    try:
        asyncio.create_task(
            update_supabase_intake_status(
                intake_id,
                status_sync_srikandi=payload.status_sync_srikandi,
                nomor_agenda_srikandi=payload.nomor_agenda_srikandi,
                catatan_loket=payload.catatan_loket,
            )
        )
    except Exception as exc:
        logger.debug("Gagal trigger update ke Supabase Cloud: %s", exc)

    return {
        "success": True,
        "message": f"Tiket '{intake_id}' berhasil diperbarui",
        "data": updated,
    }


@router.get("/cloud/intake", summary="Daftar Tiket Langsung dari Supabase Cloud")
async def list_cloud_intake_records(limit: int = Query(default=50, ge=1, le=100)):
    """Membaca daftar tiket intake langsung dari tabel ula_intake_records di Supabase Cloud."""
    data = await fetch_cloud_intakes(limit=limit)
    return {
        "source": "supabase_cloud",
        "total": len(data),
        "items": data,
    }


@router.get("/cloud/archive", summary="Pencarian Arsip Korespondensi di Supabase Cloud")
async def search_cloud_archive_records(
    query: Optional[str] = Query(default=None),
    tahun: Optional[int] = Query(default=None),
    unit_tujuan: Optional[str] = Query(default=None),
    kode_klasifikasi: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
):
    """Mencari arsip surat di tabel ula_archive_correspondence Supabase secara realtime."""
    return await search_cloud_archive(
        query=query,
        tahun=tahun,
        unit_tujuan=unit_tujuan,
        kode_klasifikasi=kode_klasifikasi,
        limit=limit,
        offset=offset,
    )


@router.get("/srikandi/archive", summary="Pencarian Arsip Naskah & Lampiran SRIKANDI Lokal")
async def search_srikandi_archive_records(
    query: Optional[str] = Query(default=None),
    nomor_naskah: Optional[str] = Query(default=None),
    module_source: Optional[str] = Query(default=None),
    status_disposisi: Optional[str] = Query(default=None),
    surat_id: Optional[int] = Query(default=None),
    include_details: bool = Query(default=False),
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
):
    """Mencari arsip naskah SRIKANDI pada srikandi_korespondensi.db."""
    return await search_srikandi_archive(
        query=query,
        nomor_naskah=nomor_naskah,
        module_source=module_source,
        status_disposisi=status_disposisi,
        surat_id=surat_id,
        include_details=include_details,
        limit=limit,
        offset=offset,
    )


@router.get("/cloud/realtime-status", summary="Status Koneksi Supabase Realtime WebSocket")
async def get_cloud_realtime_status():
    """Memeriksa status langganan WebSocket Supabase Realtime pada server ULA."""
    return get_realtime_status()


@router.get("/sla/summary", summary="Ringkasan Beban & Status SLA Unit")
async def get_sla_summary(batas_jam: float = Query(default=24.0, ge=1.0)):
    """Menghitung beban naskah per unit dan tiket yang mendekati atau melewati SLA 3 hari."""
    now = datetime.now(timezone.utc)

    def _calc_sla():
        init_ula_db_schema()
        with get_ula_db() as conn:
            rows = conn.execute(
                "SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, pengirim, perihal, unit_tujuan, status_sync_srikandi "
                "FROM ula_intake_records ORDER BY waktu_registrasi_utc ASC"
            ).fetchall()

            beban: Dict[str, Dict[str, int]] = {
                "SUPD_I": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "SUPD_II": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "SUPD_III": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "SUPD_IV": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "PEIPD": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "SEKRETARIAT": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
                "DITJEN_BINA_BANGDA": {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0},
            }
            kritis: List[Dict[str, Any]] = []

            for r in rows:
                u = r["unit_tujuan"] or "DITJEN_BINA_BANGDA"
                if u not in beban:
                    beban[u] = {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0}

                try:
                    dt = datetime.fromisoformat(r["waktu_registrasi_utc"])
                    elapsed_hours = (now - dt).total_seconds() / 3600.0
                except Exception:
                    elapsed_hours = 0.0

                hours_left = 72.0 - elapsed_hours

                if hours_left <= 0:
                    cat = "LEWAT_SLA"
                    beban[u]["lewat_sla"] += 1
                elif hours_left <= batas_jam:
                    cat = "MENDEKATI_SLA"
                    beban[u]["mendekati_sla"] += 1
                else:
                    cat = "AMAN"
                    beban[u]["aman"] += 1

                if cat in ("MENDEKATI_SLA", "LEWAT_SLA"):
                    kritis.append({
                        "intake_id": r["intake_id"],
                        "nomor_resi": r["nomor_resi_sementara"],
                        "pengirim": r["pengirim"],
                        "perihal": r["perihal"],
                        "unit_tujuan": u,
                        "status_sla": cat,
                        "sisa_waktu_jam": round(hours_left, 1),
                    })

            return {
                "waktu_cek_utc": now.isoformat(),
                "total_tiket": len(rows),
                "total_kritis": len(kritis),
                "daftar_kritis": kritis,
                "beban_unit": beban,
            }

    return await asyncio.to_thread(_calc_sla)


@router.get("/audit/reminders", summary="Daftar Audit Log Pengingat Disposisi")
async def get_audit_reminder_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    """Mengambil riwayat draf dan pengiriman pengingat SLA (HITL Audit Trail)."""
    return await asyncio.to_thread(query_audit_logs, limit=limit, offset=offset)


@router.get("/rekap/daily", summary="Rekapitulasi Harian Operasional")
async def get_daily_rekap_api(
    tanggal: Optional[str] = Query(default=None, description="Format YYYY-MM-DD (default: hari ini)"),
    unit: Optional[str] = Query(default=None, description="Filter unit"),
):
    """Mengambil ringkasan operasional harian ULA dalam format JSON."""
    tgl = tanggal or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    u_filter = unit or "SEMUA_UNIT"

    def _calc_rekap():
        init_ula_db_schema()
        with get_ula_db() as conn:
            cur = conn.cursor()
            query = "SELECT kanal_asal, status_sync_srikandi, unit_tujuan FROM ula_intake_records WHERE waktu_registrasi_utc LIKE ?"
            params = [f"{tgl}%"]
            if u_filter != "SEMUA_UNIT":
                query += " AND unit_tujuan = ?"
                params.append(u_filter)

            rows = cur.execute(query, params).fetchall()

            return {
                "tanggal": tgl,
                "unit_filter": u_filter,
                "total_masuk_hari_ini": len(rows),
                "surat_masuk_loket_fisik": sum(1 for r in rows if r["kanal_asal"] == "FISIK_LOKET"),
                "surat_masuk_whatsapp": sum(1 for r in rows if r["kanal_asal"] == "WHATSAPP"),
                "surat_masuk_kurir": sum(1 for r in rows if r["kanal_asal"] == "KURIR"),
                "surat_masuk_srikandi": sum(1 for r in rows if r["kanal_asal"] == "SRIKANDI"),
                "pending_sync_srikandi": sum(1 for r in rows if r["status_sync_srikandi"] == "PENDING_SRIKANDI_UPLOAD"),
            }

    return await asyncio.to_thread(_calc_rekap)


@router.get("/discovery/sessions", summary="Daftar Sesi Wawancara SOP ULA")
async def list_discovery_sessions():
    """Mengambil status wawancara penemuan SOP lapangan dari tabel interview_sessions."""
    def _read():
        with get_ula_db() as conn:
            cur = conn.cursor()
            try:
                rows = cur.execute(
                    "SELECT session_id, respondent_name, status, completed_topics_json, respondent_confirmed, current_topic "
                    "FROM interview_sessions ORDER BY created_at DESC"
                ).fetchall()
                out = []
                for r in rows:
                    completed = []
                    if r["completed_topics_json"]:
                        try:
                            completed = json.loads(r["completed_topics_json"])
                        except Exception:
                            completed = []
                    out.append({
                        "session_id": r["session_id"],
                        "respondent_name": r["respondent_name"],
                        "status": r["status"],
                        "current_topic": r["current_topic"],
                        "confirmed": bool(r["respondent_confirmed"]),
                        "completed_topics": completed,
                    })
                return out
            except Exception as e:
                logger.warning("Gagal membaca interview_sessions: %s", e)
                return []

    sessions = await asyncio.to_thread(_read)
    return {"total": len(sessions), "sessions": sessions}
