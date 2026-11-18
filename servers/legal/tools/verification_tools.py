"""
Verification & Analysis Tools — MCP Legal & Research Server.

Menyediakan perkakas uji materiil perundang-undangan, validasi kewenangan
urusan pemerintahan konkuren (UU 23/2014), uji hierarki (UU 12/2011),
matriks e-harmonisasi, dan formulasi Legal Opinion IRAC.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from shared.legal import (
    HarmonizationGatekeeper,
    LegalIssue,
    LegalOpinionAgent,
    RuleReference,
    classify_instrument_type,
    detect_portfolio_overlap,
    generate_skb_framework,
    parse_regulation_text,
    run_full_hierarchy_audit,
)

logger = logging.getLogger("servers.legal.verification")


@register_tool
class LegalVerifyJurisdictionTool(BaseTool):
    """Analisis batas kewenangan portofolio K/L & pemda sesuai UU 23/2014."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_verify_jurisdiction",
            description="Mendeteksi irisan kewenangan antar-K/L atau Pemda (UU 23/2014) dan menghasilkan framework SKB bila relevan.",
            returns="Hasil audit kewenangan portofolio K/L dan pemetaan urusan konkuren",
            parameters=[
                ToolParameter(name="text", type="string", description="Teks naskah/regulasi yang akan diverifikasi kewenangannya", required=False),
                ToolParameter(name="regulation_text", type="string", description="Alias untuk teks regulasi", required=False),
                ToolParameter(name="primary_kl", type="string", description="Kementerian/Lembaga utama yang dituju (contoh: KEMENDAGRI)", default="KEMENDAGRI"),
                ToolParameter(name="tingkat_pemerintahan", type="string", description="Tingkat pemerintahan (provinsi / kabkota / pusat)", required=False),
                ToolParameter(name="instrument_type", type="string", description="Jenis instrumen hukum (PERDA_PROVINSI, PERDA_KABKOTA, PERKADA)", default="PERDA_KABKOTA"),
                ToolParameter(name="generate_skb", type="boolean", description="Apakah membuat kerangka Surat Keputusan Bersama bila terjadi irisan", default=False),
                ToolParameter(name="skb_participating_kl", type="array", description="Daftar K/L yang ikut serta dalam rancangan SKB", required=False),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        text = str(payload.get("text") or payload.get("regulation_text", "")).strip()
        if not text:
            return ToolResult.failure("Teks regulasi ('text' atau 'regulation_text') wajib diisi.", error_code="invalid_params")

        primary_kl = str(payload.get("primary_kl") or payload.get("tingkat_pemerintahan", "KEMENDAGRI")).strip().upper()
        instrument_type = str(payload.get("instrument_type", "PERDA_KABKOTA")).strip().upper()
        generate_skb = bool(payload.get("generate_skb", False))
        participating_kl = payload.get("skb_participating_kl")

        try:
            overlap = detect_portfolio_overlap(text, primary_kl, instrument_type)
            result: Dict[str, Any] = {
                "success": True,
                "primary_kl": primary_kl,
                "instrument_type": instrument_type,
                "portfolio_analysis": overlap,
            }

            if generate_skb and participating_kl and isinstance(participating_kl, list):
                skb = generate_skb_framework(
                    regulation_title=str(payload.get("skb_title", "Peraturan Bersama")),
                    subject_matter=f"Koordinasi Penyelenggaraan Urusan {primary_kl}",
                    participating_kl=participating_kl,
                )
                result["skb_framework"] = skb

            return ToolResult.success(result)
        except Exception as exc:
            logger.error("[legal_verify_jurisdiction] Error: %s", exc)
            return ToolResult.failure(f"Gagal melakukan verifikasi kewenangan: {exc}", error_code="jurisdiction_error")


@register_tool
class LegalVerifyHierarchyTool(BaseTool):
    """Validasi hierarki regulasi sesuai UU 12/2011 dan pencegahan ultra vires."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_verify_hierarchy",
            description="Validasi kesesuaian jenis instrumen dengan tata urutan peraturan perundang-undangan (UU 12/2011).",
            returns="Hasil audit kepatuhan hierarki dan deteksi potensi pelanggaran ultra vires",
            parameters=[
                ToolParameter(name="text", type="string", description="Teks regulasi/raperda yang diperiksa", required=False),
                ToolParameter(name="regulation_text", type="string", description="Alias teks regulasi", required=False),
                ToolParameter(name="jenis_peraturan", type="string", description="Jenis peraturan (PERDA, PERKADA, UU, PP)", required=False),
                ToolParameter(name="instrument_type", type="string", description="Tipe instrumen hukum hierarkis", default="PERDA_KABKOTA"),
                ToolParameter(name="level_hierarki", type="integer", description="Tingkat hierarki UU 12/2011 (1-7)", default=7),
                ToolParameter(name="title", type="string", description="Judul naskah regulasi", default="Rancangan Peraturan"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        text = str(payload.get("text") or payload.get("regulation_text", "")).strip()
        if not text:
            return ToolResult.failure("Teks regulasi ('text' atau 'regulation_text') wajib diisi.", error_code="invalid_params")

        raw_type = str(payload.get("jenis_peraturan") or payload.get("instrument_type", "PERDA_KABKOTA")).strip().upper()
        if "KAB" in raw_type or raw_type == "PERDA":
            instrument_type = "PERDA_KABKOTA"
            level_hierarki = 7
        elif "PROV" in raw_type:
            instrument_type = "PERDA_PROVINSI"
            level_hierarki = 6
        elif "PERKADA" in raw_type or "PERBUP" in raw_type or "PERWALI" in raw_type:
            instrument_type = "PERKADA_KABKOTA"
            level_hierarki = 8
        else:
            instrument_type = raw_type
            level_hierarki = int(payload.get("level_hierarki", 7))

        title = str(payload.get("title", f"Rancangan {instrument_type}"))

        try:
            doc = parse_regulation_text(text, title=title, instrument_type=instrument_type, level_hierarki=level_hierarki)
            audit_result = run_full_hierarchy_audit(doc)
            return ToolResult.success({
                "instrument_type": instrument_type,
                "level_hierarki": level_hierarki,
                "hierarchy_audit": audit_result,
            })
        except Exception as exc:
            logger.error("[legal_verify_hierarchy] Error: %s", exc)
            return ToolResult.failure(f"Gagal melakukan audit hierarki: {exc}", error_code="hierarchy_error")


@register_tool
class LegalHarmonizationMatrixTool(BaseTool):
    """Penyusunan matriks 5 kolom e-harmonisasi & validasi Pasal 58 UU 13/2022."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_harmonization_matrix",
            description="Audit pasal rancangan perundang-undangan dan menghasilkan matriks e-harmonisasi berstandar Kemenkumham.",
            returns="Matriks harmonisasi 5 kolom lengkap dengan catatan norma dan indeks kesiapan",
            parameters=[
                ToolParameter(name="rancangan_text", type="string", description="Teks naskah pasal-pasal raperda/perkada", required=False),
                ToolParameter(name="text", type="string", description="Alias rancangan_text", required=False),
                ToolParameter(name="jenis_peraturan", type="string", description="Jenis instrumen (contoh: PERDA, PERKADA)", default="PERDA"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        text = str(payload.get("rancangan_text") or payload.get("text", "")).strip()
        if not text:
            return ToolResult.failure("Naskah rancangan ('rancangan_text' atau 'text') wajib diisi.", error_code="invalid_params")

        jenis_peraturan = str(payload.get("jenis_peraturan", "PERDA")).strip().upper()

        try:
            articles_data = []
            parts = re.split(r"(Pasal\s+\d+)", text)
            if len(parts) > 1:
                for i in range(1, len(parts), 2):
                    ref = parts[i]
                    body = parts[i + 1].strip() if i + 1 < len(parts) else ""
                    articles_data.append({"ref": ref, "text": f"{ref}\n{body}"})
            else:
                articles_data.append({"ref": "Pasal 1", "text": text})

            report = HarmonizationGatekeeper.audit_and_generate_matrix(
                title=f"Rancangan {jenis_peraturan}",
                pemrakarsa="Pemerintah Daerah",
                articles=articles_data,
            )
            md_matrix = HarmonizationGatekeeper.render_matrix_markdown(report)
            has_sanksi_violation = any(
                "sanksi" in str(r.catatan_harmonisasi).lower() or "pidana" in str(r.catatan_harmonisasi).lower()
                for r in getattr(report, "matrix_rows", [])
            )

            return ToolResult.success({
                "jenis_peraturan": jenis_peraturan,
                "status_harmonisasi": getattr(report, "status_label", "SELESAI_AUDIT"),
                "total_norma_dianalisis": getattr(report, "total_articles", len(articles_data)),
                "readiness_index": getattr(report, "readiness_index", 100),
                "is_cleared": getattr(report, "is_cleared", True),
                "pelanggaran_sanksi_perda": has_sanksi_violation,
                "markdown_report": md_matrix,
            })
        except Exception as exc:
            logger.error("[legal_harmonization_matrix] Error: %s", exc)
            return ToolResult.failure(f"Gagal menyusun matriks harmonisasi: {exc}", error_code="harmonization_error")


@register_tool
class LegalOpinionIracTool(BaseTool):
    """Penyusunan Legal Opinion terstruktur IRAC dan mitigasi risiko tata kelola AUPB."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_opinion_irac",
            description="Penyusunan Pendapat Hukum (Legal Opinion) berstandar IRAC (Issue, Rule, Analysis, Conclusion).",
            returns="Dokumen telaah hukum terstruktur dengan deteksi risiko tata kelola dan keuangan",
            parameters=[
                ToolParameter(name="case_summary", type="string", description="Ringkasan kasus / fakta peristiwa", required=False),
                ToolParameter(name="fakta", type="string", description="Alias untuk case_summary", required=False),
                ToolParameter(name="judul_kasus", type="string", description="Judul kasus atau persoalan hukum", required=False),
                ToolParameter(name="pemohon", type="string", description="Pihak pemohon telaah", default="Pemerintah Daerah"),
                ToolParameter(name="nomor_memo", type="string", description="Nomor nota dinas/memo", default="MEMO/LO/PUU-BANGDA"),
                ToolParameter(name="issues", type="array", description="Daftar rumusan isu hukum", required=False),
                ToolParameter(name="rules", type="array", description="Daftar rujukan peraturan terkait", required=False),
                ToolParameter(name="jenjang", type="string", description="Jenjang perancang perundang-undangan", default="Ahli Madya"),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        case_summary = str(payload.get("case_summary") or payload.get("fakta", "")).strip()
        if not case_summary:
            return ToolResult.failure("Ringkasan kasus ('case_summary' atau 'fakta') wajib diisi.", error_code="invalid_params")

        judul_kasus = str(payload.get("judul_kasus", "Telaah Yuridis Penyelenggaraan Urusan Pemerintahan"))
        pemohon = str(payload.get("pemohon", "Pemerintah Daerah"))
        nomor_memo = str(payload.get("nomor_memo", "MEMO/LO/PUU-BANGDA"))
        jenjang = str(payload.get("jenjang", "Ahli Madya"))

        raw_issues = payload.get("issues")
        if not raw_issues or not isinstance(raw_issues, list):
            raw_issues = [
                {
                    "id": "ISS-01",
                    "pertanyaan": f"Apakah tindakan pemerintah daerah terkait '{case_summary[:100]}...' telah sesuai dengan kewenangan perundang-undangan?",
                    "kategori": "kewenangan",
                    "pihak": [pemohon],
                }
            ]

        raw_rules = payload.get("rules")
        if not raw_rules or not isinstance(raw_rules, list):
            raw_rules = [
                {
                    "peraturan": "UU 23/2014 tentang Pemerintahan Daerah",
                    "pasal": "Pasal 9 s.d. Pasal 18",
                    "bunyi": "Klasifikasi urusan pemerintahan konkuren dan pembagian kewenangan pusat-daerah",
                    "hierarki": "UU",
                },
                {
                    "peraturan": "UU 30/2014 tentang Administrasi Pemerintahan",
                    "pasal": "Pasal 10",
                    "bunyi": "Asas-Asas Umum Pemerintahan yang Baik (AUPB)",
                    "hierarki": "UU",
                },
            ]

        try:
            agent = LegalOpinionAgent(jenjang=jenjang)
            parsed_issues = [
                LegalIssue(
                    issue_id=i.get("id", f"ISS-{idx}"),
                    pertanyaan_hukum=i.get("pertanyaan", ""),
                    kategori=i.get("kategori", "substansi"),
                    pihak_terkait=i.get("pihak", []),
                )
                for idx, i in enumerate(raw_issues, start=1)
            ]
            parsed_rules = [
                RuleReference(
                    peraturan=r.get("peraturan", ""),
                    pasal=r.get("pasal", ""),
                    bunyi_norma=r.get("bunyi", ""),
                    tingkat_hierarki=r.get("hierarki", "UU"),
                )
                for r in raw_rules
            ]

            opinion_res = agent.generate_opinion(
                judul_kasus=judul_kasus,
                pemohon=pemohon,
                nomor_memo=nomor_memo,
                fakta_peristiwa=case_summary,
                issues=parsed_issues,
                rules=parsed_rules,
            )
            md_doc = agent.render_markdown(opinion_res)

            return ToolResult.success({
                "nomor_memo": getattr(opinion_res, "nomor_memo", nomor_memo),
                "judul_kasus": judul_kasus,
                "kesimpulan": getattr(opinion_res, "kesimpulan_dan_rekomendasi", {}).get("kesimpulan_umum", "Telaah selesai."),
                "level_risiko_keuangan": getattr(opinion_res, "risiko_kerugian_negara", {}).get("level_risiko", "RENDAH"),
                "executive_summary": getattr(opinion_res, "executive_summary", ""),
                "markdown_document": md_doc,
            })
        except Exception as exc:
            logger.error("[legal_opinion_irac] Error: %s", exc)
            return ToolResult.failure(f"Gagal menyusun Legal Opinion: {exc}", error_code="opinion_error")
