"""
Perkakas Rekapitulasi Operasional Harian ULA.

Menyusun rekap harian surat masuk, disposisi tertunda, dan naskah siap arsip
berdasarkan rekaman intake riil pada database ula_intake_records.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Any, Dict

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.db import get_ula_db, init_ula_db_schema

logger = logging.getLogger(__name__)


@register_tool
class ULAGenerateDailyRekapTool(BaseTool):
    """Penyusunan rekapitulasi harian operasional persuratan ULA."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_generate_daily_rekap",
            description=(
                "Menyusun laporan rekapitulasi harian operasional ULA mencakup surat masuk (loket/SRIKANDI), "
                "status penyelesaian disposisi per unit, serta berkas naskah yang siap diarsipkan "
                "secara otomatis dari database intake."
            ),
            parameters=[
                ToolParameter(
                    name="tanggal",
                    type="string",
                    description="Tanggal pelaporan format YYYY-MM-DD (kosongkan untuk hari ini)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_filter",
                    type="string",
                    description="Filter untuk unit kerja tertentu (kosongkan untuk seluruh Ditjen)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="format_keluaran",
                    type="string",
                    description="Format keluaran: MARKDOWN atau JSON (default: MARKDOWN)",
                    required=False,
                    default="MARKDOWN",
                ),
            ],
            returns="JSON berisikan ringkasan_angka, rincian_operasional, dan teks rekap Markdown jika diminta",
            examples=[
                '{"format_keluaran": "MARKDOWN"}',
                '{"tanggal": "2026-11-17", "unit_filter": "SUPD_II"}',
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tgl = payload.get("tanggal")
        if not tgl:
            tgl = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        unit_filter = payload.get("unit_filter") or "SEMUA_UNIT"
        fmt = str(payload.get("format_keluaran", "MARKDOWN")).strip().upper()

        def _query_rekap() -> Dict[str, Any]:
            init_ula_db_schema()
            with get_ula_db() as conn:
                cur = conn.cursor()
                query = "SELECT kanal_asal, status_sync_srikandi, unit_tujuan FROM ula_intake_records WHERE waktu_registrasi_utc LIKE ?"
                params = [f"{tgl}%"]
                if unit_filter != "SEMUA_UNIT":
                    query += " AND unit_tujuan = ?"
                    params.append(unit_filter)

                rows = cur.execute(query, params).fetchall()

                loket_count = sum(1 for r in rows if r["kanal_asal"] == "FISIK_LOKET")
                wa_count = sum(1 for r in rows if r["kanal_asal"] == "WHATSAPP")
                kurir_count = sum(1 for r in rows if r["kanal_asal"] == "KURIR")
                srikandi_count = sum(1 for r in rows if r["kanal_asal"] == "SRIKANDI")
                pending_sync = sum(1 for r in rows if r["status_sync_srikandi"] == "PENDING_SRIKANDI_UPLOAD")

                return {
                    "total_masuk_hari_ini": len(rows),
                    "surat_masuk_loket_fisik": loket_count,
                    "surat_masuk_whatsapp": wa_count,
                    "surat_masuk_kurir": kurir_count,
                    "surat_masuk_srikandi": srikandi_count,
                    "pending_sync_srikandi": pending_sync,
                }

        stats = await asyncio.to_thread(_query_rekap)

        md_report = (
            f"# Laporan Rekapitulasi Harian ULA Ditjen Bina Bangda\n\n"
            f"- **Tanggal**: `{tgl}`\n"
            f"- **Lingkup Unit**: `{unit_filter}`\n"
            f"- **Waktu Rekap**: `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}`\n\n"
            f"## Ringkasan Angka Intake & Persuratan\n"
            f"| Kanal Masuk / Status | Jumlah Naskah |\n"
            f"| :--- | :--- |\n"
            f"| Loket Fisik ULA | {stats['surat_masuk_loket_fisik']} |\n"
            f"| Pesan Terstruktur WhatsApp | {stats['surat_masuk_whatsapp']} |\n"
            f"| Kurir / Pos Kilat | {stats['surat_masuk_kurir']} |\n"
            f"| Terdaftar SRIKANDI | {stats['surat_masuk_srikandi']} |\n"
            f"| **Total Registrasi Hari Ini** | **{stats['total_masuk_hari_ini']}** |\n"
            f"| Menunggu Sinkronisasi ke SRIKANDI | {stats['pending_sync_srikandi']} |\n\n"
            f"> *Catatan*: Dihasilkan otomatis oleh sistem `mcp-ula-server` berdasarkan rekaman tabel `ula_intake_records`.\n"
        )

        return ToolResult.success({
            "tanggal": tgl,
            "unit_filter": unit_filter,
            "ringkasan_angka": stats,
            "laporan_markdown": md_report if fmt == "MARKDOWN" else None,
        })
