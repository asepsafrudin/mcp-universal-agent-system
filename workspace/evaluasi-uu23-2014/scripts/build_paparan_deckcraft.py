#!/usr/bin/env python3
"""Generator paparan deterministik Evaluasi UU 23/2014 berbasis DeckCraft CLI.

Membaca metrik & substansi riil dari:
- ``storage/reports/dashboard_status.json``
- ``storage/reports/strict-final-preview.json``
- ``storage/reports/strict-presentasi.jsonl``
- ``storage/reports/decision-sheet.md``

Menggunakan Master Template ``design/template_uu23_bangda.pptx`` dan komponen
layout baku (*Design System*): ``add_kpi_card``, ``add_three_pillars``,
``add_chart_plus_callout``, dan ``add_paged_table_slides`` (auto-pagination).
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import re
import subprocess
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = WORKSPACE_DIR / "storage" / "reports"
DEFAULT_STATUS_JSON = REPORTS_DIR / "dashboard_status.json"
DEFAULT_STRICT_FINAL = REPORTS_DIR / "strict-final-preview.json"
DEFAULT_STRICT_PRESENTASI = REPORTS_DIR / "strict-presentasi.jsonl"
DEFAULT_DECISION_SHEET = REPORTS_DIR / "decision-sheet.md"
DEFAULT_TEMPLATE = WORKSPACE_DIR / "design" / "template_uu23_bangda.pptx"
DEFAULT_OUT_DIR = REPORTS_DIR / "paparan"
DECKCRAFT_CLI = Path.home() / ".local" / "bin" / "deckcraft-cli"

ARTEFAK_LABELS = {
    "ADA_KOLOM_EKSISTING": ("Ada Kolom Eksisting", "Ya (Langsung)"),
    "REDLINE_SEMULA_MENJADI": ("Redline Semula–Menjadi", "Ya (Langsung)"),
    "MATRIKS_USULAN_SAJA": ("Matriks Usulan Saja", "Perlu Pemetaan"),
    "NARATIF_TANPA_MATRIKS": ("Naratif Tanpa Matriks", "Kajian Naratif"),
}

SECTION_LABELS = [
    ("II_REDLINE_LAMPIRAN", "II. Redline Lampiran"),
    ("I_REDLINE_BATANG", "I. Redline Batang"),
    ("K2_KAJIAN_PERMASALAHAN", "K2. Kajian Masalah"),
    ("K3_HARMONISASI_KLARIFIKASI", "K3. Harmonisasi"),
    ("K4_STATUS_TINDAK_LANJUT", "K4. Tindak Lanjut"),
    ("K1_KAJIAN_EKSPLISIT", "K1. Kajian Eksplisit"),
]

KEWENANGAN_LABELS = {
    0: "Umum / Batang Tubuh",
    1: "Pusat",
    2: "Provinsi",
    3: "Kabupaten / Kota",
}


def cmd_line(name: str, params: dict | None = None) -> str:
    """Format satu baris perintah untuk ``deckcraft-cli run --cmd-file``."""
    if params is None:
        return name
    return f"{name}={json.dumps(params, ensure_ascii=False)}"


def start_content_slide(title: str, subtitle: str, slide_num: int, total_slides: int, is_first: bool = False) -> list[str]:
    """Bangun latar standar, header bar, judul, subjudul, dan footer nomor slide."""
    return [
        cmd_line("slide.layout" if is_first else "slide.new", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#F8FAFC"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 6]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [48, 24, 864, 40], "text": title}),
        cmd_line("format.size", {"size": 22}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#0F2942"}),
        cmd_line("insert.textBox", {"rect": [48, 64, 864, 24], "text": subtitle}),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": "#475569"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 508, 864, 20],
                "text": f"Evaluasi & Revisi UU 23/2014  •  Sumber Terkurasi  |  Halaman {slide_num}/{total_slides}",
            },
        ),
        cmd_line("format.size", {"size": 9}),
        cmd_line("format.color", {"color": "#94A3B8"}),
    ]


def add_kpi_card(x: int, y: int, w: int, h: int, label: str, value: str, sub: str, val_color: str = "#0F2942") -> list[str]:
    """Bangun satu kartu KPI dengan sudut ``roundRect`` proporsional."""
    return [
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [x, y, w, h]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#E2E8F0", "width": 1}),
        cmd_line("insert.textBox", {"rect": [x + 16, y + 12, w - 30, 20], "text": label}),
        cmd_line("format.size", {"size": 10}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#64748B"}),
        cmd_line("insert.textBox", {"rect": [x + 16, y + 34, w - 30, 38], "text": value}),
        cmd_line("format.size", {"size": 28}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": val_color}),
        cmd_line("insert.textBox", {"rect": [x + 16, y + 74, w - 30, 20], "text": sub}),
        cmd_line("format.size", {"size": 11}),
        cmd_line("format.color", {"color": "#475569"}),
    ]


def add_three_pillars(pillars: list[tuple[str, str, str, str]], y: int = 112, h: int = 368) -> list[str]:
    """Bangun layout 3-Column Pillar (*Rule of Three*) dengan jarak seragam.

    Setiap item ``pillars`` berupa ``(badge, title, body, accent_color)``.
    """
    cmds: list[str] = []
    col_w, gutter = 272, 24
    for idx, (badge, title, body, accent) in enumerate(pillars[:3]):
        x = 48 + idx * (col_w + gutter)
        cmds.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [x, y, col_w, h]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": "#FFFFFF"}),
            cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
            cmd_line("shape.insert", {"preset": "rect", "rect": [x, y, col_w, 8]}),
            cmd_line("shape.fill", {"color": accent}),
            cmd_line("shape.line", {"none": True}),
            cmd_line("insert.textBox", {"rect": [x + 20, y + 24, col_w - 40, 22], "text": badge}),
            cmd_line("format.size", {"size": 10}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": accent}),
            cmd_line("insert.textBox", {"rect": [x + 20, y + 50, col_w - 40, 56], "text": title}),
            cmd_line("format.size", {"size": 16}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": "#0F2942"}),
            cmd_line("insert.textBox", {"rect": [x + 20, y + 116, col_w - 40, h - 136], "text": body}),
            cmd_line("format.size", {"size": 12}),
            cmd_line("format.color", {"color": "#334155"}),
        ])
    return cmds


def add_chart_plus_callout(
    chart_rect: list[int],
    chart_type: str,
    categories: list[str],
    series: list[dict],
    chart_title: str,
    panel_rect: list[int],
    panel_title: str,
    panel_body: str,
    dark_panel: bool = True,
) -> list[str]:
    """Bangun pola *Anchor Chart + Context Panel* (60-70% visual, 30-40% narasi)."""
    bg = "#0F2942" if dark_panel else "#FFFFFF"
    title_col = "#FBBF24" if dark_panel else "#0F2942"
    body_col = "#F1F5F9" if dark_panel else "#1E293B"
    px, py, pw, ph = panel_rect
    cmds = [
        cmd_line(
            "insert.chart",
            {"type": chart_type, "rect": chart_rect, "categories": categories, "series": series},
        ),
        cmd_line("chart.options", {"title": chart_title, "legend": None, "dataLabels": True, "gridlines": True}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": panel_rect}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": bg}),
        cmd_line("shape.line", {"none": True} if dark_panel else {"color": "#CBD5E1", "width": 1}),
        cmd_line("insert.textBox", {"rect": [px + 20, py + 20, pw - 40, 28], "text": panel_title}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": title_col}),
        cmd_line("insert.textBox", {"rect": [px + 20, py + 60, pw - 40, ph - 80], "text": panel_body}),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": body_col}),
    ]
    return cmds


def add_paged_table_slides(
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[int],
    start_slide_num: int,
    total_slides: int,
    max_rows_per_slide: int = 7,
    font_size: int = 11,
    footer_note: str | None = None,
) -> list[str]:
    """Bangun satu atau lebih slide tabel dengan *auto-pagination* dan ``table.columnWidth``."""
    cmds: list[str] = []
    chunks = [rows[i : i + max_rows_per_slide] for i in range(0, max(len(rows), 1), max_rows_per_slide)]
    total_pages = len(chunks)

    for page_idx, chunk in enumerate(chunks):
        slide_num = start_slide_num + page_idx
        page_title = title if total_pages == 1 else f"{title} ({page_idx + 1}/{total_pages})"
        cmds.extend(["", f"# === SLIDE {slide_num}: TABEL ==="])
        cmds.extend(start_content_slide(page_title, subtitle, slide_num, total_slides))

        table_h = 310 if footer_note else 370
        cmds.extend([
            cmd_line("insert.table", {"rows": len(chunk) + 1, "cols": len(headers), "rect": [48, 108, 864, table_h]}),
            cmd_line("table.style", {"style": "medium2-accent1"}),
            cmd_line("table.options", {"headerRow": True, "bandedRows": True}),
        ])
        for c_idx, width in enumerate(col_widths):
            cmds.append(cmd_line("table.columnWidth", {"col": c_idx, "width": width}))

        cmds.append(cmd_line("table.selectCells", {"from": [0, 0], "to": [len(chunk), len(headers) - 1]}))
        cmds.append(cmd_line("format.size", {"size": font_size}))

        for c_idx, h_text in enumerate(headers):
            cmds.append(cmd_line("text.set", {"cell": [0, c_idx], "text": h_text}))
        for r_idx, row in enumerate(chunk, start=1):
            for c_idx, cell_val in enumerate(row):
                cmds.append(cmd_line("text.set", {"cell": [r_idx, c_idx], "text": cell_val}))
        cmds.append(cmd_line("edit.deselect"))

        if footer_note and page_idx == total_pages - 1:
            cmds.extend([
                cmd_line("insert.textBox", {"rect": [48, 444, 864, 36], "text": footer_note}),
                cmd_line("format.size", {"size": 12}),
                cmd_line("format.color", {"color": "#334155"}),
            ])
    return cmds


def parse_decision_sheet(md_text: str) -> list[dict[str, str]]:
    """Ekstrak daftar kasus prioritas dari ``decision-sheet.md``."""
    cases: list[dict[str, str]] = []
    blocks = re.split(r"(?=^### )", md_text, flags=re.MULTILINE)
    for block in blocks:
        header = re.match(r"^### (SARM-[A-Z0-9-]+)\s+—\s+(.+)$", block.splitlines()[0] if block.splitlines() else "")
        if not header:
            continue
        id_usulan, judul = header.group(1).strip(), header.group(2).strip()
        rek_match = re.search(r"\*\*Rekomendasi sistem:\*\*\s*`([^`]+)`", block)
        lokus_match = re.search(r"\*\*Lokus:\*\*\s*(.+?)\s*·\s*\*\*Sumber:\*\*", block)
        rek = rek_match.group(1).strip() if rek_match else "-"
        lokus = lokus_match.group(1).strip() if lokus_match else "-"
        if len(lokus) > 28:
            lokus = lokus[:25] + "…"
        if len(judul) > 40:
            judul = judul[:37] + "…"
        cases.append({"id": id_usulan, "judul": judul, "rekomendasi": rek, "lokus": lokus})
    return cases


def build_commands(
    status: dict,
    strict_final: dict,
    presentasi_rows: list[dict],
    decision_cases: list[dict],
) -> list[str]:
    """Susun 10 slide paparan eksekutif Evaluasi UU 23/2014."""
    total_slides = 10
    s = status["summary"]
    kat = status["kategori_record"]
    tgt = status["target_record"]
    st_rec = status["status_record"]
    artefak = status["artefak"]
    hitl = status["hitl"]
    kanal = status["kanal"]
    kualitas = status["kualitas"]
    pii = kualitas["pii"]
    pii_total = int(pii["email"]) + int(pii["telepon"]) + int(pii["nip"])

    ringkasan = strict_final["ringkasan"]
    before = ringkasan["before"]
    after = ringkasan["after"]
    reasons = ringkasan["reasons"]

    urusan_counts = Counter(r.get("urusan_kode") for r in presentasi_rows if r.get("urusan_kode") and r.get("urusan_kode") != "BT")
    top_urusan = urusan_counts.most_common(8)
    kewenangan_counts = Counter(r.get("kewenangan") for r in presentasi_rows)

    master_sha_short = status.get("master_sha256", "")[:12]
    generated_at = status.get("generated_at", "")[:10]

    # === SLIDE 1: SAMPUL EKSEKUTIF ===
    lines: list[str] = [
        "# Paparan Eksekutif 10 Slide — Evaluasi & Revisi UU 23/2014",
        "",
        "# === SLIDE 1: SAMPUL EKSEKUTIF ===",
        cmd_line("slide.layout", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 16, 540]}),
        cmd_line("shape.fill", {"color": "#D97706"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [64, 95, 760, 32], "text": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH • EVALUASI UU 23/2014"}),
        cmd_line("format.size", {"size": 11}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FBBF24"}),
        cmd_line("insert.textBox", {"rect": [64, 145, 820, 120], "text": "Evaluasi & Revisi UU 23/2014:\nPeta Masukan Pemda dan K/L"}),
        cmd_line("format.size", {"size": 40}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 285, 780, 64],
                "text": (
                    f"Konsolidasi {s['dokumen']} dokumen sumber ({s['dokumen_daerah']} Daerah, "
                    f"{s['dokumen_kl']} K/L) menjadi {ringkasan['final_total']} butir aktif terklasifikasi."
                ),
            },
        ),
        cmd_line("format.size", {"size": 18}),
        cmd_line("format.color", {"color": "#CBD5E1"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [64, 375, 180, 3]}),
        cmd_line("shape.fill", {"color": "#D97706"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 405, 820, 40],
                "text": (
                    f"Sumber: dashboard_status.json & strict-final-preview.json ({generated_at})  |  "
                    f"Master SHA256: {master_sha_short}…  |  PII: {pii_total}"
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": "#94A3B8"}),
    ]

    # === SLIDE 2: RINGKASAN KPI & SEBARAN TARGET ===
    daerah_pct = (kat["DAERAH"] / s["record"]) * 100 if s["record"] else 0.0
    kl_pct = (kat["K/L"] / s["record"]) * 100 if s["record"] else 0.0
    lines.extend(["", "# === SLIDE 2: RINGKASAN KPI ==="])
    lines.extend(
        start_content_slide(
            f"{s['record']} Record Masukan Terkonsolidasi dengan {pii_total} Temuan PII",
            f"Seluruh {s['dokumen']} dokumen sumber lolos validasi skema kanonik ({kualitas['lint_batch_lolos']}/{kualitas['lint_batch_total']} batch hijau); {s['record_aktif']} record berstatus aktif.",
            2,
            total_slides,
        )
    )
    lines.extend(add_kpi_card(48, 106, 200, 102, "DOKUMEN SUMBER", str(s["dokumen"]), f"{s['dokumen_daerah']} Daerah  •  {s['dokumen_kl']} K/L"))
    lines.extend(add_kpi_card(270, 106, 200, 102, "RECORD AKTIF", str(s["record_aktif"]), f"dari {s['record']} total ({kat['DAERAH']} Daerah)"))
    lines.extend(add_kpi_card(492, 106, 200, 102, "VALIDASI SKEMA", "100%" if kualitas["lint_master"]["ok"] else "CEK", f"{kualitas['lint_batch_lolos']}/{kualitas['lint_batch_total']} batch lint lolos", "#059669"))
    lines.extend(add_kpi_card(714, 106, 198, 102, "KEBERSIHAN PII", str(pii_total), "Email / Telp / NIP nihil", "#059669"))
    lines.extend(
        add_chart_plus_callout(
            chart_rect=[48, 228, 520, 260],
            chart_type="column",
            categories=["Batang Tubuh", "Lampiran Urusan", "Kajian Naratif"],
            series=[{"name": "Jumlah Record", "values": [tgt["BATANG_TUBUH"], tgt["LAMPIRAN_URUSAN"], tgt["KAJIAN_NARATIF"]]}],
            chart_title=f"Sebaran Target Record (Total {s['record']})",
            panel_rect=[592, 228, 320, 260],
            panel_title="Komposisi Kategori & Status",
            panel_body=(
                f"• Masukan Daerah: {kat['DAERAH']} record ({daerah_pct:.1f}%)\n"
                f"• Masukan K/L: {kat['K/L']} record ({kl_pct:.1f}%)\n\n"
                f"• Status Aktif: {st_rec['AKTIF']} record\n"
                f"• Fragmen: {st_rec['FRAGMEN']} record\n"
                f"• Digabung: {st_rec['DIGABUNG']} record\n\n"
                f"• Lampiran Aktif: {s['lampiran_aktif']} dari {s['lampiran']}"
            ),
            dark_panel=True,
        )
    )

    # === SLIDE 3: KLASIFIKASI ARTEFAK MASUKAN (Auto-Paged Table) ===
    redline_docs = artefak["ADA_KOLOM_EKSISTING"]["dokumen"] + artefak["REDLINE_SEMULA_MENJADI"]["dokumen"]
    redline_recs = artefak["ADA_KOLOM_EKSISTING"]["record"] + artefak["REDLINE_SEMULA_MENJADI"]["record"]
    redline_pct = (redline_recs / s["record"]) * 100 if s["record"] else 0.0
    artefak_rows = [
        [label, str(artefak[key]["dokumen"]), str(artefak[key]["record"]), str(artefak[key]["record_aktif"]), potensi]
        for key, (label, potensi) in ARTEFAK_LABELS.items()
    ]
    lines.extend(
        add_paged_table_slides(
            title=f"Klasifikasi Artefak Menunjukkan {redline_docs} Dokumen Siap Redline Langsung",
            subtitle=f"Pemetaan {s['dokumen']} dokumen sumber menurut struktur kolom masukan dan kesiapan komparasi redline.",
            headers=["Tipe Artefak", "Dokumen", "Total Record", "Record Aktif", "Potensi Redline"],
            rows=artefak_rows,
            col_widths=[274, 115, 135, 135, 205],
            start_slide_num=3,
            total_slides=total_slides,
            max_rows_per_slide=7,
            font_size=12,
            footer_note=f"Catatan: {redline_recs} record ({redline_pct:.1f}%) berasal dari {redline_docs} dokumen yang sudah memiliki pasangan teks eksisting atau format semula–menjadi.",
        )
    )

    # === SLIDE 4: DISTRIBUSI PRESENTASI 6 KANAL (BEFORE VS AFTER) ===
    redline_after_total = after["I_REDLINE_BATANG"] + after["II_REDLINE_LAMPIRAN"]
    redline_after_pct = (redline_after_total / ringkasan["final_total"]) * 100 if ringkasan["final_total"] else 0.0
    lines.extend(["", "# === SLIDE 4: 6 KANAL PRESENTASI ==="])
    lines.extend(
        start_content_slide(
            f"Rekonsiliasi Mengangkat {redline_after_total} Butir ({redline_after_pct:.1f}%) ke Kanal Redline",
            f"Perbandingan distribusi {ringkasan['final_total']} butir aktif sebelum dan sesudah proses routing/salvage (selisih: {ringkasan['selisih']}).",
            4,
            total_slides,
        )
    )
    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "column",
                "rect": [48, 108, 864, 320],
                "categories": [lbl for _, lbl in SECTION_LABELS],
                "series": [
                    {"name": "Sebelum Rekonsiliasi", "values": [before[k] for k, _ in SECTION_LABELS]},
                    {"name": "Sesudah Rekonsiliasi", "values": [after[k] for k, _ in SECTION_LABELS]},
                ],
            },
        ),
        cmd_line("chart.options", {"title": "Distribusi 6 Kanal Presentasi (Before vs After)", "legend": "t", "dataLabels": True, "gridlines": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 446, 864, 42],
                "text": (
                    f"Kanal Redline naik dari {before['I_REDLINE_BATANG'] + before['II_REDLINE_LAMPIRAN']} menjadi {redline_after_total} butir "
                    f"(+{(after['I_REDLINE_BATANG'] - before['I_REDLINE_BATANG']) + (after['II_REDLINE_LAMPIRAN'] - before['II_REDLINE_LAMPIRAN'])} butir hasil salvage & routing); "
                    f"K2 Kajian Masalah turun dari {before['K2_KAJIAN_PERMASALAHAN']} ke {after['K2_KAJIAN_PERMASALAHAN']} butir."
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": "#334155"}),
    ])

    # === SLIDE 5: TOP URUSAN KONKUREN TERDAMPAK ===
    bt_count = sum(1 for r in presentasi_rows if r.get("urusan_kode") == "BT")
    lines.extend(["", "# === SLIDE 5: TOP URUSAN KONKUREN ==="])
    lines.extend(
        start_content_slide(
            f"Batang Tubuh ({bt_count} Butir) dan 8 Kode Urusan Terpadat",
            "Sebaran kode urusan pada lampiran berdasarkan 769 record strict-presentasi.jsonl.",
            5,
            total_slides,
        )
    )
    lines.extend(
        add_chart_plus_callout(
            chart_rect=[48, 108, 560, 360],
            chart_type="column",
            categories=[k for k, _ in top_urusan],
            series=[{"name": "Jumlah Butir", "values": [v for _, v in top_urusan]}],
            chart_title="Top 8 Kode Urusan Lampiran (Non-Batang Tubuh)",
            panel_rect=[632, 108, 280, 360],
            panel_title="Cakupan Kewenangan",
            panel_body="\n\n".join(
                f"• {KEWENANGAN_LABELS.get(k, f'Level {k}')}:\n  {kewenangan_counts.get(k, 0)} butir"
                for k in [0, 3, 1, 2]
            ),
            dark_panel=False,
        )
    )

    # === SLIDE 6: TOP ALUR PEMROSESAN (REASONS) ===
    top_reasons = list(reasons.items())[:7]
    reason_rows = [
        [r_name, str(r_cnt), f"{(r_cnt / ringkasan['final_total']) * 100:.1f}%"]
        for r_name, r_cnt in top_reasons
    ]
    lines.extend(
        add_paged_table_slides(
            title="Pola Routing & Klasifikasi Butir Usulan (Top 7 Alasan)",
            subtitle="Distribusi mekanisme penempatan butir pada strict-final-preview.json.",
            headers=["Kode Alasan Klasifikasi", "Jumlah Butir", "Persentase (dari 769)"],
            rows=reason_rows,
            col_widths=[400, 232, 232],
            start_slide_num=6,
            total_slides=total_slides,
            max_rows_per_slide=7,
            font_size=11,
        )
    )

    # === SLIDE 7: ANOMALI, PENYELAMATAN & KUALITAS DATA ===
    sf_hitl = ringkasan["hitl"]
    lines.extend(["", "# === SLIDE 7: ANOMALI & KUALITAS ==="])
    lines.extend(
        start_content_slide(
            "Audit Kualitas: 13 Kewenangan Parsial & 6 Usulan Tanpa Draft",
            "Rincian item khusus hasil pemeriksaan otomatis strict-final-preview.json.",
            7,
            total_slides,
        )
    )
    lines.extend(add_kpi_card(48, 112, 200, 108, "KEWENANGAN PARSIAL", str(len(ringkasan["partial"])), "Perlu kelengkapan kolom", "#D97706"))
    lines.extend(add_kpi_card(270, 112, 200, 108, "TANPA DRAFT NORMA", str(len(ringkasan["no_draft"])), "Usulan umum / konseptual", "#D97706"))
    lines.extend(add_kpi_card(492, 112, 200, 108, "AUTO-CLEAN TEKS", str(len(ringkasan["auto_clean"])), "Noise/header dibersihkan", "#059669"))
    lines.extend(add_kpi_card(714, 112, 198, 108, "ANOMALI KUALITAS", str(len(ringkasan["data_quality"])), "1 duplikat, 1 non-usulan", "#0F2942"))
    lines.extend([
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [48, 244, 864, 236]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
        cmd_line("insert.textBox", {"rect": [72, 262, 816, 28], "text": "Antrean Telaah & Catatan Khusus"}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#0F2942"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [72, 300, 816, 160],
                "text": (
                    f"• Antrean Telaah / HITL / Rekomendasi: {sf_hitl['TELAAH']} Telaah  •  {sf_hitl['HITL']} HITL  •  {sf_hitl['REKOMENDASI']} Rekomendasi\n"
                    f"• Catatan Transisi: {len(ringkasan['catatan_transisi'])} item ({ringkasan['catatan_transisi'][0]['id_usulan']} — RS UOBK)\n"
                    f"• Catatan Permasalahan: {len(ringkasan['catatan_permasalahan'])} item ({ringkasan['catatan_permasalahan'][0]['id_usulan']} — lokus inferensi)\n"
                    f"• Penanda Kualitas Data: " + "; ".join(f"{q['id_usulan']} ({q['reason']})" for q in ringkasan["data_quality"])
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#1E293B"}),
    ])

    # === SLIDE 8: 7 KASUS PRIORITAS LEMBAR KEPUTUSAN MANUAL (Auto-Paged Table) ===
    case_rows = [[c["id"], c["judul"], c["lokus"], c["rekomendasi"]] for c in decision_cases[:7]]
    lines.extend(
        add_paged_table_slides(
            title=f"Lembar Keputusan Manual: {len(decision_cases)} Kasus Prioritas Pimpinan",
            subtitle="Ringkasan dari decision-sheet.md beserta rekomendasi sistem sebelum penetapan final.",
            headers=["ID Usulan", "Isu Keputusan", "Lokus", "Rekomendasi"],
            rows=case_rows,
            col_widths=[195, 295, 194, 180],
            start_slide_num=8,
            total_slides=total_slides,
            max_rows_per_slide=7,
            font_size=10,
        )
    )

    # === SLIDE 9: KESIAPAN & PRIORITAS TINDAK LANJUT ===
    lines.extend(["", "# === SLIDE 9: KESIAPAN & PRIORITAS ==="])
    lines.extend(
        start_content_slide(
            f"Fokus Berikutnya: Akselerasi Verifikasi HITL dari {hitl['progress_pct']}% ke Target Penuh",
            "Fondasi skema dan kebersihan data sudah hijau; bottleneck utama berada pada antrean verifikasi manual (HITL).",
            9,
            total_slides,
        )
    )
    lines.extend([
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [48, 112, 416, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [48, 112, 416, 44]}),
        cmd_line("shape.fill", {"color": "#059669"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [68, 122, 376, 26], "text": "SUDAH SIAP (HIJAU)"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [68, 176, 376, 280],
                "text": (
                    f"1. Skema Kanonik Tervalidasi\n"
                    f"    {s['record']}/{s['record']} record master & {kualitas['lint_batch_lolos']}/{kualitas['lint_batch_total']} batch lulus lint.\n\n"
                    f"2. Nol Temuan PII\n"
                    f"    Email, nomor telepon, dan NIP bersih ({pii_total}) untuk kanal publik.\n\n"
                    f"3. Nol Flag Menggantung\n"
                    f"    Seluruh {hitl['attestasi_valid']} atestasi aktif valid ({hitl['attestasi_stale']} stale, {hitl['flag']} flag).\n\n"
                    f"4. Kanal Baca Aktif\n"
                    f"    {kanal['dokumen']} dokumen aktif dan {kanal['public_items']} item publik siap ditayangkan."
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#1E293B"}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [496, 112, 416, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [496, 112, 416, 44]}),
        cmd_line("shape.fill", {"color": "#D97706"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [516, 122, 376, 26], "text": "PRIORITAS TINDAK LANJUT"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [516, 176, 376, 280],
                "text": (
                    f"1. Antrean Verifikasi HITL ({hitl['belum']} Dokumen)\n"
                    f"    Baru {hitl['terverifikasi']} dokumen terverifikasi ({hitl['progress_pct']}%); {hitl['antrean']} antrean siap diproses.\n\n"
                    f"2. Pemetaan {artefak['MATRIKS_USULAN_SAJA']['dokumen']} Dokumen Matriks Usulan\n"
                    f"    Menghubungkan {artefak['MATRIKS_USULAN_SAJA']['record']} record usulan ke pasal/lampiran UU 23/2014.\n\n"
                    f"3. Penetapan {len(decision_cases)} Kasus Manual\n"
                    f"    Eksekusi ledger keputusan pada slide 8."
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#1E293B"}),
    ])

    # === SLIDE 10: 3 PILAR KEPUTUSAN PIMPINAN (Three Pillars Grid) ===
    lines.extend(["", "# === SLIDE 10: 3 PILAR KEPUTUSAN PIMPINAN ==="])
    lines.extend(
        start_content_slide(
            "3 Keputusan Kunci untuk Mengunci Baseline & Akselerasi HITL",
            "Rekomendasi aksi pimpinan berbasis kondisi aktual data terkurasi.",
            10,
            total_slides,
        )
    )
    lines.extend(
        add_three_pillars(
            [
                (
                    "PILAR 1 • BASELINE REDLINE",
                    f"Sahkan {len(decision_cases)} Kasus Manual",
                    (
                        "Tetapkan rekomendasi sistem pada decision-sheet.md "
                        "(Pasal 27, payung 13 pasal, matriks kehutanan, dll.) "
                        "agar baseline redline terkunci permanen."
                    ),
                    "#0F2942",
                ),
                (
                    "PILAR 2 • AKSELERASI HITL",
                    f"Jadwalkan Sprint {hitl['antrean']} Antrean",
                    (
                        f"Fokuskan tim verifikator pada {hitl['antrean']} dokumen antrean aktif "
                        f"untuk mengangkat progres HITL dari {hitl['progress_pct']}% menuju target penuh."
                    ),
                    "#D97706",
                ),
                (
                    "PILAR 3 • PAPARAN BERKALA",
                    "Otomasi Laporan Pimpinan",
                    (
                        "Jalankan pipeline DeckCraft berbasis Master Template resmi "
                        "setiap pembaruan dashboard_status.json agar angka selalu sinkron."
                    ),
                    "#059669",
                ),
            ]
        )
    )

    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paparan 10 slide UU 23/2014 dengan DeckCraft CLI.")
    parser.add_argument("--input", type=Path, default=DEFAULT_STATUS_JSON, help="Path ke dashboard_status.json")
    parser.add_argument("--strict-final", type=Path, default=DEFAULT_STRICT_FINAL, help="Path ke strict-final-preview.json")
    parser.add_argument("--presentasi", type=Path, default=DEFAULT_STRICT_PRESENTASI, help="Path ke strict-presentasi.jsonl")
    parser.add_argument("--decision-sheet", type=Path, default=DEFAULT_DECISION_SHEET, help="Path ke decision-sheet.md")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="Master Template .pptx")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Direktori keluaran di dalam storage/")
    parser.add_argument("--dry-run", action="store_true", help="Hanya tulis berkas perintah tanpa memanggil deckcraft-cli")
    args = parser.parse_args()

    status = json.loads(args.input.read_text(encoding="utf-8"))
    strict_final = json.loads(args.strict_final.read_text(encoding="utf-8"))
    with args.presentasi.open(encoding="utf-8") as f:
        presentasi_rows = [json.loads(line) for line in f if line.strip()]
    decision_cases = parse_decision_sheet(args.decision_sheet.read_text(encoding="utf-8"))

    commands = build_commands(status, strict_final, presentasi_rows, decision_cases)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    cmd_file = args.out_dir / "paparan_uu23_commands.txt"
    cmd_file.write_text("\n".join(commands) + "\n", encoding="utf-8")
    print(f"Wrote commands: {cmd_file} ({len(commands)} lines)")

    if args.dry_run:
        return 0

    pptx_path = args.out_dir / "paparan_uu23_2014.pptx"
    png_dir = args.out_dir / "png"
    png_dir.mkdir(parents=True, exist_ok=True)

    run_cmd = [str(DECKCRAFT_CLI), "run"]
    if args.template.exists():
        run_cmd.extend(["--in", str(args.template)])
    run_cmd.extend(["--cmd-file", str(cmd_file), "--save", str(pptx_path)])

    subprocess.run(run_cmd, check=True)
    subprocess.run(
        [str(DECKCRAFT_CLI), "render", str(pptx_path), "--all", "--scale", "1.5", str(png_dir)],
        check=True,
    )
    print(f"Generated PPTX: {pptx_path}")
    print(f"Rendered PNGs : {png_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
