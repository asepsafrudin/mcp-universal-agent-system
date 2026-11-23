"""Renderer deterministik dari Kontrak Outline JSON v2.1 ke DeckCraft CLI & Markdown Naskah Bicara."""

from __future__ import annotations

import json
from typing import Any

PALETTE_V2 = {
    "bg": "#FFFFFF",
    "bg_soft": "#F0F9FF",
    "ink": "#0F172A",
    "muted": "#475569",
    "subtle": "#64748B",
    "border": "#CBD5E1",
    "blue": "#2563EB",
    "teal": "#0D9488",
    "orange": "#F97316",
    "violet": "#7C3AED",
    "emerald": "#10B981",
    "amber": "#F59E0B",
    "sky_card": "#EFF6FF",
    "teal_card": "#F0FDFA",
    "orange_card": "#FFF7ED",
    "violet_card": "#F5F3FF",
    "emerald_card": "#ECFDF5",
}

TONE_MAP = {
    "blue": (PALETTE_V2["blue"], PALETTE_V2["sky_card"]),
    "teal": (PALETTE_V2["teal"], PALETTE_V2["teal_card"]),
    "orange": (PALETTE_V2["orange"], PALETTE_V2["orange_card"]),
    "violet": (PALETTE_V2["violet"], PALETTE_V2["violet_card"]),
    "emerald": (PALETTE_V2["emerald"], PALETTE_V2["emerald_card"]),
}

ACCENT_CYCLE = [
    PALETTE_V2["blue"],
    PALETTE_V2["teal"],
    PALETTE_V2["orange"],
    PALETTE_V2["violet"],
    PALETTE_V2["emerald"],
]


def _cmd(name: str, params: dict[str, Any] | None = None) -> str:
    if params is None:
        return name
    return f"{name}={json.dumps(params, ensure_ascii=False)}"


def _resolve_tone(tone_name: str | None, fallback_idx: int = 0) -> tuple[str, str]:
    if tone_name and tone_name in TONE_MAP:
        return TONE_MAP[tone_name]
    keys = list(TONE_MAP.keys())
    return TONE_MAP[keys[fallback_idx % len(keys)]]


