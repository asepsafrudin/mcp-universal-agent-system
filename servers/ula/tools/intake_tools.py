"""
Perkakas Intake Berkas ULA Non-SRIKANDI.

Mencatat penerimaan awal berkas fisik/kurir/WA, membaca metadata lampiran PDF otomatis,
menerbitkan nomor resi tanda terima sementara, dan menyimpannya ke database intake SQLite WAL.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any, Dict
import uuid

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.db import (
    get_single_intake,
    get_ula_db,
    init_ula_db_schema,
    query_intake_records,
    update_intake_status,
)
from servers.ula.tools.path_guard import is_safe_path
from servers.ula.tools.pdf_extractor import extract_pdf_and_parse_metadata
from servers.ula.tools.register_engine import (
    allocate_register_number,
    get_register_sequences_summary,
    preview_next_register_number,
)
from servers.ula.tools.supabase_client import push_intake_to_supabase, update_supabase_intake_status

logger = logging.getLogger(__name__)

_LIBRECHAT_UPLOADS_DIR = Path("/home/aseps/MCP/storage/librechat/uploads")
_ULA_ATTACHMENTS_DIR = Path("/home/aseps/MCP/storage/ula_discovery/attachments")


def _resolve_upload_path(lampiran_path: str) -> str:
    """Resolusi otomatis jalur file PDF dari unggahan LibreChat atau lampiran ULA."""
    clean = lampiran_path.strip()
    if not clean:
        return clean

    direct = Path(clean)
    if direct.is_absolute() and direct.is_file() and is_safe_path(clean):
        return clean

    candidates: list[Path] = []
    for base_dir in (_LIBRECHAT_UPLOADS_DIR, _ULA_ATTACHMENTS_DIR):
        if base_dir.is_dir():
            candidates.extend(p for p in base_dir.rglob("*.pdf") if p.is_file())

    if not candidates:
        return clean

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    lower_clean = clean.lower()
    if lower_clean in {"latest", "terbaru", "lampiran.pdf", "berkas.pdf"}:
        return str(candidates[0])

    target_name = Path(clean).name.lower()
    if "__" in target_name:
        target_name = target_name.split("__", 1)[1]

    for p in candidates:
        pname = p.name.lower()
        if pname == target_name or pname.endswith("__" + target_name) or target_name in pname:
            return str(p)

    return clean


@register_tool
class ULARegisterIntakeTool(BaseTool):
    """Pencatatan awal penerimaan naskah/surat non-SRIKANDI dan penerbitan resi sementara."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_register_intake",
            description=(
                "Mencatat penerimaan awal berkas naskah masuk dari kanal non-SRIKANDI "
                "(loket fisik, kurir, WhatsApp) dan menerbitkan nomor resi tanda terima sementara. "
                "Bila parameter lampiran_path diisi dengan berkas PDF yang valid, tool akan mengekstrak "
                "metadata naskah (nomor surat, tanggal, kode klasifikasi, pengirim, perihal) secara otomatis "
                "dan menyimpannya ke database intake resmi ULA."
            ),
            parameters=[
                ToolParameter(
                    name="kanal_asal",
                    type="string",
                    description="Kanal kedatangan berkas: FISIK_LOKET, KURIR, WHATSAPP, atau LAINNYA",
                    required=True,
                ),
                ToolParameter(
                    name="pengirim",
                    type="string",
                    description="Nama instansi/pejabat/pihak pengirim naskah (dapat diperkaya otomatis dari PDF)",
                    required=True,
                ),
                ToolParameter(
                    name="perihal",
                    type="string",
                    description="Hal / perihal surat atau berkas yang diserahkan (dapat diperkaya otomatis dari PDF)",
                    required=True,
                ),
                ToolParameter(
                    name="sifat_surat",
                    type="string",
                    description="Sifat surat: BIASA, PENTING, KILAT, atau RAHASIA",
                    required=False,
                    default="BIASA",
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Unit kerja tujuan di Ditjen Bina Bangda (misal: DIT_SUPD_I, DIT_SUPD_II, PEIPD, PUU)",
                    required=False,
                    default="DITJEN_BINA_BANGDA",
                ),
                ToolParameter(
                    name="kategori_berkas",
                    type="string",
                    description=(
                        "Kategori berkas: 'EKSTERNAL' (surat masuk Pemda/K/L/luar, format nomor: 0001/L/YYYY) "
                        "atau 'INTERNAL' (Nota Dinas/telaahan antar-unit Bangda, format nomor: 0001/{unit}/Bangda/YYYY). "
                        "Default: EKSTERNAL"
                    ),
                    required=False,
                    default="EKSTERNAL",
                ),
                ToolParameter(
                    name="lampiran_path",
                    type="string",
                    description="Jalur berkas PDF fisik/digital jika tersedia (akan diekstrak metadatanya)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="catatan_loket",
                    type="string",
                    description="Catatan tambahan dari petugas penerima loket ULA",
                    required=False,
                    default=None,
                ),
            ],
            returns="JSON berisikan intake_id, nomor_resi_sementara, metadata_terekstrak, dan status_sync_srikandi",
            examples=[
                (
                    '{"kanal_asal": "FISIK_LOKET", "pengirim": "Bappeda Prov Jabar", '
                    '"perihal": "Konsultasi Ranperda RTRW", "lampiran_path": "/home/aseps/MCP/storage/surat.pdf"}'
                )
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        kanal = str(payload.get("kanal_asal", "FISIK_LOKET")).strip().upper()
        pengirim = str(payload.get("pengirim", "")).strip()
        perihal = str(payload.get("perihal", "")).strip()
        sifat = str(payload.get("sifat_surat", "BIASA")).strip().upper()
        unit_tujuan = str(payload.get("unit_tujuan", "DITJEN_BINA_BANGDA")).strip()
        lampiran_path = payload.get("lampiran_path")
        catatan = payload.get("catatan_loket")

        extracted_meta: Dict[str, Any] = {}
        if lampiran_path:
            clean_path = _resolve_upload_path(str(lampiran_path).strip())
            if not is_safe_path(clean_path):
                return ToolResult.failure(f"Jalur berkas lampiran tidak diizinkan: {clean_path}", "UNSAFE_PATH")

            p = Path(clean_path)
            if not p.is_file():
                return ToolResult.failure(f"Berkas lampiran tidak ditemukan: {clean_path}", "FILE_NOT_FOUND")

            if p.suffix.lower() == ".pdf":
                try:
                    pdf_res = await asyncio.to_thread(extract_pdf_and_parse_metadata, str(p))
                    if pdf_res.get("success"):
                        extracted_meta = pdf_res
                        heuristics = pdf_res.get("metadata_heuristics", {})
                        # Jika input pengguna hanya nama umum, perkaya jika dari PDF ditemukan yang lebih spesifik
                        if (not pengirim or pengirim == "-") and heuristics.get("pengirim_terdeteksi"):
                            pengirim = heuristics["pengirim_terdeteksi"]
                        if (not perihal or perihal == "-") and heuristics.get("perihal"):
                            perihal = heuristics["perihal"]
                        if sifat == "BIASA" and heuristics.get("sifat_surat"):
                            sifat = heuristics["sifat_surat"]
                except Exception as exc:
                    logger.warning("Ekstraksi PDF gagal pada intake: %s", exc)
                    extracted_meta["extraction_error"] = str(exc)

        if not pengirim:
            return ToolResult.failure("Parameter 'pengirim' wajib diisi atau terdeteksi dari berkas.", "INVALID_PARAMETER")
        if not perihal:
            return ToolResult.failure("Parameter 'perihal' wajib diisi atau terdeteksi dari berkas.", "INVALID_PARAMETER")

        # Klasifikasi kategori berkas (EKSTERNAL vs INTERNAL)
        kategori_raw = str(payload.get("kategori_berkas", "")).strip().upper()
        if kategori_raw in {"INTERNAL", "EKSTERNAL"}:
            kategori = kategori_raw
        else:
            pengirim_upper = pengirim.upper()
            perihal_upper = perihal.upper()
            is_internal = (
                kanal == "INTERNAL"
                or "NOTA DINAS" in perihal_upper
                or "TELAAHAN" in perihal_upper
                or any(k in pengirim_upper for k in ("SUPD", "PEIPD", "SETDITJEN", "SEKRETARIAT", "SUBDIT"))
            )
            kategori = "INTERNAL" if is_internal else "EKSTERNAL"

        now = datetime.now(timezone.utc)
        unit_for_reg = pengirim if kategori == "INTERNAL" else unit_tujuan
        seq_num, nomor_resi, unit_kode = await asyncio.to_thread(
            allocate_register_number,
            kategori,
            unit_for_reg,
            now.year,
        )

        date_str = now.strftime("%Y%m%d")
        unique_suffix = uuid.uuid4().hex[:6].upper()
        intake_id = f"ULA-INTAKE-{date_str}-{unique_suffix}"
        now_iso = now.isoformat()

        # Pastikan skema tabel tersedia dan simpan rekaman intake
        def _persist_intake() -> None:
            init_ula_db_schema()
            with get_ula_db() as conn:
                conn.execute(
                    """
                    INSERT INTO ula_intake_records (
                        intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
                        pengirim, perihal, sifat_surat, lampiran_path, catatan_loket,
                        metadata_terekstrak_json, status_sync_srikandi, unit_tujuan,
                        kategori_berkas, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        intake_id,
                        nomor_resi,
                        now_iso,
                        kanal,
                        pengirim,
                        perihal,
                        sifat,
                        str(lampiran_path) if lampiran_path else None,
                        catatan,
                        json.dumps(extracted_meta, ensure_ascii=False),
                        "PENDING_SRIKANDI_UPLOAD",
                        unit_tujuan,
                        kategori,
                        now_iso,
                    ),
                )

        try:
            await asyncio.to_thread(_persist_intake)
        except Exception as exc:
            logger.error("Gagal menyimpan intake ke database: %s", exc)
            return ToolResult.failure(f"Gagal menyimpan ke database intake: {exc}", "DB_WRITE_ERROR")

        data = {
            "intake_id": intake_id,
            "nomor_resi_sementara": nomor_resi,
            "nomor_urut_register": seq_num,
            "kategori_berkas": kategori,
            "unit_kode_register": unit_kode,
            "waktu_registrasi_utc": now_iso,
            "kanal_asal": kanal,
            "pengirim": pengirim,
            "perihal": perihal,
            "sifat_surat": sifat,
            "unit_tujuan": unit_tujuan,
            "catatan_loket": catatan,
            "lampiran_path": lampiran_path,
            "metadata_terekstrak": extracted_meta,
            "status_sync_srikandi": "PENDING_SRIKANDI_UPLOAD",
        }

        # Asinkron dual-write / sinkronisasi ke Supabase Cloud (jika terkonfigurasi)
        try:
            asyncio.create_task(push_intake_to_supabase(data))
        except Exception as exc:
            logger.debug("Background task push Supabase tidak dapat dijadwalkan: %s", exc)

        return ToolResult.success(data)


@register_tool
class ULASearchIntakeTool(BaseTool):
    """Pencarian dan inspeksi tiket intake berkas masuk ULA non-SRIKANDI."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_search_intake",
            description=(
                "Mencari daftar surat masuk / tiket intake di database loket ULA berdasarkan "
                "intake_id, nomor resi, kata kunci pengirim/perihal, status sinkronisasi SRIKANDI, "
                "kanal asal, atau unit tujuan."
            ),
            parameters=[
                ToolParameter(
                    name="intake_id",
                    type="string",
                    description="ID tiket intake atau nomor resi sementara untuk pencarian spesifik",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="search",
                    type="string",
                    description="Kata kunci pencarian pada pengirim, perihal, nomor resi, atau intake_id",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="status_sync_srikandi",
                    type="string",
                    description="Filter status sinkronisasi: PENDING_SRIKANDI_UPLOAD atau SYNCED_TO_SRIKANDI",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="kanal_asal",
                    type="string",
                    description="Filter kanal kedatangan: FISIK_LOKET, KURIR, EMAIL, atau WHATSAPP",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Filter kode unit kerja tujuan di Ditjen Bina Bangda",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil maksimal (default: 20)",
                    required=False,
                    default=20,
                ),
            ],
            returns="Objek JSON berisikan total, limit, offset, dan daftar items tiket intake",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        intake_id = payload.get("intake_id")
        search = payload.get("search")
        status_sync = payload.get("status_sync_srikandi")
        kanal = payload.get("kanal_asal")
        unit = payload.get("unit_tujuan")
        limit = int(payload.get("limit") or 20)

        if intake_id:
            clean_id = str(intake_id).strip()
            single = await asyncio.to_thread(get_single_intake, clean_id)
            if single is not None:
                return ToolResult.success({"total": 1, "limit": 1, "offset": 0, "items": [single]})
            res = await asyncio.to_thread(query_intake_records, search=clean_id, limit=limit)
            return ToolResult.success(res)

        res = await asyncio.to_thread(
            query_intake_records,
            status=str(status_sync).strip() if status_sync else None,
            kanal=str(kanal).strip() if kanal else None,
            unit=str(unit).strip() if unit else None,
            search=str(search).strip() if search else None,
            limit=limit,
        )
        return ToolResult.success(res)


@register_tool
class ULAUpdateIntakeStatusTool(BaseTool):
    """Pembaruan status sinkronisasi SRIKANDI dan catatan loket pada tiket intake ULA."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_update_intake_status",
            description=(
                "Memperbarui status sinkronisasi SRIKANDI (misal PENDING_SRIKANDI_UPLOAD ke SYNCED_TO_SRIKANDI), "
                "mengisi nomor agenda resmi SRIKANDI, atau menambah catatan loket pada tiket intake ULA."
            ),
            parameters=[
                ToolParameter(
                    name="intake_id",
                    type="string",
                    description="ID tiket intake yang akan diperbarui",
                    required=True,
                ),
                ToolParameter(
                    name="status_sync_srikandi",
                    type="string",
                    description="Status baru sinkronisasi SRIKANDI (misal SYNCED_TO_SRIKANDI)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="nomor_agenda_srikandi",
                    type="string",
                    description="Nomor agenda resmi setelah naskah diinput ke SRIKANDI",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="catatan_loket",
                    type="string",
                    description="Catatan tambahan atau hasil verifikasi operator loket ULA",
                    required=False,
                    default=None,
                ),
            ],
            returns="Objek JSON tiket intake ULA yang telah diperbarui",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        intake_id = str(payload.get("intake_id", "")).strip()
        if not intake_id:
            return ToolResult.failure("Parameter 'intake_id' wajib diisi.", "INVALID_PARAMETER")

        status_sync = payload.get("status_sync_srikandi")
        nomor_agenda = payload.get("nomor_agenda_srikandi")
        catatan = payload.get("catatan_loket")

        updated = await asyncio.to_thread(
            update_intake_status,
            intake_id,
            status_sync_srikandi=str(status_sync).strip() if status_sync is not None else None,
            nomor_agenda_srikandi=str(nomor_agenda).strip() if nomor_agenda is not None else None,
            catatan_loket=str(catatan).strip() if catatan is not None else None,
        )
        if updated is None:
            return ToolResult.failure(f"Tiket intake '{intake_id}' tidak ditemukan.", "NOT_FOUND")

        try:
            asyncio.create_task(
                update_supabase_intake_status(
                    intake_id,
                    status_sync_srikandi=str(status_sync).strip() if status_sync is not None else None,
                    nomor_agenda_srikandi=str(nomor_agenda).strip() if nomor_agenda is not None else None,
                    catatan_loket=str(catatan).strip() if catatan is not None else None,
                )
            )
        except Exception as exc:
            logger.debug("Background task update Supabase tidak dapat dijadwalkan: %s", exc)

        return ToolResult.success(updated)


@register_tool
class ULAGetRegisterStatusTool(BaseTool):
    """Inspeksi dan pengecekan nomor buku register loket ULA Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_get_register_status",
            description=(
                "Melihat nomor register terakhir atau ringkasan buku register loket ULA Ditjen Bina Bangda "
                "untuk berkas EKSTERNAL (.../L/YYYY) maupun berkas INTERNAL (.../{Direktorat}/Bangda/YYYY). "
                "Dapat digunakan untuk melihat urutan nomor aktif dan estimasi nomor berikutnya."
            ),
            parameters=[
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Tahun kalender buku register (default: tahun berjalan)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="kategori",
                    type="string",
                    description="Kategori berkas: EKSTERNAL atau INTERNAL (opsional)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit",
                    type="string",
                    description="Nama unit/direktorat untuk berkas internal (misal: SUPD II, PEIPD, Sekretariat)",
                    required=False,
                    default=None,
                ),
            ],
            returns="JSON berisikan ringkasan buku register, nomor terakhir, dan preview nomor berikutnya",
            examples=[
                ('{"kategori": "EKSTERNAL"}'),
                ('{"kategori": "INTERNAL", "unit": "SUPD II"}'),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tahun_val = payload.get("tahun")
        kategori_val = payload.get("kategori")
        unit_val = payload.get("unit")

        tahun = int(tahun_val) if tahun_val else datetime.now(timezone.utc).year

        # Ambil ringkasan seluruh sequence buku register
        summary = await asyncio.to_thread(get_register_sequences_summary, tahun)

        data: Dict[str, Any] = {
            "tahun": tahun,
            "buku_register": summary,
        }

        # Jika pengguna menanyakan kategori tertentu, berikan preview nomor berikutnya
        if kategori_val:
            kat_clean = str(kategori_val).strip().upper()
            next_seq, next_fmt, unit_kd = await asyncio.to_thread(
                preview_next_register_number,
                kat_clean,
                str(unit_val).strip() if unit_val else None,
                tahun,
            )
            data["preview_berikutnya"] = {
                "kategori": kat_clean,
                "unit_kode": unit_kd,
                "nomor_urut_berikutnya": next_seq,
                "format_berikutnya": next_fmt,
            }

        return ToolResult.success(data)
