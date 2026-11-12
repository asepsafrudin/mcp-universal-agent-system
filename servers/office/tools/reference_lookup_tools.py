"""
Lookup Tools Referensi Resmi Ditjen Bina Pembangunan Daerah.

Menyediakan lookup deterministik untuk:
1. Struktur Organisasi Resmi (master_struktur_bangda_2025.json / Permendagri 9/2025).
2. Kode Klasifikasi Surat & Tata Penomoran (Permendagri 83/2022 & pola Srikandi Bangda).
"""
import asyncio
import json
import pathlib
from typing import Any, Dict, List

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_STRUKTUR_PATH = _ROOT / "storage" / "admin_data" / "struktur_organisasi" / "master_struktur_bangda_2025.json"

# Kode klasifikasi arsip Permendagri 83/2022 yang lazim digunakan di Ditjen Bina Bangda
_KLASIFIKASI_BANGDA: List[Dict[str, str]] = [
    {
        "kode": "100.4.4.1",
        "uraian": "Penyusunan dan Pencermatan Produk Hukum / Perundang-undangan (PUU)",
        "format_nd_puu": "100.4.4.1/        /PUU",
        "format_surat_bangda": "100.4.4.1/        /Bangda",
    },
    {
        "kode": "100.4.2",
        "uraian": "Produk Hukum Daerah / Harmonisasi / Inventarisasi Produk Hukum",
        "format_nd_sesditjen": "100.4.2/        /Set/Bangda",
        "format_surat_bangda": "100.4.2/        /Bangda",
    },
    {
        "kode": "100.4.2.1",
        "uraian": "Panitia Kerja Pemerintah / Rancangan Undang-Undang (RUU)",
        "format_surat_bangda": "100.4.2.1/        /Bangda",
    },
    {
        "kode": "100.4.2.3",
        "uraian": "Panitia Antar-Kementerian (PAK) / Rancangan Peraturan Presiden (RPerpres)",
        "format_surat_bangda": "100.4.2.3/        /Bangda",
    },
    {
        "kode": "100.4.3",
        "uraian": "Keputusan Menteri / Masukan Penyusunan Peraturan Menteri",
        "format_nd_sesditjen": "100.4.3/        /Set/Bangda",
        "format_surat_bangda": "100.4.3/        /Bangda",
    },
    {
        "kode": "400.5.2",
        "uraian": "Urusan Kesehatan Masyarakat / Pengendalian Penyakit & Zat Adiktif",
        "format_surat_bangda": "400.5.2/        /Bangda",
    },
    {
        "kode": "600.10.6",
        "uraian": "Sanitasi Permukiman / Program Percepatan Pembangunan Sanitasi Permukiman (PPSP)",
        "format_surat_bangda": "600.10.6/        /Bangda",
    },
    {
        "kode": "000.8",
        "uraian": "Perencanaan, Pengendalian, dan Evaluasi Pembangunan Daerah",
        "format_surat_bangda": "000.8/        /Bangda",
    },
]


def _search_struktur_sync(query: str) -> Dict[str, Any]:
    if not _STRUKTUR_PATH.is_file():
        return {"found": False, "error": f"Berkas master struktur tidak ditemukan: {_STRUKTUR_PATH}"}

    data = json.loads(_STRUKTUR_PATH.read_text(encoding="utf-8"))
    root_org = data.get("struktur_organisasi_lengkap", {})
    units = root_org.get("unit_kerja", [])
    q = query.strip().lower()

    matches: List[Dict[str, Any]] = []
    for u in units:
        unit_text = json.dumps(u, ensure_ascii=False).lower()
        if not q or q in unit_text:
            sub_names = []
            for s in u.get("sub_unit", []):
                sub_names.append(s.get("nama_bagian") or s.get("nama_subdit") or s.get("nama", ""))
            matches.append(
                {
                    "id": u.get("id"),
                    "nama_unit": u.get("nama_unit"),
                    "pimpinan": u.get("pimpinan", {}),
                    "sub_unit": [x for x in sub_names if x],
                }
            )
    return {
        "instansi": root_org.get("instansi", "DITJEN BINA PEMBANGUNAN DAERAH"),
        "sumber": str(_STRUKTUR_PATH.name),
        "count": len(matches),
        "matches": matches,
    }


def _search_klasifikasi_sync(query: str) -> Dict[str, Any]:
    q = query.strip().lower()
    if not q:
        matches = _KLASIFIKASI_BANGDA
    else:
        matches = [
            item
            for item in _KLASIFIKASI_BANGDA
            if q in item["kode"].lower() or q in item["uraian"].lower()
        ]
    return {
        "rujukan": "Permendagri Nomor 83 Tahun 2022 & Korpus Srikandi Ditjen Bina Bangda",
        "count": len(matches),
        "matches": matches,
    }


@register_tool
class LookupStrukturBangdaTool(BaseTool):
    """Mencari pejabat, jabatan, NIP, dan unit kerja resmi Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="lookup_struktur_bangda",
            description="Mengambil data struktur organisasi resmi Ditjen Bina Bangda (unit, pimpinan, NIP, sub-unit) dari master_struktur_bangda_2025.json.",
            returns="Objek JSON hasil pencarian struktur organisasi resmi",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Kata kunci pencarian (misal 'SUPD III', 'Sekretaris', 'Kesehatan', 'PEIPD'). Kosongkan untuk semua unit.",
                    required=False,
                    default="",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", ""))
        data = await asyncio.to_thread(_search_struktur_sync, query)
        return ToolResult.success(data)


@register_tool
class LookupKodeKlasifikasiSuratTool(BaseTool):
    """Mencari kode klasifikasi arsip Permendagri 83/2022 dan format nomor surat Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="lookup_kode_klasifikasi_surat",
            description="Mengambil kode klasifikasi nomor surat resmi Permendagri 83/2022 beserta format penomoran ND PUU, ND Sesditjen, dan Surat Dinas Bangda.",
            returns="Objek JSON daftar kode klasifikasi surat",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Kata kunci kode atau topik (misal '100.4', 'kesehatan', 'PAK', 'sanitasi'). Kosongkan untuk daftar lengkap.",
                    required=False,
                    default="",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", ""))
        data = await asyncio.to_thread(_search_klasifikasi_sync, query)
        return ToolResult.success(data)