def compile_deckcraft_commands(
    compiled_outline: dict[str, Any],
    allow_placeholders: bool = False,
) -> list[str]:
    """Terjemahkan hasil `compile_deck_outline` (v2.1) menjadi baris perintah `deckcraft-cli`."""
    if not compiled_outline.get("ok", False):
        raise ValueError("Outline belum valid (ok=False); tidak dapat dikompilasi ke perintah DeckCraft.")

    slides = compiled_outline.get("slides", [])
    meta = compiled_outline.get("deck_metadata", {})
    total_slides = int(meta.get("total_slides", len(slides)))

    # Cek apakah terdapat slot needs_data
    needs_data_slots: list[tuple[int, str]] = []
    for sl in slides:
        s_num = int(sl.get("slide_number", 0))
        for slot in sl.get("slots_data", []):
            if slot.get("status") == "needs_data":
                needs_data_slots.append((s_num, str(slot.get("slot_id", ""))))

    if needs_data_slots and not allow_placeholders:
        raise ValueError(
            f"E_NEEDS_DATA_BLOCK: Terdapat {len(needs_data_slots)} slot berstatus 'needs_data' "
            f"({needs_data_slots}). Set allow_placeholders=True untuk mencetak draf placeholder."
        )

    lines: list[str] = [
        f"# DeckCraft Compiled Commands — Schema v{compiled_outline.get('schema_version', '2.1')} "
        f"(Catalog {meta.get('catalog_version', '2026.11.1')})",
    ]

    for idx, slide in enumerate(slides):
        slide_num = int(slide.get("slide_number", idx + 1))
        grid_type = str(slide.get("grid_type", "two_column"))
        accent = str(slide.get("accent_color") or ACCENT_CYCLE[idx % len(ACCENT_CYCLE)])
        slots = slide.get("slots_data", [])

        lines.extend(["", f"# === SLIDE {slide_num} ({slide.get('template_id')}) ==="])

        if grid_type == "cover":
            lines.extend(_render_cover_slide(slide, slots, meta))
            continue

        # Kanvas slide konten standar (960 x 540 pt)
        title_slot = next((s for s in slots if s.get("component_type") == "slide_title"), None)
        title_payload = (title_slot or {}).get("payload", {})
        title_text = str(title_payload.get("text", meta.get("title", f"Slide {slide_num}")))
        subtitle_text = str(title_payload.get("subtitle", ""))

        # Kumpulkan sitasi singkat untuk footer slide
        citations = []
        for s in slots:
            cit = s.get("source_citation")
            if cit and cit not in citations:
                citations.append(str(cit))
        cit_label = citations[0] if citations else "Data Terkurasi"

        lines.extend(
            [
                _cmd("slide.new", {"layout": "blank"}),
                _cmd("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
                _cmd("shape.fill", {"color": PALETTE_V2["bg"]}),
                _cmd("shape.line", {"none": True}),
                _cmd("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 8]}),
                _cmd("shape.fill", {"color": accent}),
                _cmd("shape.line", {"none": True}),
                _cmd("insert.textBox", {"rect": [48, 22, 864, 40], "text": title_text}),
                _cmd("format.size", {"size": 20}),
                _cmd("format.bold", {"on": True}),
                _cmd("format.color", {"color": PALETTE_V2["ink"]}),
            ]
        )
        if subtitle_text:
            lines.extend(
                [
                    _cmd("insert.textBox", {"rect": [48, 62, 864, 24], "text": subtitle_text}),
                    _cmd("format.size", {"size": 11.5}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )
        lines.extend(
            [
                _cmd(
                    "insert.textBox",
                    {
                        "rect": [48, 508, 864, 20],
                        "text": f"{meta.get('title', 'Paparan Terkurasi')}  •  Sumber: {cit_label}  |  Halaman {slide_num} dari {total_slides}",
                    },
                ),
                _cmd("format.size", {"size": 9}),
                _cmd("format.color", {"color": PALETTE_V2["subtle"]}),
            ]
        )

        # Render seluruh slot non-judul sesuai rect_pt dari katalog
        for s_idx, slot in enumerate(slots):
            comp_type = str(slot.get("component_type", ""))
            if comp_type == "slide_title":
                continue
            lines.extend(_render_slot(slot, s_idx))

    return lines


def _render_cover_slide(
    slide: dict[str, Any],
    slots: list[dict[str, Any]],
    meta: dict[str, Any],
) -> list[str]:
    title_slot = next((s for s in slots if s.get("component_type") == "slide_title"), None)
    t_payload = (title_slot or {}).get("payload", {})
    kicker = str(
        t_payload.get(
            "kicker",
            "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA  •  DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
        )
    )
    main_title = str(t_payload.get("text", meta.get("title", "Paparan Eksekutif")))
    subtitle = str(t_payload.get("subtitle", ""))
    footer_meta = str(
        t_payload.get(
            "footer_meta",
            f"Sumber: Data Dashboard Terkurasi ({str(meta.get('generated_at', ''))[:10]})",
        )
    )

    # Varian Template Resmi Ditjen Bina Bangda (template.pptx split hero visual)
    if slide.get("template_id") == "tpl_cover_bangda_v2":
        cmds = [
            _cmd("insert.textBox", {"rect": [48, 120, 432, 110], "text": main_title}),
            _cmd("format.size", {"size": 28}),
            _cmd("format.bold", {"on": True}),
            _cmd("format.color", {"color": PALETTE_V2["ink"]}),
        ]
        if subtitle:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [48, 238, 432, 52], "text": subtitle}),
                    _cmd("format.size", {"size": 13}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )
        pills_slot = next((s for s in slots if s.get("component_type") == "metric_card_group"), None)
        if pills_slot and pills_slot.get("status") != "needs_data":
            cards = (pills_slot.get("payload") or {}).get("cards", [])[:3]
            pills_cfg = [
                (48, PALETTE_V2["blue"], PALETTE_V2["sky_card"]),
                (194, PALETTE_V2["teal"], PALETTE_V2["teal_card"]),
                (340, PALETTE_V2["emerald"], PALETTE_V2["emerald_card"]),
            ]
            for idx, c in enumerate(cards):
                px, stroke, bg = pills_cfg[idx % len(pills_cfg)]
                val = str(c.get("value", ""))
                sub = str(c.get("subtext") or c.get("label", ""))
                cmds.extend(
                    [
                        _cmd("shape.insert", {"preset": "roundRect", "rect": [px, 305, 138, 95]}),
                        _cmd("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
                        _cmd("shape.fill", {"color": bg}),
                        _cmd("shape.line", {"color": stroke, "width": 1.25}),
                        _cmd("shape.insert", {"preset": "rect", "rect": [px + 8, 313, 24, 3]}),
                        _cmd("shape.fill", {"color": stroke}),
                        _cmd("shape.line", {"none": True}),
                        _cmd("insert.textBox", {"rect": [px + 8, 322, 122, 28], "text": val}),
                        _cmd("format.size", {"size": 16}),
                        _cmd("format.bold", {"on": True}),
                        _cmd("format.color", {"color": stroke}),
                        _cmd("insert.textBox", {"rect": [px + 8, 355, 122, 38], "text": sub}),
                        _cmd("format.size", {"size": 9}),
                        _cmd("format.color", {"color": PALETTE_V2["ink"]}),
                    ]
                )
        cmds.extend(
            [
                _cmd("insert.textBox", {"rect": [48, 480, 432, 20], "text": footer_meta}),
                _cmd("format.size", {"size": 8.5}),
                _cmd("format.color", {"color": PALETTE_V2["subtle"]}),
            ]
        )
        return cmds

    cmds = [
        _cmd("slide.layout", {"layout": "blank"}),
        _cmd("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        _cmd("shape.fill", {"color": PALETTE_V2["bg_soft"]}),
        _cmd("shape.line", {"none": True}),
        _cmd("shape.insert", {"preset": "rect", "rect": [0, 0, 240, 10]}),
        _cmd("shape.fill", {"color": PALETTE_V2["blue"]}),
        _cmd("shape.line", {"none": True}),
        _cmd("shape.insert", {"preset": "rect", "rect": [240, 0, 240, 10]}),
        _cmd("shape.fill", {"color": PALETTE_V2["teal"]}),
        _cmd("shape.line", {"none": True}),
        _cmd("shape.insert", {"preset": "rect", "rect": [480, 0, 240, 10]}),
        _cmd("shape.fill", {"color": PALETTE_V2["orange"]}),
        _cmd("shape.line", {"none": True}),
        _cmd("shape.insert", {"preset": "rect", "rect": [720, 0, 240, 10]}),
        _cmd("shape.fill", {"color": PALETTE_V2["violet"]}),
        _cmd("shape.line", {"none": True}),
        _cmd("insert.textBox", {"rect": [64, 68, 840, 28], "text": kicker}),
        _cmd("format.size", {"size": 10.5}),
        _cmd("format.bold", {"on": True}),
        _cmd("format.color", {"color": PALETTE_V2["blue"]}),
        _cmd("insert.textBox", {"rect": [64, 110, 840, 112], "text": main_title}),
        _cmd("format.size", {"size": 36}),
        _cmd("format.bold", {"on": True}),
        _cmd("format.color", {"color": PALETTE_V2["ink"]}),
    ]
    if subtitle:
        cmds.extend(
            [
                _cmd("insert.textBox", {"rect": [64, 236, 820, 48], "text": subtitle}),
                _cmd("format.size", {"size": 16}),
                _cmd("format.color", {"color": PALETTE_V2["muted"]}),
            ]
        )

    pills_slot = next((s for s in slots if s.get("component_type") == "metric_card_group"), None)
    if pills_slot and pills_slot.get("status") != "needs_data":
        cards = (pills_slot.get("payload") or {}).get("cards", [])
        pill_tones = [PALETTE_V2["blue"], PALETTE_V2["teal"], PALETTE_V2["emerald"], PALETTE_V2["violet"]]
        for idx, card in enumerate(cards[:3]):
            px = 64 + idx * 280
            p_col = pill_tones[idx % len(pill_tones)]
            cmds.extend(
                [
                    _cmd("shape.insert", {"preset": "roundRect", "rect": [px, 314, 256, 98]}),
                    _cmd("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
                    _cmd("shape.fill", {"color": "#FFFFFF"}),
                    _cmd("shape.line", {"color": p_col, "width": 1.5}),
                    _cmd("shape.insert", {"preset": "rect", "rect": [px, 314, 10, 98]}),
                    _cmd("shape.fill", {"color": p_col}),
                    _cmd("shape.line", {"none": True}),
                    _cmd("insert.textBox", {"rect": [px + 22, 326, 222, 34], "text": str(card.get("value", ""))}),
                    _cmd("format.size", {"size": 21}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": p_col}),
                    _cmd("insert.textBox", {"rect": [px + 22, 364, 222, 38], "text": str(card.get("subtext", ""))}),
                    _cmd("format.size", {"size": 10.5}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )

    cmds.extend(
        [
            _cmd("insert.textBox", {"rect": [64, 466, 820, 28], "text": footer_meta}),
            _cmd("format.size", {"size": 10.5}),
            _cmd("format.color", {"color": PALETTE_V2["subtle"]}),
        ]
    )
    return cmds


def _render_slot(slot: dict[str, Any], slot_idx: int) -> list[str]:
    rect = slot.get("rect_pt", [48, 108, 416, 368])
    x, y, w, h = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    comp_type = str(slot.get("component_type", ""))

    if slot.get("status") == "needs_data":
        missing_txt = "; ".join(str(m) for m in slot.get("missing", ["Data diperlukan"]))
        return [
            _cmd("shape.insert", {"preset": "roundRect", "rect": [x, y, w, h]}),
            _cmd("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            _cmd("shape.fill", {"color": PALETTE_V2["orange_card"]}),
            _cmd("shape.line", {"color": PALETTE_V2["amber"], "width": 1.5}),
            _cmd("insert.textBox", {"rect": [x + 16, y + 16, w - 32, h - 32], "text": f"KEBUTUHAN DATA:\n{missing_txt}"}),
            _cmd("format.size", {"size": 12}),
            _cmd("format.bold", {"on": True}),
            _cmd("format.color", {"color": PALETTE_V2["orange"]}),
        ]

    payload = slot.get("payload") or {}

    if comp_type == "metric_card_group":
        cards = payload.get("cards", [])
        n = max(1, len(cards))
        gutter = 22
        card_w = int((w - (n - 1) * gutter) / n)
        cmds: list[str] = []
        for c_idx, c in enumerate(cards):
            cx = x + c_idx * (card_w + gutter)
            acc, bg = _resolve_tone(c.get("accent"), c_idx)
            cmds.extend(
                [
                    _cmd("shape.insert", {"preset": "roundRect", "rect": [cx, y, card_w, h]}),
                    _cmd("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
                    _cmd("shape.fill", {"color": bg}),
                    _cmd("shape.line", {"color": acc, "width": 1.25}),
                    _cmd("shape.insert", {"preset": "rect", "rect": [cx + 12, y + 10, 36, 4]}),
                    _cmd("shape.fill", {"color": acc}),
                    _cmd("shape.line", {"none": True}),
                    _cmd("insert.textBox", {"rect": [cx + 14, y + 20, card_w - 28, 18], "text": str(c.get("label", ""))}),
                    _cmd("format.size", {"size": 9.5}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                    _cmd("insert.textBox", {"rect": [cx + 14, y + 40, card_w - 28, 36], "text": str(c.get("value", ""))}),
                    _cmd("format.size", {"size": 26}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": acc}),
                    _cmd("insert.textBox", {"rect": [cx + 14, y + 78, card_w - 28, 20], "text": str(c.get("subtext", ""))}),
                    _cmd("format.size", {"size": 10}),
                    _cmd("format.color", {"color": PALETTE_V2["ink"]}),
                ]
            )
        return cmds

    if comp_type == "chart_dataset":
        chart_type = str(payload.get("chart_type", "column"))
        pts = payload.get("data_points", [])
        categories = [str(p.get("label", "")) for p in pts]
        values = [p.get("value", 0) for p in pts]
        series_name = str(payload.get("series_name", payload.get("unit", "Nilai")))
        chart_title = str(payload.get("title", payload.get("key_takeaway", "")))
        return [
            _cmd(
                "insert.chart",
                {
                    "type": chart_type,
                    "rect": [x, y, w, h],
                    "categories": categories,
                    "series": [{"name": series_name, "values": values}],
                },
            ),
            _cmd(
                "chart.options",
                {
                    "title": chart_title,
                    "legend": None,
                    "dataLabels": True,
                    "gridlines": True,
                },
            ),
        ]

    if comp_type in ("narrative_block", "bullet_list", "metric_card"):
        acc, bg = _resolve_tone(payload.get("accent"), slot_idx)
        badge = str(payload.get("badge", ""))
        heading = str(payload.get("heading", payload.get("label", "")))
        hero_value = str(payload.get("value", ""))
        subtext = str(payload.get("subtext", ""))
        bullets = payload.get("bullets", [])
        footer_text = str(payload.get("footer_text", ""))

        cmds = [
            _cmd("shape.insert", {"preset": "roundRect", "rect": [x, y, w, h]}),
            _cmd("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            _cmd("shape.fill", {"color": bg}),
            _cmd("shape.line", {"color": acc, "width": 1.25}),
        ]
        cur_y = y + 16
        if badge:
            bar_h = 42
            cmds.extend(
                [
                    _cmd("shape.insert", {"preset": "rect", "rect": [x, y, w, bar_h]}),
                    _cmd("shape.fill", {"color": acc}),
                    _cmd("shape.line", {"none": True}),
                    _cmd("insert.textBox", {"rect": [x + 16, y + 10, w - 32, 24], "text": badge}),
                    _cmd("format.size", {"size": 13}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": "#FFFFFF"}),
                ]
            )
            cur_y = y + bar_h + 12

        if hero_value:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x + 18, cur_y, w - 36, 36], "text": hero_value}),
                    _cmd("format.size", {"size": 26}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": acc}),
                ]
            )
            cur_y += 40

        if heading:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x + 18, cur_y, w - 36, 36], "text": heading}),
                    _cmd("format.size", {"size": 14}),
                    _cmd("format.bold", {"on": True}),
                    _cmd("format.color", {"color": PALETTE_V2["ink"] if badge else acc}),
                ]
            )
            cur_y += 38

        if subtext:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x + 18, cur_y, w - 36, 22], "text": subtext}),
                    _cmd("format.size", {"size": 11}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )
            cur_y += 26

        if bullets:
            if len(bullets) == 1 and not str(bullets[0]).startswith("•"):
                body_txt = str(bullets[0])
            else:
                body_txt = "\n".join(
                    str(b) if str(b).startswith(("•", "1.", "2.", "3.")) else f"• {b}"
                    for b in bullets
                )
            reserved_bottom = 86 if footer_text else 14
            body_h = max(40, (y + h) - cur_y - reserved_bottom)
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x + 18, cur_y, w - 36, body_h], "text": body_txt}),
                    _cmd("format.size", {"size": 11}),
                    _cmd("format.color", {"color": PALETTE_V2["ink"]}),
                ]
            )
            cur_y += body_h + 6

        if footer_text:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x + 18, y + h - 80, w - 36, 70], "text": footer_text}),
                    _cmd("format.size", {"size": 10}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )
        return cmds

    if comp_type == "comparison_table":
        headers = [str(h_txt) for h_txt in payload.get("headers", [])]
        rows = payload.get("rows", [])
        footer_note = payload.get("footer_note")
        font_size = float(payload.get("font_size", 11.0))
        table_h = h - 66 if footer_note else h

        col_widths = payload.get("col_widths_pt")
        if not col_widths or len(col_widths) != len(headers):
            col_w = int(w / max(1, len(headers)))
            col_widths = [col_w] * len(headers)

        cmds = [
            _cmd("insert.table", {"rows": len(rows) + 1, "cols": len(headers), "rect": [x, y, w, table_h]}),
            _cmd("table.style", {"style": "medium2-accent1"}),
            _cmd("table.options", {"headerRow": True, "bandedRows": True}),
        ]
        for c_idx, cw in enumerate(col_widths):
            cmds.append(_cmd("table.columnWidth", {"col": c_idx, "width": int(cw)}))

        cmds.append(_cmd("table.selectCells", {"from": [0, 0], "to": [len(rows), len(headers) - 1]}))
        cmds.append(_cmd("format.size", {"size": font_size}))

        for c_idx, h_text in enumerate(headers):
            cmds.append(_cmd("text.set", {"cell": [0, c_idx], "text": h_text}))
        for r_idx, row in enumerate(rows, start=1):
            for c_idx, cell_val in enumerate(row[: len(headers)]):
                cmds.append(_cmd("text.set", {"cell": [r_idx, c_idx], "text": str(cell_val)}))
        cmds.append(_cmd("edit.deselect"))

        if footer_note:
            cmds.extend(
                [
                    _cmd("insert.textBox", {"rect": [x, y + table_h + 14, w, 36], "text": str(footer_note)}),
                    _cmd("format.size", {"size": 11.5}),
                    _cmd("format.color", {"color": PALETTE_V2["muted"]}),
                ]
            )
        return cmds

    return []


