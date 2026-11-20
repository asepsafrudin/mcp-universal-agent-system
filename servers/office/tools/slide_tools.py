"""
Slide Architecture & Deterministic Guardrail Tools (v2.1) untuk MCP Office Server.

Menyediakan primitif MCP Slide Server (katalog template spasial, pencarian aset,
validasi kepadatan Bahasa Indonesia 1,25x, verifikasi angka deterministik berbasis
hash audit store, dan kompilasi outline dek + perintah DeckCraft) di dalam
mcp-office-server tanpa membuka daemon/port baru.
"""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Dict, List

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool

_ROOT = Path(__file__).resolve().parents[3]
_UU23_SCRIPTS = _ROOT / "workspace" / "evaluasi-uu23-2014" / "scripts"
if str(_UU23_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_UU23_SCRIPTS))

from slide_engine import (  # noqa: E402
    build_deck_prompt,
    build_hitl_recommendations,
    compile_deck_outline as _compile_deck_outline,
    compile_deckcraft_commands,
    compile_speaker_script_markdown,
    get_default_audit_store,
    get_default_session_tracker,
    patch_deck_slide,
    read_slide_resource,
    score_semantic_catalog_fit,
    search_slide_assets as _search_slide_assets,
    validate_slide_density as _validate_slide_density,
    verify_numbers as _verify_numbers,
)


