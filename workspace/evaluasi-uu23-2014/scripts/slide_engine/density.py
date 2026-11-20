"""Validasi deterministik kepadatan teks, jumlah baris, dan kompatibilitas slot (v2.1)."""

from __future__ import annotations

import math
from typing import Any

from .catalog import SlideCatalog, load_catalog

VALID_SUGGESTED_ACTIONS = {"summarize", "reduce_items", "change_component", "change_template"}


def _chars_per_line(width_pt: float, font_pt: float, expansion_factor: float) -> int:
    """Hitung kapasitas karakter efektif per baris dengan kompensasi ekspansi bahasa."""
    usable_w = max(60.0, float(width_pt) - 32.0)
    avg_char_w = 0.52 * float(font_pt)
    raw_capacity = usable_w / max(1.0, avg_char_w)
    # Faktor ekspansi Bahasa Indonesia (1.25x) membuat teks memakan ~25% lebih banyak ruang
    adjusted_capacity = raw_capacity / max(1.0, float(expansion_factor))
    return max(8, int(math.floor(adjusted_capacity)))


def _estimate_text_lines(text: str, chars_per_line: int) -> int:
    if not text or not text.strip():
        return 0
    total = 0
    for raw_line in text.strip().splitlines():
        clean = raw_line.strip()
        if not clean:
            total += 1
        else:
            total += max(1, int(math.ceil(len(clean) / float(chars_per_line))))
    return total