def compile_speaker_script_markdown(compiled_outline: dict[str, Any]) -> str:
    """Bangkitkan dokumen Markdown Naskah Bicara, Alt-Text, & Sitasi langsung dari Outline JSON v2.1."""
    meta = compiled_outline.get("deck_metadata", {})
    slides = compiled_outline.get("slides", [])
    warnings = compiled_outline.get("warnings", [])

    md: list[str] = [
        f"# Naskah Paparan & Audit Sitasi — {meta.get('title', 'Paparan')}",
        "",
        f"- **Target Audiens:** `{meta.get('target_audience', 'pimpinan')}`",
        f"- **Jumlah Slide:** `{meta.get('total_slides', len(slides))}` (`{meta.get('content_slides_count', 0)}` slide konten)",
        f"- **Versi Skema & Katalog:** `v{compiled_outline.get('schema_version', '2.1')}` / `{meta.get('catalog_version', '2026.11.1')}`",
        f"- **Mode Kompilasi:** `{meta.get('mode', 'final')}`",
        "",
        "---",
        "",
    ]

    all_citations: list[str] = []
    needs_data_report: list[str] = []

    for sl in slides:
        s_num = sl.get("slide_number")
        tpl_id = sl.get("template_id")
        grid = sl.get("grid_type")
        slots = sl.get("slots_data", [])
        title_slot = next((s for s in slots if s.get("component_type") == "slide_title"), None)
        title_txt = (title_slot or {}).get("payload", {}).get("text", f"Slide {s_num}")

        md.append(f"## Slide {s_num}: {title_txt}")
        md.append(f"- **Template & Grid:** `{tpl_id}` (`{grid}`)")

        for slot in slots:
            if slot.get("status") == "needs_data":
                msg = f"Slide {s_num} (`{slot.get('slot_id')}`): {', '.join(slot.get('missing', []))}"
                needs_data_report.append(msg)
                md.append(f"- **[NEEDS DATA]** `{slot.get('slot_id')}`: {', '.join(slot.get('missing', []))}")
                continue
            cit = slot.get("source_citation")
            if cit and cit not in all_citations:
                all_citations.append(str(cit))
            if slot.get("component_type") == "chart_dataset":
                alt = (slot.get("payload") or {}).get("alt_text", "")
                md.append(f"- **Aksesibilitas (`alt_text`):** {alt}")
            if slot.get("verification_ids"):
                md.append(f"- **ID Verifikasi Angka:** `{', '.join(slot['verification_ids'])}`")

        notes = sl.get("speaker_notes") or {}
        if notes.get("text"):
            md.append("")
            md.append(f"> **Naskah Bicara:** {notes['text']}")
            if notes.get("source_citation"):
                md.append(f"> *(Sumber: {notes['source_citation']})*")
        md.append("")

    md.append("---")
    md.append("")
    md.append("## Ringkasan Kepatuhan & Sitasi")
    md.append(f"- **Total Sumber Sitasi Terverifikasi:** {len(all_citations)}")
    for c in all_citations:
        md.append(f"  - `{c}`")
    md.append(f"- **Total Slot `needs_data`:** {len(needs_data_report)}")
    for nd in needs_data_report:
        md.append(f"  - {nd}")
    md.append(f"- **Total Peringatan Keamanan / Compiler:** {len(warnings)}")

    return "\n".join(md) + "\n"
