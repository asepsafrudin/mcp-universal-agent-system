"""
Research Tools — MCP Legal & Research Server.

Menyediakan tool riset berbasis Vane / SearxNG + Groq AI Synthesis
untuk pencarian web regulasi dan pendalaman hukum Indonesia.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from core.shared.legal import VaneConnector, normalize_research_namespace
from core.shared.legal.research.vane_connector import search_local_legal_database

logger = logging.getLogger("servers.legal.research")

_connector: Optional[VaneConnector] = None


def _get_connector() -> VaneConnector:
    """Singleton getter untuk VaneConnector."""
    global _connector
    if _connector is None:
        _connector = VaneConnector()
    return _connector


def _generate_sub_queries(query: str) -> List[str]:
    """Hasilkan sub-queries sederhana dari topik utama."""
    return [
        f"dasar hukum {query}",
        f"implementasi regulasi {query}",
        f"analisis kewenangan {query}",
    ]


@register_tool
class VaneSearchTool(BaseTool):
    """Pencarian web dengan sintesis AI via Vane/Groq."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vane_search",
            description="Pencarian web real-time dengan sintesis AI dan sitasi sumber resmi Indonesia.",
            returns="Objek JSON berisi answer ter-sitasi dan sources",
            parameters=[
                ToolParameter(name="query", type="string", description="Pertanyaan atau topik yang ingin diriset", required=True),
                ToolParameter(name="num_results", type="integer", description="Jumlah sumber web yang diambil (default: 8)", default=8),
                ToolParameter(name="mode", type="string", description="Mode pencarian: speed | balanced | quality", default="balanced"),
                ToolParameter(name="system_prompt", type="string", description="System prompt kustom untuk memengaruhi gaya sintesis", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", "")).strip()
        if not query:
            return ToolResult.failure("Parameter 'query' wajib diisi.", error_code="invalid_params")

        num_results = int(payload.get("num_results", 8))
        mode = str(payload.get("mode", "balanced")).strip().lower()
        system_prompt = payload.get("system_prompt")

        if mode == "speed":
            num_results = min(num_results, 5)
        elif mode == "quality":
            num_results = max(num_results, 10)

        try:
            conn = _get_connector()
            result = await conn.research_async(
                query=query,
                num_results=num_results,
                system_prompt=system_prompt,
                mode=mode,
                model="qwen/qwen3.6-27b",
            )
            result["query"] = query
            result["mode"] = mode
            return ToolResult.success(result)
        except Exception as exc:
            logger.error("[vane_search] Gagal eksekusi: %s", exc)
            return ToolResult.failure(f"Gagal melakukan pencarian riset: {exc}", error_code="vane_error")


@register_tool
class VaneLegalSearchTool(BaseTool):
    """Riset hukum Indonesia dengan konteks regulasi spesifik."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vane_legal_search",
            description="Riset hukum spesifik Indonesia dengan sintesis doktrin dan referensi perundang-undangan.",
            returns="Objek JSON hasil riset hukum berbobot regulasi",
            parameters=[
                ToolParameter(name="query", type="string", description="Pertanyaan hukum atau topik regulasi", required=True),
                ToolParameter(name="regulation", type="string", description="Regulasi referensi (contoh: UU 23/2014, PP 2/2018)", default="UU 23/2014"),
                ToolParameter(name="num_results", type="integer", description="Jumlah sumber pencarian", default=10),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query", "")).strip()
        if not query:
            return ToolResult.failure("Parameter 'query' wajib diisi.", error_code="invalid_params")

        regulation = str(payload.get("regulation", "UU 23/2014")).strip()
        num_results = int(payload.get("num_results", 10))

        legal_system_prompt = (
            f"Anda adalah ahli hukum tata negara dan perundang-undangan Indonesia yang spesialis dalam {regulation}. "
            f"Analisis pertanyaan berikut dengan mengacu secara ketat pada ketentuan hukum dari sumber resmi yang diberikan. "
            f"ATURAN ANTI-HALUSINASI WAJIB:\n"
            f"1. DILARANG mengarang nomor pasal, ayat, atau judul UU yang tidak tertulis di dalam teks sumber. Jika rincian pasal spesifik tidak tercantum di sumber, sebutkan secara jujur dan rujuk pada substansi abstrak/status perubahan resmi yang tersedia.\n"
            f"2. Verifikasi kesesuaian Nomor, Tahun, dan Judul UU: jangan pernah mencampuradukkan UU No. 3 Tahun 2020 tentang Perubahan atas UU No. 4 Tahun 2009 tentang Pertambangan Mineral dan Batubara (UU Minerba) dengan UU No. 3 Tahun 2022 tentang Ibu Kota Negara (IKN). Demikian pula, UU Cipta Kerja adalah UU No. 11 Tahun 2020 yang telah dicabut dan ditetapkan kembali melalui UU No. 6 Tahun 2023 (Penetapan Perppu No. 2 Tahun 2022).\n"
            f"3. Apabila sumber memuat '[DOSSIER-RESMI-BPK]' atau 'STATUS PERATURAN' dari peraturan.bpk.go.id, gunakan seluruh daftar UU pengubah dan Putusan MK di dalamnya secara lengkap (UU 2/2015, UU 9/2015, Putusan MK 137/PUU-XIII/2015 & 56/PUU-XIV/2016 tentang Pasal 251, UU 17/2019 Sumber Daya Air, UU 3/2020 Minerba, UU 11/2020 jo. UU 6/2023 Cipta Kerja Pasal 408 & Lampiran, serta UU 1/2022 HKPD Pasal 189).\n"
            f"Sertakan: (1) Dasar hukum/pasal yang relevan dan terverifikasi, (2) Penjelasan substantif perubahan kewenangan & urusan yang dihapus/ditarik, "
            f"(3) Implikasi praktis bagi pemerintah daerah, (4) Sitasi sumber terpercaya. "
            f"Gunakan terminologi hukum Bahasa Indonesia baku."
        )

        try:
            conn = _get_connector()
            local_hits = await asyncio.to_thread(search_local_legal_database, f"{query} {regulation}".strip(), 5)
            has_official_hits = any(
                str(h.get("engine", "")).startswith(("live_portal:", "postgres:nspk"))
                for h in local_hits
            )
            web_results: List[Dict[str, str]] = []
            if not has_official_hits or len(local_hits) < 2:
                web_results = await conn.search_web_async(f"{query} {regulation}".strip(), num_results=num_results)
            combined_sources = local_hits + [w for w in web_results if w.get("url") not in {h.get("url") for h in local_hits}]

            if combined_sources:
                result = await conn.synthesize_async(
                    query=f"{query} ({regulation})",
                    search_results=combined_sources[: max(num_results, len(local_hits))],
                    system_prompt=legal_system_prompt,
                    model="qwen/qwen3.6-27b",
                    enrich_with_lightpanda=len(local_hits) == 0,
                )
            else:
                result = await conn.research_async(
                    query=f"{query} {regulation}",
                    num_results=num_results,
                    system_prompt=legal_system_prompt,
                    model="qwen/qwen3.6-27b",
                    mode="quality",
                )
            result["query"] = query
            result["regulation"] = regulation
            result["local_db_matches"] = len(local_hits)
            return ToolResult.success(result)
        except Exception as exc:
            logger.error("[vane_legal_search] Gagal eksekusi: %s", exc)
            return ToolResult.failure(f"Gagal melakukan riset hukum: {exc}", error_code="vane_legal_error")


@register_tool
class VaneDeepResearchTool(BaseTool):
    """Riset mendalam multi-query dengan sintesis komprehensif."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vane_deep_research",
            description="Riset hukum komprehensif multi-tahap menggabungkan beberapa sub-kueri regulasi.",
            returns="Laporan komprehensif beserta kumpulan sumber sitasi unik",
            parameters=[
                ToolParameter(name="query", type="string", description="Topik utama riset hukum", required=True),
                ToolParameter(name="sub_queries", type="array", description="Daftar kueri turunan opsional", required=False),
                ToolParameter(name="namespace", type="string", description="Namespace identitas riset", default="puu:regulasi:pencari"),
                ToolParameter(name="save_to_kb", type="boolean", description="Apakah hasil disimpan ke persistent knowledge", default=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        query = str(payload.get("query") or payload.get("main_query", "")).strip()
        if not query:
            return ToolResult.failure("Parameter 'query' wajib diisi.", error_code="invalid_params")

        sub_queries = payload.get("sub_queries")
        if not sub_queries or not isinstance(sub_queries, list):
            sub_queries = _generate_sub_queries(query)

        namespace = normalize_research_namespace(payload.get("namespace"))
        all_queries = [query] + sub_queries[:3]  # Batasi maksimal 4 kueri untuk latensi stabil

        sections: List[Dict[str, Any]] = []
        all_sources: Dict[str, Any] = {}

        conn = _get_connector()
        local_hits = await asyncio.to_thread(search_local_legal_database, query, 5)
        if local_hits:
            local_summary_lines = [
                f"- **{h.get('title')}** (`{h.get('url')}`)\n  {h.get('snippet', '')[:400]}"
                for h in local_hits
            ]
            sections.append({
                "query": f"[Database Regulasi Internal MCP] {query}",
                "answer": "Ditemukan referensi terverifikasi dari Database Regulasi & MemForge Internal:\n" + "\n".join(local_summary_lines),
                "model": "postgres+local_catalog",
            })
            for h in local_hits:
                url = h.get("url", "")
                if url and url not in all_sources:
                    all_sources[url] = h

        for idx, q in enumerate(all_queries):
            try:
                res = await conn.research_async(
                    query=q,
                    num_results=6,
                    mode="balanced",
                )
                if res.get("success"):
                    sections.append({
                        "query": q,
                        "answer": res.get("answer", ""),
                        "model": res.get("model_used", ""),
                    })
                    for s in res.get("sources", []):
                        url = s.get("url", "")
                        if url and url not in all_sources:
                            all_sources[url] = s
            except Exception as exc:
                logger.warning("[vane_deep_research] Sub-query '%s' gagal: %s", q, exc)

        if not sections:
            return ToolResult.failure("Seluruh sub-kueri riset mendalam tidak menghasilkan respons.", error_code="vane_empty")

        combined_summary = "\n\n".join(
            f"### {s['query']}\n{s['answer']}" for s in sections
        )

        save_to_kb = bool(payload.get("save_to_kb", False))
        kb_result: Optional[Dict[str, Any]] = None
        if save_to_kb:
            kb_result = await conn.save_to_memforge_async(
                result={
                    "query": query,
                    "answer": combined_summary,
                    "sources": list(all_sources.values()),
                },
                namespace=namespace,
            )

        return ToolResult.success({
            "main_query": query,
            "summary": combined_summary,
            "sections": sections,
            "all_sources": list(all_sources.values()),
            "total_sources": len(all_sources),
            "namespace": namespace,
            "saved_to_kb": bool(kb_result and kb_result.get("success")),
            "kb_result": kb_result,
        })


@register_tool
class VaneScrapeUrlTool(BaseTool):
    """Ekstraksi cepat konten URL web/portal regulasi ke Markdown bersih via Lightpanda V8."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vane_scrape_url",
            description=(
                "Ekstrak isi halaman web atau portal regulasi menjadi Markdown bersih menggunakan "
                "Lightpanda Headless Browser (Zig V8 + reader-mode `--strip-mode clutter`)."
            ),
            returns="Objek JSON berisi markdown bersih, jumlah karakter, dan engine scraper",
            parameters=[
                ToolParameter(name="url", type="string", description="URL halaman web yang akan diekstrak", required=True),
                ToolParameter(name="timeout", type="integer", description="Batas waktu ekstraksi dalam detik (default: 15)", default=15),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        url = str(payload.get("url", "")).strip()
        if not url or not url.startswith(("http://", "https://")):
            return ToolResult.failure("Parameter 'url' wajib berupa tautan http/https yang valid.", error_code="invalid_params")

        timeout = int(payload.get("timeout", 15))
        try:
            conn = _get_connector()
            res = await conn.scrape_url_async(url=url, timeout=timeout)
            if not res.get("success"):
                return ToolResult.failure(res.get("error", "Gagal mengekstrak URL."), error_code="scrape_failed")
            return ToolResult.success(res)
        except Exception as exc:
            logger.error("[vane_scrape_url] Gagal eksekusi: %s", exc)
            return ToolResult.failure(f"Gagal mengekstrak URL: {exc}", error_code="vane_scrape_error")


@register_tool
class Vane7PillarsAnalyzeTool(BaseTool):
    """Analisis 7 Pilar DIM v2.0 & Matriks Disposisi (Track A Ditjen PP & Ditjen Bangda)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="vane_7pillars_analyze",
            description=(
                "Evaluasi draf regulasi daerah/nasional menggunakan kerangka 7 Pilar DIM v2.0 "
                "(Kewenangan UU 23/2014, Kelembagaan OPD, Hierarki UU 12/2011, SDM/PPNS, Finansial UU HKPD 1/2022, "
                "Sarpras SPBE, Prosedur/SPM) beserta Matriks Disposisi 6 Kode Resmi (APPROVED, PARKING_LOT, "
                "ENCLAVE, ALTERNATIVE_VEHICLE, OUT_OF_SCOPE, FUTURE_AGENDA)."
            ),
            returns="Laporan analisis 7 Pilar DIM v2.0 dan Matriks Disposisi",
            parameters=[
                ToolParameter(name="title", type="string", description="Judul rancangan peraturan (Raperda/Raperkada/RUU)", required=True),
                ToolParameter(name="draft_content", type="string", description="Teks draf pasal atau materi muatan regulasi", required=False),
                ToolParameter(name="context", type="string", description="Catatan konteks tambahan atau isu krusial", required=False),
                ToolParameter(name="metadata", type="object", description="Metadata tambahan (daerah, tahun, pemrakarsa)", required=False),
                ToolParameter(name="save_to_kb", type="boolean", description="Simpan ringkasan ke MemForge LTM", default=False),
                ToolParameter(name="namespace", type="string", description="Namespace MemForge (default: puu:regulasi:pencari)", default="puu:regulasi:pencari"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        title = str(payload.get("title", "")).strip()
        draft_content = str(payload.get("draft_content") or payload.get("text", "")).strip()
        if not title and not draft_content:
            return ToolResult.failure("Parameter 'title' atau 'draft_content' wajib diisi.", error_code="invalid_params")
        if not title:
            title = draft_content.splitlines()[0][:80].strip("# \t") or "Evaluasi 7 Pilar DIM v2.0"

        context_notes = str(payload.get("context") or payload.get("context_notes", "")).strip() or None
        metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
        save_to_kb = bool(payload.get("save_to_kb", False))
        namespace = normalize_research_namespace(payload.get("namespace"))

        try:
            conn = _get_connector()
            res = await conn.synthesize_7_pillars_async(
                title=title,
                metadata=metadata,
                draft_text=draft_content,
                context_notes=context_notes,
            )
            if not res.get("success"):
                return ToolResult.failure(res.get("error", "Gagal melakukan analisis 7 Pilar."), error_code="vane_7pillars_error")

            saved = False
            kb_res = None
            if save_to_kb:
                kb_res = await conn.save_to_memforge_async(
                    result={
                        "query": f"Analisis 7 Pilar DIM: {title}",
                        "answer": res.get("analysis_7pillars", ""),
                        "sources": [],
                    },
                    namespace=namespace,
                )
                saved = bool(kb_res and kb_res.get("success"))

            res["saved_to_kb"] = saved
            if kb_res:
                res["kb_result"] = kb_res
            return ToolResult.success(res)
        except Exception as exc:
            logger.error("[vane_7pillars_analyze] Gagal eksekusi: %s", exc)
            return ToolResult.failure(f"Gagal analisis 7 pilar: {exc}", error_code="vane_7pillars_error")

