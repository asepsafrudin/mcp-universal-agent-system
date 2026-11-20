"""Modul Human-in-the-Loop (HITL): Partial Slide Patching & Generator Pilihan Rekomendasi (Opsi A/B/C) v2.1."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .catalog import SlideCatalog, load_catalog, search_slide_assets
from .compiler import compile_deck_outline
from .density import validate_slide_density
from .verifier import SessionAuditStore, get_default_audit_store

TEMPLATE_ALTERNATE_PAIRS: dict[str, str] = {
    "tpl_grid_table_A_v2": "tpl_grid_table_B_v2",
    "tpl_grid_table_B_v2": "tpl_grid_table_A_v2",
    "tpl_two_column_a8f91c2b4e": "tpl_two_column_deep_dive_v2",
    "tpl_two_column_deep_dive_v2": "tpl_two_column_a8f91c2b4e",
    "tpl_hybrid_anchor_chart_panel_v2": "tpl_hybrid_chart_dual_cards_v2",
    "tpl_hybrid_chart_dual_cards_v2": "tpl_hybrid_anchor_chart_panel_v2",
}


def build_hitl_recommendations(
    slides: list[dict[str, Any]],
    slide_number: int,
    query_context: str | None = None,
    catalog: SlideCatalog | None = None,
) -> dict[str, Any]:
    """Bangkitkan pilihan rekomendasi terstruktur (Opsi A/B/C) yang aman terhadap slide tetangga."""
    cat = catalog or load_catalog()
    idx = next(
        (i for i, s in enumerate(slides) if int(s.get("slide_number", i + 1)) == slide_number),
        None,
    )
    if idx is None:
        return {"slide_number": slide_number, "options": []}

    current_slide = slides[idx]
    cur_tpl_id = str(current_slide.get("template_id", ""))
    prev_tpl_id = str(slides[idx - 1].get("template_id", "")) if idx > 0 else None
    next_tpl_id = str(slides[idx + 1].get("template_id", "")) if idx + 1 < len(slides) else None
    forbidden_neighbors = {t for t in (prev_tpl_id, next_tpl_id) if t}

    # 1. Cari template alternatif yang bebas konflik E_TEMPLATE_REPEAT dengan tetangga kiri & kanan
    safe_templates: list[dict[str, Any]] = []
    for t_id, t_def in cat.templates_by_id.items():
        if t_id in forbidden_neighbors or t_id == cur_tpl_id:
            continue
        if t_def.get("is_structural") and idx > 0:
            continue
        total_lines_cap = sum(int(s.get("max_lines", 0)) for s in t_def.get("slots", []))
        safe_templates.append(
            {
                "template_id": t_id,
                "grid_type": t_def.get("grid_type"),
                "name": t_def.get("name"),
                "total_lines_capacity": total_lines_cap,
            }
        )
    safe_templates.sort(key=lambda x: x["total_lines_capacity"], reverse=True)

    # 2. Evaluasi kepadatan slide saat ini untuk menyusun Opsi A / B / C bila ada masalah kepadatan
    density_res = validate_slide_density(
        template_id=cur_tpl_id,
        slot_mappings=current_slide.get("slots_data", []),
        language="id",
        catalog=cat,
    )

    options: list[dict[str, Any]] = []
    if not density_res["valid"]:
        v0 = density_res["violations"][0]
        slot_id = v0.get("slot_id")
        rule = v0.get("rule")
        limit = v0.get("limit")
        actual = v0.get("actual")

        options.append(
            {
                "option_id": "Opsi_A",
                "strategy": "summarize",
                "label": f"Ringkas Konten pada Slot `{slot_id}` (Tetap 1 Slide)",
                "description": (
                    f"Padatkan teks/item pada `{slot_id}` dari {actual} menjadi <= {limit} ({rule}) "
                    f"agar muat pada template `{cur_tpl_id}` tanpa menurunkan keterbacaan font."
                ),
            }
        )
        if safe_templates:
            best_alt = safe_templates[0]
            options.append(
                {
                    "option_id": "Opsi_B",
                    "strategy": "change_template",
                    "label": f"Ganti Tata Letak ke `{best_alt['template_id']}` ({best_alt['name']})",
                    "description": (
                        f"Pindahkan konten ke grid `{best_alt['grid_type']}` yang memiliki kapasitas total "
                        f"{best_alt['total_lines_capacity']} baris dan bebas bentrok dengan Slide {slide_number - 1}/{slide_number + 1}."
                    ),
                    "recommended_template_id": best_alt["template_id"],
                }
            )
        alt_pair = TEMPLATE_ALTERNATE_PAIRS.get(cur_tpl_id, "tpl_grid_table_B_v2")
        options.append(
            {
                "option_id": "Opsi_C",
                "strategy": "auto_paginate",
                "label": f"Pecah Menjadi 2 Slide Berurutan (`{cur_tpl_id}` + `{alt_pair}`)",
                "description": (
                    "Pertahankan seluruh rincian teks tanpa dipotong dengan membaginya menjadi "
                    "Halaman (1/2) dan Halaman (2/2) menggunakan pasangan template bebas E_TEMPLATE_REPEAT."
                ),
                "pagination_pair": [cur_tpl_id, alt_pair],
            }
        )
    else:
        # Jika kepadatan sudah valid, tawarkan variasi sudut pandang / visualisasi yang kompatibel
        for opt_idx, alt in enumerate(safe_templates[:2]):
            opt_code = "Opsi_A" if opt_idx == 0 else "Opsi_B"
            options.append(
                {
                    "option_id": opt_code,
                    "strategy": "visual_variation",
                    "label": f"Variasi Layout `{alt['template_id']}` ({alt['name']})",
                    "description": f"Alternatif tata letak `{alt['grid_type']}` yang sah dan bebas konflik dengan slide tetangga.",
                    "recommended_template_id": alt["template_id"],
                }
            )

    # 3. Jika ada slot needs_data atau query_context, tambahkan kandidat aset data terkurasi
    has_needs_data = any(s.get("status") == "needs_data" for s in current_slide.get("slots_data", []))
    data_candidates: list[dict[str, Any]] = []
    if has_needs_data or query_context:
        q = query_context or "evaluasi dokumen butir target verifikasi"
        search_res = search_slide_assets(query=q, limit=3, min_confidence=0.5)
        data_candidates = search_res.get("results", [])

    return {
        "slide_number": slide_number,
        "current_template_id": cur_tpl_id,
        "neighbor_templates": {"prev": prev_tpl_id, "next": next_tpl_id},
        "density_valid": density_res["valid"],
        "guided_options": options,
        "data_context_candidates": data_candidates,
    }


def patch_deck_slide(
    existing_outline: dict[str, Any] | Path,
    slide_number: int,
    patch: dict[str, Any],
    auto_resolve_template_repeat: bool = True,
    query_context: str | None = None,
    audit_store: SessionAuditStore | None = None,
    catalog: SlideCatalog | None = None,
) -> dict[str, Any]:
    """Tambal (edit parsial) satu slide pada outline dek eksisting melalui prompt HITL dan kompilasi ulang."""
    cat = catalog or load_catalog()
    store = audit_store if audit_store is not None else get_default_audit_store()

    if isinstance(existing_outline, Path):
        base = json.loads(existing_outline.read_text(encoding="utf-8"))
    else:
        base = copy.deepcopy(existing_outline)

    meta = base.get("deck_metadata", {})
    slides = copy.deepcopy(base.get("slides", []))

    target_idx = next(
        (i for i, s in enumerate(slides) if int(s.get("slide_number", i + 1)) == slide_number),
        None,
    )
    if target_idx is None:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "E_SLIDE_NOT_FOUND",
                    "slide_number": slide_number,
                    "message": f"Slide {slide_number} tidak ditemukan di dalam outline (total {len(slides)} slide).",
                    "hint": f"Pilih nomor slide antara 1 sampai {len(slides)}.",
                }
            ],
        }

    # 1. Dukungan operasi tukar posisi slide (swap_with_slide)
    swap_num = patch.get("swap_with_slide")
    if swap_num is not None:
        swap_idx = next(
            (i for i, s in enumerate(slides) if int(s.get("slide_number", i + 1)) == int(swap_num)),
            None,
        )
        if swap_idx is not None:
            slides[target_idx], slides[swap_idx] = slides[swap_idx], slides[target_idx]
            for i, s in enumerate(slides):
                s["slide_number"] = i + 1
            target_idx = swap_idx

    slide_obj = slides[target_idx]

    # 2. Pembaruan template_id atau accent_color bila diminta di patch
    if "template_id" in patch and patch["template_id"]:
        slide_obj["template_id"] = str(patch["template_id"])
    if "accent_color" in patch and patch["accent_color"]:
        slide_obj["accent_color"] = str(patch["accent_color"])

    # 3. Pembaruan parsial slots_data berdasarkan slot_id (slot yang tidak disebut tetap utuh)
    if "slots_patch" in patch and isinstance(patch["slots_patch"], list):
        existing_by_id = {s["slot_id"]: s for s in slide_obj.get("slots_data", [])}
        for sp in patch["slots_patch"]:
            sid = str(sp.get("slot_id", ""))
            if not sid:
                continue
            if sid in existing_by_id:
                cur_slot = existing_by_id[sid]
                for k, v in sp.items():
                    if k == "payload" and isinstance(v, dict) and isinstance(cur_slot.get("payload"), dict):
                        cur_slot["payload"].update(v)
                    else:
                        cur_slot[k] = v
                # Jika slot tadinya needs_data dan kini diberi payload + provenance, hapus status needs_data
                if cur_slot.get("status") == "needs_data" and sp.get("payload") and sp.get("status") != "needs_data":
                    cur_slot.pop("status", None)
                    cur_slot.pop("missing", None)
            else:
                slide_obj.setdefault("slots_data", []).append(sp)
    elif "slots_data" in patch and isinstance(patch["slots_data"], list):
        slide_obj["slots_data"] = patch["slots_data"]

    # 4. Pembaruan speaker_notes
    if "speaker_notes" in patch and isinstance(patch["speaker_notes"], dict):
        cur_notes = slide_obj.get("speaker_notes") or {}
        cur_notes.update(patch["speaker_notes"])
        slide_obj["speaker_notes"] = cur_notes

    # 5. Resolusi otomatis E_TEMPLATE_REPEAT dengan varian pasangan bila diaktifkan
    if auto_resolve_template_repeat:
        for i in range(1, len(slides)):
            prev_t = slides[i - 1].get("template_id")
            cur_t = slides[i].get("template_id")
            if prev_t and cur_t == prev_t and cur_t in TEMPLATE_ALTERNATE_PAIRS:
                slides[i]["template_id"] = TEMPLATE_ALTERNATE_PAIRS[cur_t]

    # 6. Bangkitkan rekomendasi HITL terstruktur (Opsi A/B/C) untuk slide yang sedang diedit
    final_slide_num = int(slide_obj.get("slide_number", slide_number))
    recommendations = build_hitl_recommendations(
        slides=slides,
        slide_number=final_slide_num,
        query_context=query_context,
        catalog=cat,
    )

    compiled = compile_deck_outline(
        topic=str(meta.get("title", "Paparan Eksekutif")),
        target_audience=str(meta.get("target_audience", "pimpinan")),
        mode=str(meta.get("mode", "final")),
        slides=slides,
        language=str(meta.get("language", "id")),
        audit_store=store,
        catalog=cat,
    )
    compiled["patched_slide_number"] = final_slide_num
    compiled["hitl_recommendations"] = recommendations
    return compiled
