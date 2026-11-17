"""
Perkakas Validasi Pra-Kirim & Klasifikasi Naskah ULA.

Memeriksa kelengkapan kode klasifikasi kearsipan (Permendagri 83/2022),
kelengkapan lampiran, dan format sebelum naskah diajukan ke pimpinan / diunggah ke SRIKANDI.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool

logger = logging.getLogger(__name__)


@register_tool
class ULACheckKlasifikasiDanPraKirimTool(BaseTool):
    """Pemeriksaan kelengkapan kode klasifikasi, lampiran, dan format pra-kirim naskah dinas."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_check_klasifikasi_dan_pra_kirim",
            description=(
                "Memeriksa kelengkapan kode klasifikasi kearsipan (Permendagri 83/2022), "
                "kesesuaian format jenis naskah, dan kelengkapan lampiran sebelum surat diajukan "
                "ke pimpinan atau diunggah ke SRIKANDI guna mencegah penolakan (retur verifikasi)."
            ),
            parameters=[
                ToolParameter(
                    name="jenis_naskah",
                    type="string",
                    description="Jenis naskah: SURAT_DINAS, NOTA_DINAS, SURAT_EDARAN, KEPUTUSAN, atau UNDANGAN",
                    required=True,
                ),
                ToolParameter(
                    name="kode_klasifikasi",
                    type="string",
                    description="Kode klasifikasi arsip (contoh: 100.4.3, 050.13, 100.4.2)",
                    required=True,
                ),
                ToolParameter(
                    name="unit_pengolah",
                    type="string",
                    description="Unit pengolah / asal naskah (contoh: DIT_SUPD_II, SUBDIT_PUU, SETDITJEN)",
                    required=True,
                ),
                ToolParameter(
                    name="daftar_lampiran",
                    type="array",
                    description="Daftar nama berkas lampiran yang disertakan",
                    required=False,
                    default=[],
                ),
                ToolParameter(
                    name="perihal",
                    type="string",
                    description="Teks perihal naskah untuk validasi kesesuaian dengan kode klasifikasi",
                    required=False,
                    default=None,
                ),
            ],
            returns="JSON berisikan checklist_lolos, daftar_temuan, dan butuh_konfirmasi_petugas",
            examples=[
                (
                    '{"jenis_naskah": "SURAT_DINAS", "kode_klasifikasi": "100.4.3", '
                    '"unit_pengolah": "SUBDIT_PUU", "daftar_lampiran": ["draft_ranperda.docx"]}'
                )
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        jenis = str(payload.get("jenis_naskah", "")).strip().upper()
        kode = str(payload.get("kode_klasifikasi", "")).strip()
        unit = str(payload.get("unit_pengolah", "")).strip()
        lampiran = payload.get("daftar_lampiran") or []
        perihal = payload.get("perihal")

        if not jenis:
            return ToolResult.failure("Parameter 'jenis_naskah' wajib diisi.", "INVALID_PARAMETER")
        if not kode:
            return ToolResult.failure("Parameter 'kode_klasifikasi' wajib diisi.", "INVALID_PARAMETER")

        findings: List[str] = []
        is_valid_format = bool(re.match(r"^[0-9]+(\.[0-9]+)*$", kode))
        if not is_valid_format:
            findings.append(f"Format kode klasifikasi '{kode}' tidak standar (seharusnya pola angka bertitik, misal 100.4.3).")

        # Validasi lampiran jika perihal menyebut lampiran
        if perihal and ("lampiran" in perihal.lower() or "terlampir" in perihal.lower()):
            if not lampiran:
                findings.append("Perihal menyebutkan adanya berkas lampiran, namun 'daftar_lampiran' kosong.")

        # Validasi naskah dinas internal vs eksternal
        if jenis == "NOTA_DINAS" and "KEMENTERIAN" in unit.upper() and "BANGDA" not in unit.upper():
            findings.append("Nota Dinas hanya digunakan untuk korespondensi internal lingkup Ditjen / Kementerian.")

        checklist_lolos = len(findings) == 0

        return ToolResult.success({
            "jenis_naskah": jenis,
            "kode_klasifikasi": kode,
            "unit_pengolah": unit,
            "jumlah_lampiran": len(lampiran),
            "checklist_lolos": checklist_lolos,
            "daftar_temuan": findings,
            "butuh_konfirmasi_petugas": not checklist_lolos,
            "rekomendasi": (
                "Naskah telah memenuhi parameter kelengkapan pra-kirim."
                if checklist_lolos
                else "Harap tinjau kembali temuan di atas sebelum diajukan ke pimpinan / SRIKANDI."
            ),
        })