@register_tool
class OfficeReadSlideCatalogResourceTool(BaseTool):
    """Membaca resource katalog template, skema komponen, kebijakan, atau prompt SOP slide v2.1."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="read_slide_catalog_resource",
            description=(
                "Membaca resource katalog MCP Slide v2.1: 'slide://templates/index', "
                "'slide://templates/{grid_type}' (cover, section_divider, closing, single_column, "
                "two_column, grid_matrix, hybrid), 'slide://components/schema', 'slide://rules/policy', "
                "atau 'slide://prompts/build_deck'."
            ),
            returns="Objek JSON isi katalog/kebijakan atau teks SOP build_deck",
            parameters=[
                ToolParameter(
                    name="uri",
                    type="string",
                    description="URI resource slide (mis. 'slide://templates/index' atau 'slide://rules/policy')",
                ),
                ToolParameter(
                    name="topic",
                    type="string",
                    description="Topik paparan (opsional, khusus untuk uri='slide://prompts/build_deck')",
                    required=False,
                ),
                ToolParameter(
                    name="slide_count",
                    type="integer",
                    description="Jumlah slide (opsional, khusus untuk uri='slide://prompts/build_deck')",
                    required=False,
                    default=10,
                ),
                ToolParameter(
                    name="target_audience",
                    type="string",
                    description="Target audiens: pimpinan, teknis, atau publik (opsional)",
                    required=False,
                    default="pimpinan",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        uri = str(payload.get("uri", "slide://templates/index")).strip()
        tracker = get_default_session_tracker()
        try:
            if uri == "slide://prompts/build_deck":
                prompt_text = build_deck_prompt(
                    topic=str(payload.get("topic", "Paparan Kebijakan")),
                    slide_count=int(payload.get("slide_count", 10)),
                    target_audience=str(payload.get("target_audience", "pimpinan")),
                )
                tracker.record_resource_read(uri)
                return ToolResult.success({"uri": uri, "prompt": prompt_text})
            data = read_slide_resource(uri)
            tracker.record_resource_read(uri)
            return ToolResult.success(data)
        except Exception as exc:
            return ToolResult.failure(str(exc), error_code="invalid_slide_resource_uri")


@register_tool
class OfficeSearchSlideAssetsTool(BaseTool):
    """Mencari kandidat aset komponen slide terkurasi beserta provenance dan skor kepercayaan."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="search_slide_assets",
            description=(
                "Mencari kandidat aset komponen slide berdasarkan kueri, tipe komponen, audiens, "
                "ambang confidence_score, dan filter provenance (factual, user_document, illustrative) "
                "dengan fallback pelonggaran kueri otomatis (relaxed)."
            ),
            returns="Objek JSON daftar kandidat aset beserta confidence_score dan source_citation",
            parameters=[
                ToolParameter(name="query", type="string", description="Kata kunci pencarian materi/data slide"),
                ToolParameter(
                    name="component_type",
                    type="string",
                    description="Filter tipe komponen (metric_card_group, chart_dataset, comparison_table, narrative_block, dll.)",
                    required=False,
                ),
                ToolParameter(
                    name="audience",
                    type="string",
                    description="Filter target audiens (pimpinan, teknis, publik)",
                    required=False,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil maksimal",
                    required=False,
                    default=5,
                ),
                ToolParameter(
                    name="min_confidence",
                    type="number",
                    description="Ambang batas minimum confidence_score (0.0 - 1.0)",
                    required=False,
                    default=0.6,
                ),
                ToolParameter(
                    name="provenance",
                    type="string",
                    description="Filter provenance (factual, user_document, illustrative)",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        res = _search_slide_assets(
            query=str(payload.get("query", "")),
            component_type=payload.get("component_type"),
            audience=payload.get("audience"),
            limit=int(payload.get("limit", 5)),
            min_confidence=float(payload.get("min_confidence", 0.6)),
            provenance=payload.get("provenance"),
        )
        get_default_session_tracker().record_search(
            query=str(payload.get("query", "")),
            result_count=len(res.get("results", [])),
            relaxed=bool(res.get("relaxed", False)),
        )
        return ToolResult.success(res)


@register_tool
class OfficeValidateSlideDensityTool(BaseTool):
    """Validasi deterministik kepadatan slide berdasarkan estimasi baris dan faktor ekspansi Bahasa Indonesia 1,25x."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_slide_density",
            description=(
                "Menghitung kepadatan slide berdasarkan estimasi jumlah baris (lebar slot, metrik font, "
                "dan faktor ekspansi Bahasa Indonesia 1,25x) serta kecocokan tipe komponen terhadap daftar "
                "accepts slot. Mengembalikan daftar pelanggaran dan suggested_action."
            ),
            returns="Objek JSON {valid: bool, violations: [...]}",
            parameters=[
                ToolParameter(name="template_id", type="string", description="ID template dari katalog slide://templates/index"),
                ToolParameter(
                    name="slot_mappings",
                    type="array",
                    description="Daftar pemetaan slot [{slot_id, component_type, payload, status?}]",
                ),
                ToolParameter(
                    name="language",
                    type="string",
                    description="Kode bahasa untuk faktor ekspansi (default 'id' = 1.25x, 'en' = 1.0x)",
                    required=False,
                    default="id",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        template_id = str(payload.get("template_id", "")).strip()
        slot_mappings = payload.get("slot_mappings") or []
        language = str(payload.get("language", "id")).strip() or "id"
        res = _validate_slide_density(
            template_id=template_id,
            slot_mappings=slot_mappings,
            language=language,
        )
        get_default_session_tracker().record_density_check(
            template_id=template_id,
            valid=bool(res.get("valid", False)),
            violation_rules=[str(v.get("rule", "")) for v in res.get("violations", [])],
            slide_key=str(payload.get("slide_number") or template_id),
        )
        return ToolResult.success(res)


@register_tool
class OfficeVerifySlideNumbersTool(BaseTool):
    """Verifikasi deterministik klaim angka turunan dan penerbitan verification_id di audit store server."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="verify_slide_numbers",
            description=(
                "Menghitung dan memverifikasi klaim angka turunan secara deterministik "
                "(delta_points, delta_pct, yoy, sum, share, cagr), menolak diksi tren hiperbolis "
                "(akselerasi, melonjak, rekor) bila tidak didukung data, dan menerbitkan verification_id "
                "berbasis hash di session audit store server."
            ),
            returns="Objek JSON {results: [{claim_id, verification_id, verified, computed, note}]}",
            parameters=[
                ToolParameter(
                    name="claims",
                    type="array",
                    description="Daftar klaim [{claim_id, type, series, stated}]",
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        claims: List[Dict[str, Any]] = payload.get("claims") or []
        res = _verify_numbers(claims=claims, audit_store=get_default_audit_store())
        verified_cnt = sum(1 for r in res.get("results", []) if r.get("verified"))
        get_default_session_tracker().record_verify_numbers(len(claims), verified_cnt)
        return ToolResult.success(res)


@register_tool
class OfficeCompileDeckOutlineTool(BaseTool):
    """Kompilasi struktur dek final v2.1 dengan penegakan 9 aturan deterministik dan injeksi koordinat otoritatif."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="compile_deck_outline",
            description=(
                "Merakit struktur dek presentasi final v2.1. Menegakkan 9 aturan deterministik "
                "(E_TEMPLATE_REPEAT, E_SINGLE_COLUMN_QUOTA, E_SLOT_TYPE, E_CITATION_MISSING, "
                "E_PROVENANCE, E_DENSITY, E_UNVERIFIED_NUMBER, E_ALT_TEXT_MISSING, W_NEEDS_DATA), "
                "menyuntikkan grid_type, coordinates_pct, dan rect_pt (960x540 pt) dari katalog otoritatif, "
                "serta opsional menghasilkan baris perintah DeckCraft CLI dan Markdown Naskah Bicara."
            ),
            returns="Objek JSON outline terkompilasi atau daftar kode error terstruktur",
            parameters=[
                ToolParameter(name="topic", type="string", description="Judul atau topik utama dek presentasi"),
                ToolParameter(
                    name="target_audience",
                    type="string",
                    description="Target audiens: pimpinan, teknis, atau publik",
                ),
                ToolParameter(
                    name="mode",
                    type="string",
                    description="Mode kompilasi: 'final' (menolak aset illustrative) atau 'demo'",
                ),
                ToolParameter(
                    name="slides",
                    type="array",
                    description="Daftar slide [{slide_number, template_id, slots_data, speaker_notes?}]",
                ),
                ToolParameter(
                    name="language",
                    type="string",
                    description="Kode bahasa ('id' atau 'en')",
                    required=False,
                    default="id",
                ),
                ToolParameter(
                    name="export_deckcraft_commands",
                    type="boolean",
                    description="Sertakan daftar baris perintah deckcraft-cli pada hasil kompilasi",
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="export_speaker_script",
                    type="boolean",
                    description="Sertakan naskah bicara dan audit sitasi dalam format Markdown",
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="allow_placeholders",
                    type="boolean",
                    description="Izinkan kompilasi perintah DeckCraft meskipun terdapat slot berstatus needs_data",
                    required=False,
                    default=False,
                ),
                ToolParameter(
                    name="patch_slide",
                    type="object",
                    description=(
                        "Mode HITL Partial Patching: {slide_number, slots_patch?, template_id?, "
                        "speaker_notes?, swap_with_slide?, query_context?, existing_outline?}"
                    ),
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        patch_req = payload.get("patch_slide")
        if isinstance(patch_req, dict) and patch_req.get("slide_number") is not None:
            existing = patch_req.get("existing_outline") or {
                "deck_metadata": {
                    "title": str(payload.get("topic", "Paparan Eksekutif")),
                    "target_audience": str(payload.get("target_audience", "pimpinan")),
                    "mode": str(payload.get("mode", "final")),
                    "language": str(payload.get("language", "id")),
                },
                "slides": payload.get("slides") or [],
            }
            compiled = patch_deck_slide(
                existing_outline=existing,
                slide_number=int(patch_req["slide_number"]),
                patch=patch_req,
                query_context=patch_req.get("query_context"),
                audit_store=get_default_audit_store(),
            )
            raw_slides = compiled.get("slides") or (payload.get("slides") or [])
        else:
            raw_slides = payload.get("slides") or []
            compiled = _compile_deck_outline(
                topic=str(payload.get("topic", "Paparan Eksekutif")),
                target_audience=str(payload.get("target_audience", "pimpinan")),
                mode=str(payload.get("mode", "final")),
                slides=raw_slides,
                language=str(payload.get("language", "id")),
                audit_store=get_default_audit_store(),
            )
        sem_fit = score_semantic_catalog_fit(raw_slides)
        err_codes = [str(e.get("code", "")) for e in compiled.get("errors", [])]
        telemetry = get_default_session_tracker().record_compile_attempt(
            ok=bool(compiled.get("ok", False)),
            error_codes=err_codes,
            total_slides=len(raw_slides),
            semantic_fit_score=float(sem_fit["score"]),
        )
        compiled["agent_accuracy_telemetry"] = {
            **telemetry,
            "semantic_checks": sem_fit["checks"],
        }
        if not compiled.get("ok"):
            return ToolResult.success(compiled)

        if payload.get("export_deckcraft_commands"):
            try:
                cmds = compile_deckcraft_commands(
                    compiled,
                    allow_placeholders=bool(payload.get("allow_placeholders", False)),
                )
                compiled["deckcraft_commands"] = cmds
            except ValueError as exc:
                return ToolResult.success(
                    {
                        "ok": False,
                        "errors": [
                            {
                                "code": "E_NEEDS_DATA_BLOCK",
                                "message": str(exc),
                                "hint": "Lengkapi data slot needs_data atau set allow_placeholders=true.",
                            }
                        ],
                        "warnings": compiled.get("warnings", []),
                    }
                )

        if payload.get("export_speaker_script"):
            compiled["speaker_script_markdown"] = compile_speaker_script_markdown(compiled)

        return ToolResult.success(compiled)