def _estimate_component_metrics(
    component_type: str,
    payload: dict[str, Any],
    slot: dict[str, Any],
    expansion_factor: float,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Hitung (actual_lines, actual_items, extra_violations) untuk satu slot."""
    rect_pt = slot.get("rect_pt", [48, 108, 416, 368])
    width_pt = float(rect_pt[2]) if len(rect_pt) >= 3 else 416.0
    default_font_pt = float(slot.get("default_font_pt", 12.0))
    cpl = _chars_per_line(width_pt, default_font_pt, expansion_factor)
    slot_id = str(slot.get("slot_id", "unknown_slot"))
    extra_violations: list[dict[str, Any]] = []

    if component_type == "slide_title":
        title_txt = str(payload.get("text", ""))
        sub_txt = str(payload.get("subtitle", ""))
        lines = _estimate_text_lines(title_txt, cpl)
        if sub_txt:
            sub_cpl = _chars_per_line(width_pt, 12.0, expansion_factor)
            lines += _estimate_text_lines(sub_txt, sub_cpl)
        items = 1 + (1 if sub_txt else 0)
        return lines, items, extra_violations

    if component_type in ("narrative_block", "bullet_list"):
        heading = str(payload.get("heading", ""))
        bullets = payload.get("bullets", [])
        if isinstance(bullets, str):
            bullets = [bullets]
        lines = _estimate_text_lines(heading, cpl) if heading else 0
        for b in bullets:
            lines += _estimate_text_lines(str(b), cpl)
        footer = str(payload.get("footer_text", ""))
        if footer:
            lines += _estimate_text_lines(footer, cpl)
        return lines, len(bullets), extra_violations

    if component_type == "metric_card":
        label = str(payload.get("label", ""))
        val = str(payload.get("value", ""))
        sub = str(payload.get("subtext", ""))
        lines = (
            _estimate_text_lines(label, cpl)
            + _estimate_text_lines(val, cpl)
            + _estimate_text_lines(sub, cpl)
        )
        return lines, 1, extra_violations

    if component_type == "metric_card_group":
        cards = payload.get("cards", [])
        n_cards = max(1, len(cards))
        card_w = max(80.0, (width_pt - (n_cards - 1) * 16.0) / n_cards)
        card_cpl = _chars_per_line(card_w, default_font_pt, expansion_factor)
        max_card_lines = 0
        for c in cards:
            c_lines = (
                _estimate_text_lines(str(c.get("label", "")), card_cpl)
                + 1
                + _estimate_text_lines(str(c.get("subtext", "")), card_cpl)
            )
            max_card_lines = max(max_card_lines, c_lines)
        return max_card_lines, len(cards), extra_violations

    if component_type == "chart_dataset":
        pts = payload.get("data_points", [])
        takeaway = str(payload.get("key_takeaway", ""))
        lines = _estimate_text_lines(takeaway, cpl) + 2
        return lines, len(pts), extra_violations

    if component_type == "comparison_table":
        headers = payload.get("headers", [])
        rows = payload.get("rows", [])
        n_cols = max(1, len(headers))
        if n_cols > 5:
            extra_violations.append(
                {
                    "slot_id": slot_id,
                    "rule": "max_items",
                    "actual": n_cols,
                    "limit": 5,
                    "suggested_action": "reduce_items",
                }
            )
        col_widths = payload.get("col_widths_pt")
        if not col_widths or len(col_widths) != n_cols:
            col_widths = [width_pt / n_cols] * n_cols

        total_lines = 1  # header row
        for row in rows:
            row_max_lines = 1
            for c_idx, cell in enumerate(row[:n_cols]):
                cell_cpl = _chars_per_line(float(col_widths[c_idx]), default_font_pt, expansion_factor)
                row_max_lines = max(row_max_lines, _estimate_text_lines(str(cell), cell_cpl))
            total_lines += row_max_lines
        return total_lines, len(rows), extra_violations

    if component_type == "process_flow":
        steps = payload.get("steps", [])
        lines = 0
        for st in steps:
            title = str(st.get("title", ""))
            desc = str(st.get("description", ""))
            combined = f"{title} {desc}".strip()
            word_count = len(combined.split())
            if word_count > 15:
                extra_violations.append(
                    {
                        "slot_id": slot_id,
                        "rule": "max_lines",
                        "actual": word_count,
                        "limit": 15,
                        "suggested_action": "summarize",
                    }
                )
            lines += _estimate_text_lines(combined, cpl)
        return lines, len(steps), extra_violations

    # Fallback generik
    raw_txt = str(payload)
    return _estimate_text_lines(raw_txt, cpl), 1, extra_violations


def validate_slide_density(
    template_id: str,
    slot_mappings: list[dict[str, Any]],
    language: str = "id",
    catalog: SlideCatalog | None = None,
) -> dict[str, Any]:
    """Validasi kepadatan slide berdasarkan estimasi baris, faktor ekspansi Bahasa Indonesia (1,25x), dan accepts slot."""
    cat = catalog or load_catalog()
    tpl = cat.get_template(template_id)
    if not tpl:
        return {
            "valid": False,
            "violations": [
                {
                    "slot_id": "template",
                    "rule": "template_id",
                    "actual": template_id,
                    "limit": list(cat.templates_by_id.keys()),
                    "suggested_action": "change_template",
                }
            ],
        }

    factors = cat.policy_raw.get("language_expansion_factors", {"id": 1.25, "en": 1.0})
    expansion_factor = float(factors.get(language, 1.25))

    violations: list[dict[str, Any]] = []
    for mapping in slot_mappings:
        if mapping.get("status") == "needs_data":
            continue

        slot_id = str(mapping.get("slot_id", ""))
        comp_type = str(mapping.get("component_type", ""))
        payload = mapping.get("payload") or {}

        slot = cat.get_slot(template_id, slot_id)
        if not slot:
            violations.append(
                {
                    "slot_id": slot_id,
                    "rule": "slot_id",
                    "actual": slot_id,
                    "limit": [s["slot_id"] for s in tpl.get("slots", [])],
                    "suggested_action": "change_template",
                }
            )
            continue

        accepts = slot.get("accepts", [])
        if comp_type not in accepts:
            violations.append(
                {
                    "slot_id": slot_id,
                    "rule": "accepts",
                    "actual": comp_type,
                    "limit": accepts,
                    "suggested_action": "change_component",
                }
            )
            continue

        actual_lines, actual_items, extra_v = _estimate_component_metrics(
            comp_type, payload, slot, expansion_factor
        )
        violations.extend(extra_v)

        max_items = int(slot.get("max_items_estimate", 99))
        max_lines = int(slot.get("max_lines", 99))

        if actual_items > max_items:
            violations.append(
                {
                    "slot_id": slot_id,
                    "rule": "max_items",
                    "actual": actual_items,
                    "limit": max_items,
                    "suggested_action": "reduce_items",
                }
            )

        if actual_lines > max_lines:
            violations.append(
                {
                    "slot_id": slot_id,
                    "rule": "max_lines",
                    "actual": actual_lines,
                    "limit": max_lines,
                    "suggested_action": "summarize",
                }
            )

    return {
        "valid": len(violations) == 0,
        "violations": violations,
    }
