"""
Perkakas Pencarian Arsip Korespondensi ULA (Supabase Cloud Realtime).

Memberikan akses langsung bagi chatbot dan operator ke tabel
``ula_archive_correspondence`` di Supabase beserta tautan Google Drive
berkas asli (``gdrive_url`` / ``gdrive_file_id``).
"""
from __future__ import annotations

from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.srikandi_archive import search_srikandi_archive
from servers.ula.tools.supabase_client import search_cloud_archive


@register_tool
class UlaSearchArchiveTool(BaseTool):
    """Mencari arsip surat korespondensi ULA secara realtime di Supabase."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_search_archive",
            description=(
                "Mencari arsip surat masuk/korespondensi ULA secara realtime langsung dari "
                "tabel ula_archive_correspondence di Supabase Cloud (berisi riwayat arsip "
                "beserta tautan Google Drive berkas asli `gdrive_url`, nomor surat, pengirim, "
                "perihal, disposisi unit tujuan, arahan lanjut, dan teks OCR)."
            ),
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description=(
                        "Kata kunci pencarian bebas pada perihal, pengirim, nomor surat, "
                        "nomor agenda, doc_id, atau teks OCR"
                    ),
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="doc_id",
                    type="string",
                    description="ID dokumen spesifik pada tabel arsip (mis. doc_id eksak)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Filter tahun surat/arsip (mis. 2025 atau 2026)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Filter unit tujuan disposisi pada kolom diteruskan_kepada",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="kode_klasifikasi",
                    type="string",
                    description="Filter awalan kode klasifikasi arsip (mis. 050, 100.4)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="stream",
                    type="string",
                    description="Filter stream/kategori arsip bila diperlukan",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="include_ocr_text",
                    type="boolean",
                    description=(
                        "Sertakan teks OCR lengkap (`teks_ocr_lokal`). Gunakan false (default) "
                        "untuk daftar ringkas, atau true saat membaca isi dokumen spesifik."
                    ),
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="days_back",
                    type="integer",
                    description="Filter arsip dalam N hari terakhir (mis. 5 untuk 5 hari terakhir)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="date_from",
                    type="string",
                    description="Filter arsip mulai tanggal tertentu format YYYY-MM-DD (mis. 2026-12-13)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil (1-50, default: 10)",
                    required=False,
                    default=10,
                ),
                ToolParameter(
                    name="offset",
                    type="integer",
                    description="Offset paginasi hasil (default: 0)",
                    required=False,
                    default=0,
                ),
            ],
            returns=(
                "JSON berisikan total, limit, offset, dan daftar items arsip lengkap dengan "
                "gdrive_url, no_surat, surat_dari, hal, diteruskan_kepada, dan metadata arsip"
            ),
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        days_back_raw = payload.get("days_back")
        days_back = int(days_back_raw) if days_back_raw is not None and str(days_back_raw).strip() != "" else None
        res = await search_cloud_archive(
            query=payload.get("query"),
            tahun=payload.get("tahun"),
            unit_tujuan=payload.get("unit_tujuan"),
            kode_klasifikasi=payload.get("kode_klasifikasi"),
            stream=payload.get("stream"),
            doc_id=payload.get("doc_id"),
            include_ocr_text=bool(payload.get("include_ocr_text", False)),
            days_back=days_back,
            date_from=payload.get("date_from"),
            limit=int(payload.get("limit") or 10),
            offset=int(payload.get("offset") or 0),
        )
        if not res.get("success"):
            return ToolResult(
                success=False,
                error=res.get("error") or "Pencarian arsip Supabase gagal",
                data=res,
            )
        return ToolResult(success=True, data=res)


@register_tool
class UlaSearchSrikandiArchiveTool(BaseTool):
    """Mencari arsip naskah & lampiran SRIKANDI dari srikandi_korespondensi.db."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_search_srikandi_archive",
            description=(
                "Mencari arsip naskah dinas dan lampiran dari aplikasi SRIKANDI "
                "(tabel srikandi_surat, srikandi_lampiran, dan indeks teks lampiran "
                "srikandi_vector_index). Mendukung pencarian nomor naskah, perihal, "
                "pengirim, penerima, isi lampiran, serta detail verifikator, "
                "penandatangan, dan linimasa disposisi."
            ),
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description=(
                        "Kata kunci pencarian bebas pada nomor naskah, perihal, "
                        "pengirim, penerima, ringkasan, atau isi teks lampiran PDF/DOCX."
                    ),
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="nomor_naskah",
                    type="string",
                    description="Filter nomor naskah SRIKANDI (eksak atau parsial).",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="module_source",
                    type="string",
                    description="Filter modul sumber: 'surat_masuk' atau 'verifikasi_naskah'.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="status_disposisi",
                    type="string",
                    description="Filter status disposisi/verifikasi (mis. SETUJU, SELESAI).",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="surat_id",
                    type="integer",
                    description="ID spesifik baris srikandi_surat untuk membaca detail lengkap.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="include_details",
                    type="boolean",
                    description=(
                        "Sertakan detail verifikator, penandatangan, linimasa, dan "
                        "cuplikan teks mentah (default: false; otomatis true bila surat_id diisi)."
                    ),
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="days_back",
                    type="integer",
                    description="Filter arsip dalam N hari terakhir (mis. 5 untuk 5 hari terakhir)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="date_from",
                    type="string",
                    description="Filter arsip mulai tanggal tertentu format YYYY-MM-DD (mis. 2026-12-13)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil (1-50, default: 10).",
                    required=False,
                    default=10,
                ),
                ToolParameter(
                    name="offset",
                    type="integer",
                    description="Offset paginasi hasil (default: 0).",
                    required=False,
                    default=0,
                ),
            ],
            returns=(
                "JSON berisikan total, items arsip SRIKANDI lengkap dengan daftar "
                "lampiran, serta lampiran_matches dari indeks teks lampiran"
            ),
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        surat_id_raw = payload.get("surat_id")
        surat_id = int(surat_id_raw) if surat_id_raw is not None and str(surat_id_raw).strip() != "" else None
        days_back_raw = payload.get("days_back")
        days_back = int(days_back_raw) if days_back_raw is not None and str(days_back_raw).strip() != "" else None
        res = await search_srikandi_archive(
            query=payload.get("query"),
            nomor_naskah=payload.get("nomor_naskah"),
            module_source=payload.get("module_source"),
            status_disposisi=payload.get("status_disposisi"),
            surat_id=surat_id,
            include_details=bool(payload.get("include_details", False)),
            days_back=days_back,
            date_from=payload.get("date_from"),
            limit=int(payload.get("limit") or 10),
            offset=int(payload.get("offset") or 0),
        )
        if not res.get("success"):
            return ToolResult(
                success=False,
                error=res.get("error") or "Pencarian arsip SRIKANDI gagal",
                data=res,
            )
        return ToolResult(success=True, data=res)
