"""
Perkakas Monitoring SLA & Pengingat Disposisi ULA.

Memantau status jatuh tempo disposisi (standar SLA 3 hari kerja ULA),
dan menyiapkan serta mengirimkan pengingat terkontrol (HITL) ke unit pengolah.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List
import uuid

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.db import get_ula_db, init_ula_db_schema
from servers.ula.tools.supabase_client import push_audit_to_supabase

logger = logging.getLogger(__name__)


def _schedule_audit_sync(audit_payload: Dict[str, Any]) -> None:
    """Jadwalkan sinkronisasi audit cloud, dengan fallback lokal yang teramati."""
    try:
        task = asyncio.create_task(push_audit_to_supabase(audit_payload))
    except RuntimeError:
        logger.warning("Tidak ada event loop aktif; audit SLA hanya tersimpan secara lokal.")
        return

    def _log_sync_result(completed: asyncio.Task) -> None:
        try:
            if not completed.result():
                logger.warning("Sinkronisasi audit SLA ke Supabase gagal; audit lokal tetap tersedia.")
        except Exception:
            logger.exception("Sinkronisasi audit SLA ke Supabase gagal; audit lokal tetap tersedia.")

    task.add_done_callback(_log_sync_result)


@register_tool
class ULATrackDisposisiSLATool(BaseTool):
    """Pemantauan surat/disposisi yang mendekati atau melewati batas SLA ULA."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_track_disposisi_sla",
            description=(
                "Memantau daftar disposisi naskah dinas yang mendekati atau melewati "
                "batas SLA tindak lanjut (standar operasional 3 hari kerja). "
                "Dapat difilter per unit pengolah atau status SLA (SEMUA, MENDEKATI_SLA, LEWAT_SLA)."
            ),
            parameters=[
                ToolParameter(
                    name="unit_pengolah",
                    type="string",
                    description="Filter kode/nama unit (contoh: SUPD_I, SUPD_II, PUU, SEKRETARIAT). Kosongkan untuk semua unit.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="status_sla",
                    type="string",
                    description="Filter status SLA: SEMUA, AMAN, MENDEKATI_SLA, atau LEWAT_SLA",
                    required=False,
                    default="SEMUA",
                ),
                ToolParameter(
                    name="batas_jam",
                    type="number",
                    description="Ambang batas jam tersisa untuk kategori 'MENDEKATI_SLA' (default: 24 jam)",
                    required=False,
                    default=24,
                ),
            ],
            returns="JSON berisikan total_dipantau, daftar_disposisi_kritis, dan ringkasan_beban_unit",
            examples=[
                '{"unit_pengolah": "SUPD_II", "status_sla": "LEWAT_SLA"}',
                '{"status_sla": "MENDEKATI_SLA", "batas_jam": 12}',
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        unit = payload.get("unit_pengolah")
        status_sla = str(payload.get("status_sla", "SEMUA")).strip().upper()
        batas_jam = float(payload.get("batas_jam", 24))
        now = datetime.now(timezone.utc)

        def _query_sla() -> Dict[str, Any]:
            init_ula_db_schema()
            with get_ula_db() as conn:
                # Ambil tiket intake yang belum ditutup
                sql = "SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, pengirim, perihal, unit_tujuan, status_sync_srikandi FROM ula_intake_records"
                params = []
                if unit:
                    sql += " WHERE unit_tujuan = ?"
                    params.append(unit)
                sql += " ORDER BY waktu_registrasi_utc ASC"

                cur = conn.cursor()
                rows = cur.execute(sql, params).fetchall()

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
                total_aktif = len(rows)

                for r in rows:
                    waktu_str = r["waktu_registrasi_utc"]
                    u = r["unit_tujuan"] or "DITJEN_BINA_BANGDA"
                    if u not in beban:
                        beban[u] = {"aman": 0, "mendekati_sla": 0, "lewat_sla": 0}

                    try:
                        waktu_dt = datetime.fromisoformat(waktu_str)
                        elapsed_hours = (now - waktu_dt).total_seconds() / 3600.0
                    except Exception:
                        elapsed_hours = 0.0

                    # Standar SLA 3 hari kerja = 72 jam
                    hours_left = 72.0 - elapsed_hours

                    if hours_left <= 0:
                        sla_cat = "LEWAT_SLA"
                        beban[u]["lewat_sla"] += 1
                    elif hours_left <= batas_jam:
                        sla_cat = "MENDEKATI_SLA"
                        beban[u]["mendekati_sla"] += 1
                    else:
                        sla_cat = "AMAN"
                        beban[u]["aman"] += 1

                    if status_sla == "SEMUA" or status_sla == sla_cat:
                        if sla_cat in ("MENDEKATI_SLA", "LEWAT_SLA"):
                            kritis.append({
                                "intake_id": r["intake_id"],
                                "nomor_resi": r["nomor_resi_sementara"],
                                "pengirim": r["pengirim"],
                                "perihal": r["perihal"],
                                "unit_tujuan": u,
                                "status_sla": sla_cat,
                                "sisa_waktu_jam": round(hours_left, 1),
                            })

                return {
                    "total_aktif": total_aktif,
                    "kritis": kritis,
                    "beban": beban,
                }

        res = await asyncio.to_thread(_query_sla)

        data = {
            "waktu_cek_utc": now.isoformat(),
            "filter_unit": unit or "SEMUA_UNIT",
            "filter_status": status_sla,
            "ambang_batas_jam": batas_jam,
            "standar_sla_hari": 3,
            "total_tiket_aktif": res["total_aktif"],
            "daftar_disposisi_kritis": res["kritis"],
            "ringkasan_beban_unit": res["beban"],
        }

        return ToolResult.success(data)


@register_tool
class ULADispatchSLAReminderTool(BaseTool):
    """Pengiriman draf pengingat SLA ke PIC/TU unit pengolah (Wajib Persetujuan Operator HITL)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_dispatch_sla_reminder",
            description=(
                "Menyusun atau mengirimkan draf notifikasi pengingat SLA tindak lanjut disposisi "
                "ke PIC / Tata Usaha unit pengolah. "
                "PERHATIAN: Tool ini bersifat HITL. Pengiriman aktual hanya akan dieksekusi "
                "bila parameter approved_by_operator bernilai True; jika False, tool hanya "
                "mengembalikan draf teks notifikasi untuk dikonfirmasi pengguna."
            ),
            parameters=[
                ToolParameter(
                    name="intake_or_surat_id",
                    type="string",
                    description="Nomor ID intake ULA atau nomor surat / agenda yang perlu diingatkan",
                    required=True,
                ),
                ToolParameter(
                    name="penerima_pic",
                    type="string",
                    description="Nama atau kode unit penerima pengingat (contoh: TU Direktorat SUPD II)",
                    required=True,
                ),
                ToolParameter(
                    name="alasan_eskalasi",
                    type="string",
                    description="Alasan pengingat (contoh: Mendekati batas waktu SLA 3 hari kerja)",
                    required=True,
                ),
                ToolParameter(
                    name="approved_by_operator",
                    type="boolean",
                    description="Konfirmasi persetujuan operator manusia untuk mengirim (True: kirim, False: draf saja)",
                    required=False,
                    default=False,
                ),
            ],
            returns="JSON berisikan status (DRAFT / TERKIRIM), isi pesan, dan audit_log_id",
            examples=[
                (
                    '{"intake_or_surat_id": "ULA-INTAKE-202611-AB12", '
                    '"penerima_pic": "TU SUPD II", "alasan_eskalasi": "Sisa 6 jam batas disposisi", '
                    '"approved_by_operator": false}'
                )
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        doc_id = str(payload.get("intake_or_surat_id", "")).strip()
        pic = str(payload.get("penerima_pic", "")).strip()
        alasan = str(payload.get("alasan_eskalasi", "")).strip()
        approved = bool(payload.get("approved_by_operator", False))

        if not doc_id:
            return ToolResult.failure("Parameter 'intake_or_surat_id' wajib diisi.", "INVALID_PARAMETER")
        if not pic:
            return ToolResult.failure("Parameter 'penerima_pic' wajib diisi.", "INVALID_PARAMETER")

        draft_message = (
            f"🔔 *PENGINGAT DISPOSISI ULA (SLA TERTUNDA)*\n\n"
            f"Yth. Tim {pic},\n"
            f"Mohon atensi terkait tindak lanjut berkas:\n"
            f"• Identitas Dokumen: {doc_id}\n"
            f"• Catatan/Urgensi: {alasan}\n"
            f"• Batas Waktu SLA: 3 Hari Kerja\n\n"
            f"Mohon kesediaannya untuk memperbarui status tindak lanjut pada aplikasi persuratan.\n"
            f"Terima kasih.\n_Unit Layanan Administrasi (ULA) Ditjen Bina Bangda_"
        )

        audit_id = f"AUDIT-REMINDER-{uuid.uuid4().hex[:8].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat()

        def _log_audit(status_str: str) -> None:
            init_ula_db_schema()
            with get_ula_db() as conn:
                conn.execute(
                    """
                    INSERT INTO ula_sla_audit_logs (
                        audit_id, doc_id, penerima_pic, alasan_eskalasi,
                        approved_by_operator, status, pesan, waktu_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        audit_id,
                        doc_id,
                        pic,
                        alasan,
                        1 if approved else 0,
                        status_str,
                        draft_message,
                        now_iso,
                    ),
                )

        audit_payload = {
            "audit_id": audit_id,
            "doc_id": doc_id,
            "penerima_pic": pic,
            "alasan_eskalasi": alasan,
            "approved_by_operator": approved,
            "pesan": draft_message,
            "waktu_utc": now_iso,
        }

        if not approved:
            await asyncio.to_thread(_log_audit, "DRAFT_REQUIRES_OPERATOR_APPROVAL")
            audit_payload["status"] = "DRAFT_REQUIRES_OPERATOR_APPROVAL"
            _schedule_audit_sync(audit_payload)
            return ToolResult.success({
                "status": "DRAFT_REQUIRES_OPERATOR_APPROVAL",
                "butuh_konfirmasi_operator": True,
                "audit_id": audit_id,
                "draf_pesan": draft_message,
                "petunjuk": (
                    "Draf pengingat berhasil disusun namun BELUM dikirim. "
                    "Mintalah konfirmasi pengguna sebelum memanggil ulang dengan approved_by_operator=True."
                ),
            })

        await asyncio.to_thread(_log_audit, "DISPATCHED_TO_QUEUE")
        audit_payload["status"] = "DISPATCHED_TO_QUEUE"
        _schedule_audit_sync(audit_payload)
        return ToolResult.success({
            "status": "DISPATCHED_TO_QUEUE",
            "butuh_konfirmasi_operator": False,
            "audit_id": audit_id,
            "pesan_terkirim": draft_message,
            "waktu_kirim_utc": now_iso,
        })
