"""Compiler outline dek presentasi deterministik dengan penegakan 9 aturan server (v2.1)."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import math
import re
from typing import Any

from .catalog import (
    SlideCatalog,
    detect_prompt_injection,
    load_catalog,
    sanitize_text,
)
from .density import validate_slide_density
from .verifier import SessionAuditStore, get_default_audit_store

_DERIVED_CLAIM_PATTERNS = re.compile(
    r"\b(selisih|poin\s+per|naik\s+sekitar|turun\s+sekitar|melampaui\s+target|dibanding\s+periode|yoy|cagr|akselerasi|melonjak)\b",
    re.IGNORECASE,
)


def _has_derived_number_claim(comp_type: str, payload: dict[str, Any]) -> bool:
    """Deteksi apakah payload komponen memuat klaim angka turunan (selisih/tren/perbandingan)."""
    if comp_type == "chart_dataset":
        takeaway = str(payload.get("key_takeaway", ""))
        if _DERIVED_CLAIM_PATTERNS.search(takeaway):
            return True
    elif comp_type == "metric_card":
        if payload.get("delta"):
            return True
    elif comp_type == "metric_card_group":
        for card in payload.get("cards", []):
            if card.get("delta"):
                return True
    elif comp_type in ("narrative_block", "bullet_list"):
        for b in payload.get("bullets", []):
            if _DERIVED_CLAIM_PATTERNS.search(str(b)):
                return True
    return False


def compile_deck_outline(
    topic: str,
    target_audience: str,
    mode: str,
    slides: list[dict[str, Any]],
    language: str = "id",
    audit_store: SessionAuditStore | None = None,
    catalog: SlideCatalog | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Rakit struktur dek final, tegakkan 9 aturan deterministik, dan suntikkan koordinat otoritatif."""
    cat = catalog or load_catalog()
    store = audit_store if audit_store is not None else get_default_audit_store()
    policy = cat.policy_raw

    structural_types = set(
        policy.get("visual_rhythm", {}).get(
            "structural_grid_types", ["cover", "section_divider", "closing"]
        )
    )
    allowed_prov_map = policy.get("governance", {}).get(
        "allowed_provenance",
        {"final": ["factual", "user_document"], "demo": ["factual", "user_document", "illustrative"]},
    )
    allowed_provenances = set(allowed_prov_map.get(mode, ["factual", "user_document"]))
    min_alt_chars = int(policy.get("governance", {}).get("min_alt_text_chars", 15))

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    # Hitung kuota single_column khusus slide konten (di luar cover/section_divider/closing)
    content_slides_count = 0
    single_column_slides: list[int] = []

    prev_template_id: str | None = None
    compiled_slides: list[dict[str, Any]] = []

    for idx, raw_slide in enumerate(slides):
        slide_num = int(raw_slide.get("slide_number", idx + 1))
        template_id = str(raw_slide.get("template_id", "")).strip()
        tpl = cat.get_template(template_id)

        if not tpl:
            errors.append(
                {
                    "code": "E_SLOT_TYPE",
                    "slide_number": slide_num,
                    "message": f"Template {template_id!r} tidak terdaftar di katalog.",
                    "hint": "Gunakan template_id yang valid dari resource slide://templates/index.",
                }
            )
            continue

        grid_type = str(tpl["grid_type"])
        is_structural = bool(tpl.get("is_structural", grid_type in structural_types))

        # 1. Cek E_TEMPLATE_REPEAT
        if prev_template_id is not None and template_id == prev_template_id:
            errors.append(
                {
                    "code": "E_TEMPLATE_REPEAT",
                    "slide_number": slide_num,
                    "message": f"Slide {slide_num - 1} dan {slide_num} memakai {template_id}.",
                    "hint": "Pilih template lain dari slide://templates/grid_matrix atau slide://templates/hybrid.",
                }
            )
        prev_template_id = template_id

        if not is_structural:
            content_slides_count += 1
            if grid_type == "single_column":
                single_column_slides.append(slide_num)

        # Deteksi prompt injection pada seluruh slide
        inj_findings = detect_prompt_injection(raw_slide, catalog=cat)
        for finding in inj_findings:
            warnings.append(
                {
                    "code": "W_PROMPT_INJECTION_DETECTED",
                    "slide_number": slide_num,
                    "message": finding,
                }
            )

        raw_slots = raw_slide.get("slots_data", [])
        compiled_slots: list[dict[str, Any]] = []

        # Jalankan re-validasi kepadatan idempotent untuk slide ini
        density_res = validate_slide_density(
            template_id=template_id,
            slot_mappings=raw_slots,
            language=language,
            catalog=cat,
        )
        for v in density_res.get("violations", []):
            rule = v.get("rule")
            if rule in ("accepts", "slot_id", "template_id"):
                errors.append(
                    {
                        "code": "E_SLOT_TYPE",
                        "slide_number": slide_num,
                        "slot_id": v.get("slot_id"),
                        "message": f"Slot {v.get('slot_id')!r} tidak menerima komponen {v.get('actual')!r} (batas: {v.get('limit')}).",
                        "hint": f"Tindakan yang disarankan: {v.get('suggested_action')}.",
                    }
                )
            else:
                errors.append(
                    {
                        "code": "E_DENSITY",
                        "slide_number": slide_num,
                        "slot_id": v.get("slot_id"),
                        "message": (
                            f"Pelanggaran kepadatan pada {v.get('slot_id')!r} ({rule}): "
                            f"aktual={v.get('actual')}, batas={v.get('limit')}."
                        ),
                        "hint": f"Tindakan yang disarankan: {v.get('suggested_action')}.",
                    }
                )

        # Periksa masing-masing slot untuk provenance, sitasi, verifikasi angka, alt_text, dan injeksi koordinat
        for raw_slot in raw_slots:
            slot_id = str(raw_slot.get("slot_id", ""))
            comp_type = str(raw_slot.get("component_type", ""))
            slot_def = cat.get_slot(template_id, slot_id)
            if not slot_def:
                continue

            status = raw_slot.get("status")
            if status == "needs_data":
                missing_list = raw_slot.get("missing", ["Data belum tersedia"])
                warnings.append(
                    {
                        "code": "W_NEEDS_DATA",
                        "slide_number": slide_num,
                        "slot_id": slot_id,
                        "message": f"Slot {slot_id} berstatus needs_data: {missing_list}",
                    }
                )
                compiled_slots.append(
                    {
                        "slot_id": slot_id,
                        "component_type": comp_type,
                        "coordinates_pct": dict(slot_def["coordinates_pct"]),
                        "rect_pt": list(slot_def["rect_pt"]),
                        "status": "needs_data",
                        "missing": sanitize_text(missing_list),
                    }
                )
                continue

            payload = sanitize_text(raw_slot.get("payload") or {})
            provenance = raw_slot.get("provenance")
            citation = str(raw_slot.get("source_citation", "")).strip()
            ver_ids = raw_slot.get("verification_ids")
            requires_cit = bool(slot_def.get("requires_citation", True)) and comp_type != "slide_title"

            # Cek E_PROVENANCE
            if requires_cit:
                if not provenance or provenance not in allowed_provenances:
                    errors.append(
                        {
                            "code": "E_PROVENANCE",
                            "slide_number": slide_num,
                            "slot_id": slot_id,
                            "message": f"Provenance {provenance!r} tidak diizinkan pada mode {mode!r}.",
                            "hint": f"Gunakan provenance dari {sorted(allowed_provenances)} atau tandai status 'needs_data'.",
                        }
                    )

            # Cek E_CITATION_MISSING pada slot
            if requires_cit and not citation:
                errors.append(
                    {
                        "code": "E_CITATION_MISSING",
                        "slide_number": slide_num,
                        "slot_id": slot_id,
                        "message": f"Slot faktual {slot_id!r} ({comp_type}) wajib menyertakan source_citation.",
                        "hint": "Cantumkan nama dokumen sumber dan halaman/bagian atau ID record kanonik.",
                    }
                )

            # Cek E_ALT_TEXT_MISSING pada chart_dataset
            if comp_type == "chart_dataset":
                alt_text = str(payload.get("alt_text", "")).strip()
                if len(alt_text) < min_alt_chars:
                    errors.append(
                        {
                            "code": "E_ALT_TEXT_MISSING",
                            "slide_number": slide_num,
                            "slot_id": slot_id,
                            "message": f"Komponen chart_dataset pada {slot_id!r} wajib memiliki alt_text (>= {min_alt_chars} karakter).",
                            "hint": "Tambahkan field payload.alt_text yang mendeskripsikan jenis grafik dan nilai utamanya.",
                        }
                    )

            # Cek E_UNVERIFIED_NUMBER
            needs_ver = bool(raw_slot.get("requires_verification", False)) or _has_derived_number_claim(
                comp_type, payload
            )
            if ver_ids is not None or needs_ver:
                if not ver_ids or not isinstance(ver_ids, list):
                    errors.append(
                        {
                            "code": "E_UNVERIFIED_NUMBER",
                            "slide_number": slide_num,
                            "slot_id": slot_id,
                            "message": f"Slot {slot_id!r} memuat klaim angka turunan tanpa verification_ids.",
                            "hint": "Panggil tool verify_numbers terlebih dahulu dan sertakan verification_id yang diterbitkan server.",
                        }
                    )
                else:
                    invalid_ids = [vid for vid in ver_ids if not store.is_valid(str(vid))]
                    if invalid_ids:
                        errors.append(
                            {
                                "code": "E_UNVERIFIED_NUMBER",
                                "slide_number": slide_num,
                                "slot_id": slot_id,
                                "message": f"Verification ID tidak sah atau tidak ditemukan di audit log: {invalid_ids}.",
                                "hint": "Jangan mengarang verification_id; gunakan ID asli hasil panggilan verify_numbers.",
                            }
                        )

            slot_out: dict[str, Any] = {
                "slot_id": slot_id,
                "component_type": comp_type,
                "coordinates_pct": dict(slot_def["coordinates_pct"]),
                "rect_pt": list(slot_def["rect_pt"]),
                "payload": payload,
            }
            if raw_slot.get("asset_id"):
                slot_out["asset_id"] = str(raw_slot["asset_id"])
            if provenance:
                slot_out["provenance"] = str(provenance)
            if ver_ids:
                slot_out["verification_ids"] = [str(v) for v in ver_ids]
            if citation:
                slot_out["source_citation"] = sanitize_text(citation)

            compiled_slots.append(slot_out)

        # Periksa speaker_notes
        raw_notes = raw_slide.get("speaker_notes")
        compiled_notes: dict[str, Any] | None = None
        if isinstance(raw_notes, dict):
            n_text = str(raw_notes.get("text", "")).strip()
            n_cit = str(raw_notes.get("source_citation", "")).strip()
            if n_text and not is_structural and not n_cit:
                errors.append(
                    {
                        "code": "E_CITATION_MISSING",
                        "slide_number": slide_num,
                        "message": f"speaker_notes pada slide konten {slide_num} wajib menyertakan source_citation.",
                        "hint": "Tambahkan field speaker_notes.source_citation.",
                    }
                )
            compiled_notes = {
                "text": sanitize_text(n_text),
                "source_citation": sanitize_text(n_cit),
            }

        slide_out: dict[str, Any] = {
            "slide_number": slide_num,
            "template_id": template_id,
            "grid_type": grid_type,
            "slots_data": compiled_slots,
        }
        if raw_slide.get("accent_color"):
            slide_out["accent_color"] = str(raw_slide["accent_color"])
        if compiled_notes is not None:
            slide_out["speaker_notes"] = compiled_notes

        compiled_slides.append(slide_out)

    # 2. Cek E_SINGLE_COLUMN_QUOTA pada level dek
    if content_slides_count > 0:
        ratio = float(policy.get("visual_rhythm", {}).get("single_column_max_ratio", 0.25))
        max_single_col = max(1, int(math.floor(ratio * content_slides_count)))
        if len(single_column_slides) > max_single_col:
            errors.append(
                {
                    "code": "E_SINGLE_COLUMN_QUOTA",
                    "slide_number": single_column_slides[-1],
                    "message": (
                        f"Jumlah slide konten single_column ({len(single_column_slides)}) melebihi kuota "
                        f"maksimal {max_single_col} dari {content_slides_count} slide konten."
                    ),
                    "hint": "Ubah kelebihan slide single_column menjadi two_column, grid_matrix, atau hybrid.",
                }
            )

    if errors:
        return {
            "ok": False,
            "errors": errors,
            "warnings": warnings,
        }

    tz_wib = timezone(timedelta(hours=7))
    ts = generated_at or datetime.now(tz_wib).isoformat(timespec="seconds")

    return {
        "ok": True,
        "schema_version": cat.schema_version,
        "deck_metadata": {
            "title": sanitize_text(topic),
            "target_audience": target_audience,
            "language": language,
            "aspect_ratio": "16:9",
            "total_slides": len(compiled_slides),
            "content_slides_count": content_slides_count,
            "catalog_version": cat.catalog_version,
            "generated_at": ts,
            "mode": mode,
        },
        "slides": compiled_slides,
        "warnings": warnings,
    }
