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
_KODEFIKASI_PATH = _ROOT / "storage" / "admin_data" / "kodefikasi" / "kodefikasi_arsip_full.json"
_FALLBACK_KODEFIKASI_PATH = _ROOT / "workspace" / "korespondensi-server" / "storage" / "data" / "kodefikasi_arsip_full.json"
_TAKSONOMI_PATH = _ROOT / "storage" / "admin_data" / "taksonomi" / "taksonomi_nota_dinas_bangda.json"
_PREFERENSI_PATH = _ROOT / "storage" / "admin_data" / "korpus_preseden" / "preferensi_redaksional_terpelajari.json"
_PRESEDEN_PATH = _ROOT / "storage" / "admin_data" / "korpus_preseden" / "preseden_naskah_dinas.json"
_SRIKANDI_DB_PATH = _ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"

# Master kode klasifikasi arsip Permendagri 83/2022 prioritas Ditjen Bina Bangda
_KLASIFIKASI_BANGDA_PRIORITAS: List[Dict[str, str]] = [
    {
        "kode": "100.4.3",
        "uraian": "Peraturan/Keputusan Menteri, termasuk rancangan awal sampai dengan rancangan akhir dan telaah hukum.",
        "format_nd_puu": "100.4.3/        /PUU",
        "format_nd_sesditjen": "100.4.3/        /Set/Bangda",
        "format_surat_bangda": "100.4.3/        /Bangda",
    },
    {
        "kode": "100.4.2",
        "uraian": "Rancangan Peraturan Perundang-undangan (RUU, RPP, RPerpres, Ranperda)",
        "format_nd_sesditjen": "100.4.2/        /Set/Bangda",
        "format_surat_bangda": "100.4.2/        /Bangda",
    },
    {
        "kode": "100.4.2.1",
        "uraian": "Rancangan Undang-undang atau Peraturan Pemerintah Pengganti Undang-undang (RUU/Perppu)",
        "format_nd_puu": "100.4.2.1/        /PUU",
        "format_nd_sesditjen": "100.4.2.1/        /Set/Bangda",
        "format_surat_bangda": "100.4.2.1/        /Bangda",
    },
    {
        "kode": "100.4.2.2",
        "uraian": "Rancangan Peraturan Pemerintah (RPP), termasuk naskah akademik dan telaah hukum",
        "format_nd_puu": "100.4.2.2/        /PUU",
        "format_nd_sesditjen": "100.4.2.2/        /Set/Bangda",
        "format_surat_bangda": "100.4.2.2/        /Bangda",
    },
    {
        "kode": "100.4.2.3",
        "uraian": "Rancangan Peraturan/Keputusan/Instruksi Presiden (RPerpres/RKeppres/RInpres)",
        "format_nd_puu": "100.4.2.3/        /PUU",
        "format_nd_sesditjen": "100.4.2.3/        /Set/Bangda",
        "format_surat_bangda": "100.4.2.3/        /Bangda",
    },
    {
        "kode": "100.4.2.4",
        "uraian": "Rancangan Peraturan Daerah (Ranperda / Rapergub / Raperbup), termasuk evaluasi dokumen",
        "format_nd_puu": "100.4.2.4/        /PUU",
        "format_nd_sesditjen": "100.4.2.4/        /Set/Bangda",
        "format_surat_bangda": "100.4.2.4/        /Bangda",
    },
    {
        "kode": "100.4.4.1",
        "uraian": "Instruksi/Surat Edaran Menteri (Inmen / SE Menteri)",
        "format_nd_puu": "100.4.4.1/        /PUU",
        "format_nd_sesditjen": "100.4.4.1/        /Set/Bangda",
        "format_surat_bangda": "100.4.4.1/        /Bangda",
    },
    {
        "kode": "100.4.4.2",
        "uraian": "Instruksi/Surat Edaran Setingkat Eselon I dan II",
        "format_nd_puu": "100.4.4.2/        /PUU",
        "format_nd_sesditjen": "100.4.4.2/        /Set/Bangda",
        "format_surat_bangda": "100.4.4.2/        /Bangda",
    },
    {
        "kode": "100.4.6",
        "uraian": "Standar/Pedoman/Prosedur Kerja/Juklak/Juknis Nasional/Instansional",
        "format_nd_puu": "100.4.6/        /PUU",
        "format_nd_sesditjen": "100.4.6/        /Set/Bangda",
        "format_surat_bangda": "100.4.6/        /Bangda",
    },
    {
        "kode": "100.4.7.1",
        "uraian": "Nota Kesepahaman / MoU / Perjanjian Kerjasama (PKS) Dalam Negeri",
        "format_nd_puu": "100.4.7.1/        /PUU",
        "format_nd_sesditjen": "100.4.7.1/        /Set/Bangda",
        "format_surat_bangda": "100.4.7.1/        /Bangda",
    },
    {
        "kode": "000.1.5",
        "uraian": "Rapat Pimpinan antara lain: Notula / Risalah Rapat / Laporan Rapat",
        "format_nd_puu": "000.1.5/        /PUU",
        "format_nd_sesditjen": "000.1.5/        /Set/Bangda",
        "format_surat_bangda": "000.1.5/        /Bangda",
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


_STRUKTUR_ALIASES: Dict[str, tuple[str, ...]] = {
    "supd i": ("supd_i", "supd 1", "supd_1"),
    "supd 1": ("supd_i",),
    "supd ii": ("supd_ii", "supd 2", "supd_2"),
    "supd 2": ("supd_ii",),
    "supd iii": ("supd_iii", "supd 3", "supd_3"),
    "supd 3": ("supd_iii",),
    "supd iv": ("supd_iv", "supd 4", "supd_4"),
    "supd 4": ("supd_iv",),
    "setditjen": ("sekretariat ditjen", "sekretariat"),
}


def _expand_struktur_queries(query: str) -> List[str]:
    """Ekspansi alias singkatan unit Bangda (mis. 'SUPD II' -> 'supd_ii', 'supd 2')."""
    q = " ".join(query.strip().lower().split())
    if not q:
        return []
    candidates = [q, q.replace(" ", "_"), q.replace("_", " ")]
    for alias, targets in _STRUKTUR_ALIASES.items():
        if q == alias:
            candidates.extend(targets)
    return list(dict.fromkeys(candidates))


def _search_struktur_sync(query: str, include_detail: bool = False) -> Dict[str, Any]:
    if not _STRUKTUR_PATH.is_file():
        return {"found": False, "error": f"Berkas master struktur tidak ditemukan: {_STRUKTUR_PATH}"}

    data = json.loads(_STRUKTUR_PATH.read_text(encoding="utf-8"))
    root_org = data.get("struktur_organisasi_lengkap", {})
    units = root_org.get("unit_kerja", [])
    queries = _expand_struktur_queries(query)
    with_detail = include_detail or bool(queries)

    import re as _re

    patterns = [
        _re.compile(rf"(?<![a-z0-9]){_re.escape(cand)}(?![a-z0-9])")
        for cand in queries
    ]
    matches: List[Dict[str, Any]] = []
    for u in units:
        unit_text = json.dumps(u, ensure_ascii=False).lower()
        if not patterns or any(p.search(unit_text) for p in patterns):
            sub_names = []
            for s in u.get("sub_unit", []):
                sub_names.append(s.get("nama_bagian") or s.get("nama_subdit") or s.get("nama", ""))
            entry: Dict[str, Any] = {
                "id": u.get("id"),
                "nama_unit": u.get("nama_unit"),
                "pimpinan": u.get("pimpinan", {}),
                "sub_unit": [x for x in sub_names if x],
            }
            if with_detail:
                entry["sub_unit_detail"] = u.get("sub_unit", [])
                if u.get("kelompok_jabatan_fungsional"):
                    entry["kelompok_jabatan_fungsional"] = u.get("kelompok_jabatan_fungsional")
            matches.append(entry)
    return {
        "instansi": root_org.get("instansi", "DITJEN BINA PEMBANGUNAN DAERAH"),
        "sumber": str(_STRUKTUR_PATH.name),
        "count": len(matches),
        "matches": matches,
    }


_CACHED_FULL_KODEFIKASI: List[Dict[str, str]] = []


def _load_full_kodefikasi() -> List[Dict[str, str]]:
    global _CACHED_FULL_KODEFIKASI
    if _CACHED_FULL_KODEFIKASI:
        return _CACHED_FULL_KODEFIKASI

    target_path = _KODEFIKASI_PATH if _KODEFIKASI_PATH.is_file() else _FALLBACK_KODEFIKASI_PATH
    if not target_path.is_file():
        _CACHED_FULL_KODEFIKASI = _KLASIFIKASI_BANGDA_PRIORITAS
        return _CACHED_FULL_KODEFIKASI

    try:
        raw_data = json.loads(target_path.read_text(encoding="utf-8"))
        flattened: List[Dict[str, str]] = []

        def walk(node: Dict[str, Any]):
            code = node.get("full_code") or node.get("code") or ""
            desc = node.get("description") or node.get("uraian") or ""
            if code and desc:
                flattened.append({
                    "kode": str(code),
                    "uraian": str(desc),
                    "format_nd_puu": f"{code}/        /PUU",
                    "format_nd_sesditjen": f"{code}/        /Set/Bangda",
                    "format_surat_bangda": f"{code}/        /Bangda",
                })
            for child in node.get("children", []):
                walk(child)

        if isinstance(raw_data, list):
            for item in raw_data:
                walk(item)
        elif isinstance(raw_data, dict):
            walk(raw_data)

        _CACHED_FULL_KODEFIKASI = flattened if flattened else _KLASIFIKASI_BANGDA_PRIORITAS
    except Exception:
        _CACHED_FULL_KODEFIKASI = _KLASIFIKASI_BANGDA_PRIORITAS

    return _CACHED_FULL_KODEFIKASI


def _search_klasifikasi_sync(query: str) -> Dict[str, Any]:
    q = query.strip().lower()
    full_list = _load_full_kodefikasi()

    if not q:
        # Default kembalikan master prioritas Bangda
        matches = _KLASIFIKASI_BANGDA_PRIORITAS
    else:
        # Cari dulu di daftar prioritas
        seen_codes = set()
        matches = []

        for item in _KLASIFIKASI_BANGDA_PRIORITAS:
            if q in item["kode"].lower() or q in item["uraian"].lower():
                matches.append(item)
                seen_codes.add(item["kode"])

        # Lengkapi dari database penuh
        for item in full_list:
            if item["kode"] not in seen_codes:
                if q in item["kode"].lower() or q in item["uraian"].lower():
                    matches.append(item)
                    seen_codes.add(item["kode"])

    return {
        "rujukan": "Permendagri Nomor 83 Tahun 2022 (Database Otoritatif Kemendagri & Bangda)",
        "count": len(matches),
        "matches": matches[:30],  # Batasi agar tidak overflow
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
                ToolParameter(
                    name="include_detail",
                    type="boolean",
                    description="Sertakan detail kepala bagian/subdit, tim kerja, dan kelompok jabatan fungsional (otomatis aktif bila query diisi).",
                    required=False,
                    default=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", ""))
        include_detail = bool(payload.get("include_detail", False))
        data = await asyncio.to_thread(_search_struktur_sync, query, include_detail)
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


def _load_taksonomi_raw() -> Dict[str, Any]:
    if _TAKSONOMI_PATH.exists():
        try:
            with open(_TAKSONOMI_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _lookup_taksonomi_sync(kategori: str = "", tier: str = "") -> Dict[str, Any]:
    raw_data = _load_taksonomi_raw()
    klaster_map = raw_data.get("klaster_taksonomi", {})
    pantangan = raw_data.get("pantangan_redaksional", {})
    checklist = raw_data.get("checklist_7_gerbang", [])

    kategori_clean = (kategori or "").strip().lower()
    tier_clean = (tier or "").strip().lower().replace("-", "").replace("_", "")

    # Filter klaster
    matched_klaster = {}
    if not kategori_clean or kategori_clean in ("all", "semua"):
        matched_klaster = klaster_map
    else:
        for k, v in klaster_map.items():
            if kategori_clean in k.lower() or kategori_clean in v.get("nama", "").lower() or kategori_clean in v.get("kode_klasifikasi", ""):
                matched_klaster[k] = v

    # Jika spesifik tier diminta, saring output pembuka/penutup agar fokus
    if tier_clean in ("tier1", "tier2", "tier3", "1", "2", "3"):
        t_key = f"tier{tier_clean[-1]}"
        filtered_klaster = {}
        for k, v in matched_klaster.items():
            item = dict(v)
            if "format_nomor" in item and isinstance(item["format_nomor"], dict):
                item["format_nomor_fokus"] = item["format_nomor"].get(t_key)
            if "formula_pembuka" in item and isinstance(item["formula_pembuka"], dict):
                item["formula_pembuka_fokus"] = item["formula_pembuka"].get(t_key)
            if "formula_penutup_aksi" in item and isinstance(item["formula_penutup_aksi"], dict):
                item["formula_penutup_aksi_fokus"] = item["formula_penutup_aksi"].get(t_key)
            filtered_klaster[k] = item
        matched_klaster = filtered_klaster

    return {
        "status": "success",
        "rujukan": "Taksonomi Redaksional & Formula Naskah Dinas Ditjen Bina Pembangunan Daerah (Permendagri 1/2023 & 83/2022)",
        "parameter_filter": {
            "kategori": kategori_clean or "semua",
            "tier": tier_clean or "semua",
        },
        "jumlah_klaster_ditemukan": len(matched_klaster),
        "klaster_taksonomi": matched_klaster,
        "pantangan_redaksional": pantangan,
        "checklist_7_gerbang": checklist,
        "petunjuk_penggunaan_agent": (
            "Gunakan formula_pembuka dan formula_penutup_aksi sesuai tier tujuan. "
            "Patuhi sekuens_batang_tubuh butir a s.d. d secara bertingkat. "
            "Pastikan pantangan_redaksional ditaati sepenuhnya sebelum menyajikan preview_nota_dinas_markdown."
        ),
    }


@register_tool
class LookupTaksonomiNotaDinasTool(BaseTool):
    """Mengambil rumus taksonomi redaksional, formula kalimat, kode klasifikasi, dan checklist kualitas Naskah Dinas Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="lookup_taksonomi_nota_dinas",
            description=(
                "Mengambil rumus taksonomi resmi penyusunan Nota Dinas Ditjen Bina Bangda berbasis Permendagri 1/2023 & 83/2022. "
                "Menghasilkan kode klasifikasi otomatis, formula paragraf pembuka (F_buka), urutan sekuens butir analisis (a-d), "
                "formula permohonan aksi penutup (F_tutup), pantangan bahasa dapur internal/kata asing, serta checklist 7-gerbang kualitas."
            ),
            returns="Objek JSON taksonomi redaksional dan formula naskah dinas",
            parameters=[
                ToolParameter(
                    name="kategori",
                    type="string",
                    description=(
                        "Kategori naskah dinas atau kata kunci substansi: 'sk_kpa', 'ranperda', 'ruu_rpp_perpres', "
                        "'laporan_rapat', 'surat_edaran', 'pedoman_juknis'. Kosongkan atau isi 'all' untuk semua klaster."
                    ),
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="tier",
                    type="string",
                    description="Tingkatan hirarki naskah: 'tier1' (PUU -> Sesditjen), 'tier2' (Sesditjen -> Dirjen), atau 'tier3' (Dirjen -> Sekjen/Menteri). Kosongkan untuk semua tier.",
                    required=False,
                    default="",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        kategori = str(payload.get("kategori", ""))
        tier = str(payload.get("tier", ""))
        data = await asyncio.to_thread(_lookup_taksonomi_sync, kategori, tier)
        return ToolResult.success(data)


def _load_json_safe(p: pathlib.Path) -> Dict[str, Any]:
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _search_srikandi_preseden_sync(query: str = "", limit: int = 10) -> List[Dict[str, Any]]:
    """Cari naskah dinas dan cuplikan lampiran dari database hasil scraping SRIKANDI."""
    import sqlite3

    if not _SRIKANDI_DB_PATH.is_file():
        return []

    q = (query or "").strip()
    limit_val = max(1, min(limit, 50))
    results: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()

    try:
        uri = f"file:{_SRIKANDI_DB_PATH}?mode=ro"
        with sqlite3.connect(uri, uri=True, timeout=5.0) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            if q:
                like = f"%{q}%"
                cur.execute(
                    """
                    SELECT id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                           penerima, perihal, status_disposisi, isi_ringkas, local_file_path
                    FROM srikandi_surat
                    WHERE nomor_naskah LIKE ? OR perihal LIKE ? OR pengirim LIKE ?
                          OR penerima LIKE ? OR COALESCE(isi_ringkas, '') LIKE ?
                    ORDER BY id DESC LIMIT ?
                    """,
                    (like, like, like, like, like, limit_val),
                )
            else:
                cur.execute(
                    """
                    SELECT id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                           penerima, perihal, status_disposisi, isi_ringkas, local_file_path
                    FROM srikandi_surat
                    ORDER BY id DESC LIMIT ?
                    """,
                    (limit_val,),
                )

            for r in cur.fetchall():
                nomor = (r["nomor_naskah"] or "-").strip()
                seen_keys.add(nomor)
                results.append(
                    {
                        "id": f"srikandi_surat:{r['id']}",
                        "sumber": "srikandi_surat",
                        "modul": r["module_source"] or "verifikasi_naskah",
                        "nomor_naskah": nomor,
                        "tanggal_naskah": r["tanggal_naskah"] or "-",
                        "perihal": r["perihal"] or "-",
                        "pengirim": r["pengirim"] or "-",
                        "penerima": r["penerima"] or "-",
                        "status_disposisi": r["status_disposisi"] or "-",
                        "isi_ringkas": (r["isi_ringkas"] or "")[:350],
                        "local_file_path": r["local_file_path"] or "",
                    }
                )

            if q and len(results) < limit_val:
                need = limit_val - len(results)
                like = f"%{q}%"
                cur.execute(
                    """
                    SELECT id, nomor_naskah, perihal, tanggal_naskah, pengirim, filename, chunk_text
                    FROM srikandi_vector_index
                    WHERE chunk_text LIKE ? OR perihal LIKE ? OR nomor_naskah LIKE ? OR filename LIKE ?
                    ORDER BY id DESC LIMIT ?
                    """,
                    (like, like, like, like, need * 2),
                )
                for vr in cur.fetchall():
                    nomor = (vr["nomor_naskah"] or "-").strip()
                    fname = (vr["filename"] or "").strip()
                    key = f"{nomor}::{fname}"
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    results.append(
                        {
                            "id": f"srikandi_vector:{vr['id']}",
                            "sumber": "srikandi_vector_index",
                            "nomor_naskah": nomor,
                            "tanggal_naskah": vr["tanggal_naskah"] or "-",
                            "perihal": vr["perihal"] or "-",
                            "pengirim": vr["pengirim"] or "-",
                            "filename": fname,
                            "cuplikan_teks": " ".join((vr["chunk_text"] or "").split())[:400],
                        }
                    )
                    if len(results) >= limit_val:
                        break
    except Exception:
        return []

    return results[:limit_val]


def _query_preseden_sync(query: str = "", kategori: str = "all", limit: int = 10) -> Dict[str, Any]:
    q = (query or "").strip().lower()
    kat = (kategori or "all").strip().lower()

    preferensi_data = _load_json_safe(_PREFERENSI_PATH)
    preseden_data = _load_json_safe(_PRESEDEN_PATH)

    golden_rules = preferensi_data.get("aturan_emas_terpelajari", [])
    feedback_per_cat = preferensi_data.get("koleksi_masukan_per_kategori", {})
    all_preseden = preseden_data.get("preseden_naskah_dinas", [])

    matched_rules = []
    if kat != "srikandi":
        for r in golden_rules:
            r_text = f"{r.get('id', '')} {r.get('kategori', '')} {r.get('aturan', '')} {r.get('dasar_pembelajaran', '')}".lower()
            if not q or q in r_text:
                matched_rules.append(r)

    matched_preseden = []
    if kat != "srikandi":
        for p in all_preseden:
            p_text = f"{p.get('hal', '')} {p.get('nomor', '')} {p.get('tool', '')} {p.get('opening', '')} {p.get('closing_request', '')}".lower()
            if not q or q in p_text:
                matched_preseden.append(p)

    matched_feedback = []
    if kat not in ("naskah_riil", "srikandi"):
        for cat_name, items in feedback_per_cat.items():
            if kat not in ("all", "semua") and kat != cat_name.lower():
                continue
            for item in items:
                f_text = f"{item.get('pesan_pengguna', '')} {' '.join(item.get('kata_kunci', []))}".lower()
                if not q or q in f_text:
                    matched_feedback.append(item)

    limit_val = max(1, min(limit, 50))
    matched_srikandi: List[Dict[str, Any]] = []
    if kat in ("all", "semua", "naskah_riil", "srikandi"):
        matched_srikandi = _search_srikandi_preseden_sync(query=query, limit=limit_val)

    return {
        "status": "success",
        "query": q,
        "kategori_filter": kat,
        "hasil": {
            "aturan_emas_cocok": matched_rules,
            "preseden_naskah_cocok": matched_preseden[:limit_val],
            "preseden_srikandi_cocok": matched_srikandi,
            "masukan_pengguna_relevan": matched_feedback[:limit_val],
        },
        "statistik": {
            "total_aturan_cocok": len(matched_rules),
            "total_preseden_cocok": len(matched_preseden),
            "total_srikandi_cocok": len(matched_srikandi),
            "total_masukan_cocok": len(matched_feedback),
        },
        "petunjuk_agent": (
            "Gunakan preseden naskah cocok dan preseden_srikandi_cocok sebagai benchmark redaksional. "
            "Patuhi aturan emas cocok agar tidak mengulangi koreksi pengguna di masa lalu."
        ),
    }


@register_tool
class QueryPresedenNaskahDinasTool(BaseTool):
    """Mencari preseden naskah dinas riil, arsip hasil scraping SRIKANDI, dan aturan preferensi terpelajari."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="query_preseden_naskah_dinas",
            description=(
                "Mencari contoh preseden naskah dinas masa lalu, draf nota dinas resmi yang pernah diterbitkan, "
                "database naskah & lampiran hasil scraping SRIKANDI (srikandi_korespondensi.db), "
                "serta aturan emas (golden rules) preferensi pengguna hasil ekstraksi 230+ sesi percakapan Gemini."
            ),
            returns="Objek JSON hasil pencarian preseden naskah dinas, arsip SRIKANDI, dan preferensi terpelajari",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="Kata kunci pencarian (misal 'tim penilai', 'keuangan', 'pipk', 'ranperda', 'sk kpa', 'undangan'). Kosongkan untuk semua preseden.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="kategori",
                    type="string",
                    description="Filter kategori: 'tata_istilah', 'koordinasi_unit', 'tata_letak', 'penomoran_register', 'naskah_riil', 'srikandi', atau 'all'.",
                    required=False,
                    default="all",
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil yang dikembalikan (default 10, maksimal 50).",
                    required=False,
                    default=10,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", ""))
        kategori = str(payload.get("kategori", "all"))
        limit = int(payload.get("limit", 10))
        data = await asyncio.to_thread(_query_preseden_sync, query, kategori, limit)
        return ToolResult.success(data)



