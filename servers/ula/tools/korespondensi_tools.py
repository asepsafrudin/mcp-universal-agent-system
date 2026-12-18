"""
Perkakas MCP Read-Only untuk Pencarian & Tracking Korespondensi Lintas Unit
Ditjen Bina Pembangunan Daerah (PostgreSQL :5433).
"""
from __future__ import annotations

import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.korespondensi_pg import (
    search_korespondensi_bangda,
    track_surat_detail,
)

logger = logging.getLogger(__name__)


@register_tool
class UlaSearchKorespondensiBangdaTool(BaseTool):
    """Mencari surat masuk internal (Nota Dinas), eksternal, dan surat keluar lintas unit Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_search_korespondensi_bangda",
            description=(
                "Mencari surat masuk internal (Nota Dinas), surat masuk eksternal, dan surat keluar "
                "lintas seluruh unit kerja Ditjen Bina Pembangunan Daerah (tidak terkunci pada PUU saja) "
                "secara read-only dari database operasional korespondensi (:5433)."
            ),
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Kata kunci bebas pada nomor surat/ND, perihal, pengirim, tujuan disposisi, posisi, atau nomor agenda.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit",
                    type="string",
                    description="Filter unit/direktorat opsional (mis. 'SUPD', 'Set', 'KEUDA', 'PUU'). Kosongkan untuk semua unit.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="jenis",
                    type="string",
                    description="Filter jenis surat opsional: 'internal' (Nota Dinas), 'eksternal' (Surat Masuk), atau 'keluar'.",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Filter tahun surat opsional (mis. 2026).",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="status",
                    type="string",
                    description="Filter status/posisi opsional (mis. 'Selesai', 'Proses', 'Disposisi').",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Maksimum baris hasil (1-50, default 20).",
                    required=False,
                    default=20,
                ),
            ],
            returns=(
                "JSON berisikan count, limit, filters, dan daftar items korespondensi lintas unit "
                "lengkap dengan nomor_nd, hal, dari, diteruskan_kepada, posisi, disposisi, dan link_berkas."
            ),
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            data = search_korespondensi_bangda(
                query=payload.get("query"),
                unit=payload.get("unit"),
                jenis=payload.get("jenis"),
                tahun=payload.get("tahun"),
                status=payload.get("status"),
                limit=payload.get("limit", 20),
            )
            return ToolResult(success=True, data=data)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gagal menjalankan ula_search_korespondensi_bangda")
            return ToolResult(
                success=False,
                error=f"Gagal mencari korespondensi Bangda: {exc}",
                error_code="PG_QUERY_ERROR",
            )


@register_tool
class UlaTrackSuratDetailTool(BaseTool):
    """Melacak rincian posisi, linimasa penerimaan, dan disposisi satu surat/Nota Dinas."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_track_surat_detail",
            description=(
                "Melacak rincian posisi, linimasa penerimaan (ULA, Sesba, unit tujuan), "
                "catatan tindak lanjut, tautan berkas, serta data disposisi untuk satu surat "
                "atau Nota Dinas berdasarkan nomor_nd, unique_id, nomor agenda, atau raw_pool_id."
            ),
            parameters=[
                ToolParameter(
                    name="identifier",
                    type="string",
                    description="Nomor surat/ND, unique_id, no_agenda, agenda_puu, atau raw_pool_id.",
                    required=True,
                ),
            ],
            returns=(
                "JSON berisikan identifier, found, count, dan matches berisi rincian posisi, "
                "linimasa penerimaan, catatan, tautan berkas, serta disposisi surat."
            ),
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        identifier = payload.get("identifier")
        if not identifier or not str(identifier).strip():
            return ToolResult(
                success=False,
                error="Parameter 'identifier' wajib diisi.",
                error_code="MISSING_PARAMETER",
            )
        try:
            data = track_surat_detail(str(identifier))
            return ToolResult(success=True, data=data)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Gagal menjalankan ula_track_surat_detail")
            return ToolResult(
                success=False,
                error=f"Gagal melacak detail surat: {exc}",
                error_code="PG_QUERY_ERROR",
            )
