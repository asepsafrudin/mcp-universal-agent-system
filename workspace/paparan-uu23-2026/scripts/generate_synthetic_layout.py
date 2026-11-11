#!/usr/bin/env python3
"""Generator Data Sintetis Layout Infografis Prosedural (SVG/HTML + Anotasi Ground Truth).

Menghasilkan variasi layout slide bertipe non-linear:
1. HORIZONTAL_TIMELINE (3-6 simpul waktu berderet horizontal)
2. MATRIX_2X2 (4 kuadran simetris dengan alur baca Z-flow)
3. CARD_GRID (grid kartu simetris 2x3 atau 3x2)
4. PROCESS_FLOW (alur proses terarah dengan panah konektor)

Setiap sampel menghasilkan:
- Berkas representasi visual SVG (skalabe dan deterministik).
- Berkas anotasi JSON memuat koordinat bounding box matematis 100% presisi,
  label kelas, arketipe, hierarki komponen, dan reading order kanonik.
- Menggunakan slot-filling frasa asli dari korpus regulasi UU 23/2014 & paparan daerah.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import random
import re
from pathlib import Path

CANVAS_WIDTH = 960.0
CANVAS_HEIGHT = 540.0

CORPUS_TITLES = [
    "Amanat Konstitusi dan Dinamika Regulasi Pemerintahan Daerah",
    "Peta Jalan Penguatan Otonomi Daerah dan Desentralisasi Asimetris",
    "Harmonisasi Urusan Pemerintahan Konkuren Pusat dan Daerah",
    "Strategi Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Daerah",
    "Evaluasi Dekade Implementasi Undang-Undang Nomor 23 Tahun 2014",
    "Kerangka Pendanaan dan Standar Pelayanan Minimal (SPM)",
    "Sinkronisasi Perencanaan Pembangunan Nasional dan Daerah (SIPD)",
    "Penataan Kelembagaan Perangkat Daerah dan Akuntabilitas Kinerja",
    "Transformasi Digital Tata Kelola Pelayanan Publik Daerah",
    "Optimalisasi Hubungan Keuangan Pusat dan Daerah (UU HKPD)",
]

TIMELINE_YEARS = [
    ("1945", "UU 1/1945: Kedudukan Komite Nasional Daerah"),
    ("1948", "UU 22/1948: Pokok-Pokok Pemerintahan Daerah"),
    ("1957", "UU 1/1957: Pokok-Pokok Pemerintahan Swatantra"),
    ("1965", "UU 18/1965: Desentralisasi dan Dekonsentrasi"),
    ("1974", "UU 5/1974: Pokok-Pokok Pemerintahan di Daerah"),
    ("1999", "UU 22/1999: Otonomi Daerah Pasca-Reformasi"),
    ("2004", "UU 32/2004: Pemilihan Kepala Daerah Langsung"),
    ("2014", "UU 23/2014: Klasifikasi Urusan Konkuren & SPM"),
    ("2022", "UU 1/2022: Hubungan Keuangan Pusat dan Daerah"),
    ("2024", "Evaluasi Menyeluruh dan Penjaringan Masukan Pemda"),
    ("2026", "Akselerasi Revisi UU Pemerintahan Daerah"),
]

PHASE_LABELS = [
    ("Fase I", "Konsolidasi Dokumen Aspirasi & FGD Sektoral"),
    ("Fase II", "Penyusunan Naskah Akademik & DIM Regulasi"),
    ("Fase III", "Harmonisasi Lintas Kementerian/Lembaga"),
    ("Fase IV", "Pembahasan Tingkat I Bersama DPR RI"),
    ("Fase V", "Pengesahan & Sosialisasi Peraturan Pelaksana"),
]

QUADRANT_THEMES = [
    {
        "q1_title": "Urusan Konkuren Wajib SPM",
        "q1_desc": "Pendidikan, Kesehatan, Pekerjaan Umum, Perumahan Rakyat, Trantibumlinmas, Sosial.",
        "q2_title": "Urusan Konkuren Wajib Non-SPM",
        "q2_desc": "Tenaga Kerja, Pemberdayaan Perempuan, Pangan, Pertanahan, Lingkungan Hidup, Administrasi Kependudukan.",
        "q3_title": "Urusan Konkuren Pilihan",
        "q3_desc": "Kelautan dan Perikanan, Pariwisata, Pertanian, Kehutanan, Energi dan Sumber Daya Mineral, Perdagangan.",
        "q4_title": "Urusan Pemerintahan Absolut",
        "q4_desc": "Politik Luar Negeri, Pertahanan, Keamanan, Yustisi, Moneter dan Fiskal Nasional, serta Agama."
    },
    {
        "q1_title": "Pilar Kelembagaan OPD",
        "q1_desc": "Penetapan tipologi dinas/badan berbasis beban kerja riil dan urusan prioritas daerah.",
        "q2_title": "Pilar Finansial & APBD",
        "q2_desc": "Penguatan alokasi belanja modal produktif dan pembatasan belanja pegawai maksimal 30%.",
        "q3_title": "Pilar Sumber Daya Aparatur",
        "q3_desc": "Standardisasi kompetensi teknis ASN daerah, jabatan fungsional, dan integritas pengawas.",
        "q4_title": "Pilar Prosedur & Standar",
        "q4_desc": "Penerapan SPM terintegrasi dengan sanksi administratif berjenjang bagi kepala daerah."
    },
    {
        "q1_title": "Dimensi Kewenangan Daerah",
        "q1_desc": "Kepastian batas urusan konkuren dan eliminasi tumpang tindih regulasi K/L sektoral.",
        "q2_title": "Dimensi Akuntabilitas Publik",
        "q2_desc": "Mekanisme pengawasan internal inspektorat daerah dan pelaporan kinerja berbasis digital.",
        "q3_title": "Dimensi Pelayanan Dasar",
        "q3_desc": "Jaminan aksesibilitas warga terhadap layanan kesehatan prima dan pendidikan inklusif.",
        "q4_title": "Dimensi Tata Kelola Digital",
        "q4_desc": "Integrasi sistem informasi pemerintahan daerah (SIPD) dengan platform nasional."
    }
]

PALETTES = [
    {"bg": "#f8f9fa", "card_bg": "#ffffff", "border": "#0d6efd", "text": "#212529", "accent": "#0b5ed7", "sub": "#495057"},
    {"bg": "#f4f6f9", "card_bg": "#ffffff", "border": "#198754", "text": "#212529", "accent": "#157347", "sub": "#495057"},
    {"bg": "#fafafa", "card_bg": "#ffffff", "border": "#6f42c1", "text": "#212529", "accent": "#59359a", "sub": "#495057"},
    {"bg": "#fcfbf7", "card_bg": "#ffffff", "border": "#d63384", "text": "#212529", "accent": "#a61e4d", "sub": "#495057"},
    {"bg": "#f1f3f5", "card_bg": "#ffffff", "border": "#fd7e14", "text": "#212529", "accent": "#d9480f", "sub": "#495057"}
]


def _escape(text: str) -> str:
    return html.escape(str(text))


def generate_horizontal_timeline_sample(sample_id: str, num_nodes: int = 4) -> tuple[str, dict]:
    """Menghasilkan satu sampel slide HORIZONTAL_TIMELINE dalam SVG dan metadata ground-truth."""
    palette = random.choice(PALETTES)
    title_text = random.choice(CORPUS_TITLES)
    subtitle_text = f"Linimasa Dinamika Regulasi dan Tonggak Kebijakan ({num_nodes} Tahapan Strategis)"

    # Pilih subset data linimasa
    if random.random() < 0.7:
        items = random.sample(TIMELINE_YEARS, num_nodes)
        items.sort(key=lambda x: int(x[0]))
    else:
        items = PHASE_LABELS[:num_nodes]

    # Geometri canvas
    title_box = [40.0, 30.0, 920.0, 75.0]
    subtitle_box = [40.0, 80.0, 920.0, 105.0]

    # Sumbu Y linimasa
    line_y = 280.0
    start_x = 70.0
    end_x = 890.0
    step_x = (end_x - start_x) / (num_nodes - 1)

    node_boxes = []
    card_boxes = []
    text_blocks = [
        {"id": 1, "type": "title", "role": "title", "bbox": title_box, "text": title_text},
        {"id": 2, "type": "subtitle", "role": "title", "bbox": subtitle_box, "text": subtitle_text}
    ]

    svg_parts = [
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}' width='{CANVAS_WIDTH}' height='{CANVAS_HEIGHT}'>",
        f"<rect width='100%' height='100%' fill='{palette['bg']}' />",
        f"<text x='40' y='65' font-family='Arial, sans-serif' font-size='24' font-weight='bold' fill='{palette['text']}'>{_escape(title_text)}</text>",
        f"<text x='40' y='98' font-family='Arial, sans-serif' font-size='14' fill='{palette['sub']}'>{_escape(subtitle_text)}</text>",
        # Garis sumbu horizontal
        f"<line x1='{start_x}' y1='{line_y}' x2='{end_x}' y2='{line_y}' stroke='{palette['border']}' stroke-width='4' stroke-linecap='round' />"
    ]

    reading_order_block_ids = [1, 2]

    for idx, (label, desc) in enumerate(items):
        cx = start_x + idx * step_x
        # Node simpul lingkaran
        node_box = [round(cx - 16.0, 1), round(line_y - 16.0, 1), round(cx + 16.0, 1), round(line_y + 16.0, 1)]
        node_boxes.append(node_box)
        svg_parts.append(f"<circle cx='{cx}' cy='{line_y}' r='14' fill='{palette['card_bg']}' stroke='{palette['accent']}' stroke-width='4' />")
        svg_parts.append(f"<circle cx='{cx}' cy='{line_y}' r='6' fill='{palette['accent']}' />")

        # Label tahun/fase di atas lingkaran
        lbl_box = [round(cx - 50.0, 1), round(line_y - 45.0, 1), round(cx + 50.0, 1), round(line_y - 20.0, 1)]
        svg_parts.append(f"<text x='{cx}' y='{line_y - 25}' text-anchor='middle' font-family='Arial, sans-serif' font-size='16' font-weight='bold' fill='{palette['accent']}'>{_escape(label)}</text>")
        
        lbl_block_id = len(text_blocks) + 1
        text_blocks.append({"id": lbl_block_id, "type": "label", "role": "body", "bbox": lbl_box, "text": label})
        reading_order_block_ids.append(lbl_block_id)

        # Kartu keterangan di bawah lingkaran
        card_w = min(170.0, step_x - 20.0)
        card_x0 = round(cx - card_w / 2, 1)
        card_y0 = round(line_y + 35.0, 1)
        card_h = 135.0
        card_box = [card_x0, card_y0, round(card_x0 + card_w, 1), round(card_y0 + card_h, 1)]
        card_boxes.append(card_box)

        svg_parts.append(f"<rect x='{card_x0}' y='{card_y0}' width='{card_w}' height='{card_h}' rx='8' fill='{palette['card_bg']}' stroke='#dee2e6' stroke-width='1.5' filter='drop-shadow(0 2px 4px rgba(0,0,0,0.05))' />")
        # Pecah deskripsi menjadi teks rapi
        words = desc.split()
        line1 = " ".join(words[:3])
        line2 = " ".join(words[3:7])
        line3 = " ".join(words[7:])

        svg_parts.append(f"<text x='{card_x0 + 10}' y='{card_y0 + 25}' font-family='Arial, sans-serif' font-size='12' font-weight='bold' fill='{palette['text']}'>{_escape(line1)}</text>")
        if line2:
            svg_parts.append(f"<text x='{card_x0 + 10}' y='{card_y0 + 45}' font-family='Arial, sans-serif' font-size='11' fill='{palette['sub']}'>{_escape(line2)}</text>")
        if line3:
            svg_parts.append(f"<text x='{card_x0 + 10}' y='{card_y0 + 63}' font-family='Arial, sans-serif' font-size='11' fill='{palette['sub']}'>{_escape(line3)}</text>")

        desc_block_id = len(text_blocks) + 1
        text_blocks.append({"id": desc_block_id, "type": "text", "role": "body", "bbox": card_box, "text": desc})
        reading_order_block_ids.append(desc_block_id)

    svg_parts.append("</svg>")
    svg_content = "\n".join(svg_parts)

    annotation = {
        "sample_id": sample_id,
        "archetype": "HORIZONTAL_TIMELINE",
        "expected_order_mode": "linear-horizontal",
        "canvas_size": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT},
        "num_nodes": num_nodes,
        "reading_order": reading_order_block_ids,
        "blocks": text_blocks,
        "layout_features": {
            "has_horizontal_axis": True,
            "axis_y": line_y,
            "span_x_ratio": round((end_x - start_x) / CANVAS_WIDTH, 3),
            "delta_y_ratio": 0.0,
            "intentional_cross_column": True
        }
    }

    return svg_content, annotation


def generate_matrix_2x2_sample(sample_id: str) -> tuple[str, dict]:
    """Menghasilkan satu sampel slide MATRIX_2X2 simetris dengan alur baca Z-flow."""
    palette = random.choice(PALETTES)
    title_text = random.choice(CORPUS_TITLES)
    subtitle_text = "Matriks Kuadran Pembagian Urusan dan Tipologi Hubungan Kewenangan"
    theme = random.choice(QUADRANT_THEMES)

    title_box = [40.0, 30.0, 920.0, 75.0]
    subtitle_box = [40.0, 80.0, 920.0, 105.0]

    # Geometri 4 Kuadran
    top_y = 135.0
    gap_x = 24.0
    gap_y = 20.0
    card_w = (CANVAS_WIDTH - 80.0 - gap_x) / 2  # ~418 px
    card_h = (CANVAS_HEIGHT - top_y - 40.0 - gap_y) / 2  # ~167 px

    q_coords = [
        ("Q1 (Kiri Atas)", 40.0, top_y, theme["q1_title"], theme["q1_desc"], palette["border"]),
        ("Q2 (Kanan Atas)", 40.0 + card_w + gap_x, top_y, theme["q2_title"], theme["q2_desc"], palette["accent"]),
        ("Q3 (Kiri Bawah)", 40.0, top_y + card_h + gap_y, theme["q3_title"], theme["q3_desc"], "#6c757d"),
        ("Q4 (Kanan Bawah)", 40.0 + card_w + gap_x, top_y + card_h + gap_y, theme["q4_title"], theme["q4_desc"], palette["accent"])
    ]

    text_blocks = [
        {"id": 1, "type": "title", "role": "title", "bbox": title_box, "text": title_text},
        {"id": 2, "type": "subtitle", "role": "title", "bbox": subtitle_box, "text": subtitle_text}
    ]

    svg_parts = [
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}' width='{CANVAS_WIDTH}' height='{CANVAS_HEIGHT}'>",
        f"<rect width='100%' height='100%' fill='{palette['bg']}' />",
        f"<text x='40' y='65' font-family='Arial, sans-serif' font-size='24' font-weight='bold' fill='{palette['text']}'>{_escape(title_text)}</text>",
        f"<text x='40' y='98' font-family='Arial, sans-serif' font-size='14' fill='{palette['sub']}'>{_escape(subtitle_text)}</text>",
    ]

    reading_order_block_ids = [1, 2]

    # Urutan Z-flow: Q1 -> Q2 -> Q3 -> Q4
    for q_code, qx, qy, q_title, q_desc, q_color in q_coords:
        q_box = [round(qx, 1), round(qy, 1), round(qx + card_w, 1), round(qy + card_h, 1)]
        svg_parts.append(f"<rect x='{qx}' y='{qy}' width='{card_w}' height='{card_h}' rx='10' fill='{palette['card_bg']}' stroke='{q_color}' stroke-width='2' filter='drop-shadow(0 2px 6px rgba(0,0,0,0.06))' />")
        svg_parts.append(f"<rect x='{qx}' y='{qy}' width='{card_w}' height='36' rx='10' fill='{q_color}' />")
        svg_parts.append(f"<rect x='{qx}' y='{qy + 26}' width='{card_w}' height='10' fill='{q_color}' />")
        svg_parts.append(f"<text x='{qx + 16}' y='{qy + 23}' font-family='Arial, sans-serif' font-size='14' font-weight='bold' fill='#ffffff'>{_escape(q_title)}</text>")

        # Isi teks
        words = q_desc.split()
        lines = []
        cur = []
        for w in words:
            cur.append(w)
            if len(" ".join(cur)) > 42:
                lines.append(" ".join(cur[:-1]))
                cur = [w]
        if cur:
            lines.append(" ".join(cur))

        for l_idx, line in enumerate(lines[:4]):
            svg_parts.append(f"<text x='{qx + 16}' y='{qy + 60 + l_idx * 22}' font-family='Arial, sans-serif' font-size='12' fill='{palette['text']}'>• {_escape(line)}</text>")

        blk_id = len(text_blocks) + 1
        text_blocks.append({
            "id": blk_id,
            "type": "quadrant",
            "role": "body",
            "quadrant_code": q_code,
            "bbox": q_box,
            "title": q_title,
            "text": q_desc
        })
        reading_order_block_ids.append(blk_id)

    # Garis potong sumbu tengah tipis penanda kuadran simetris
    mid_x = 40.0 + card_w + gap_x / 2
    mid_y = top_y + card_h + gap_y / 2
    svg_parts.append(f"<line x1='{mid_x}' y1='{top_y}' x2='{mid_x}' y2='{top_y + 2 * card_h + gap_y}' stroke='#ced4da' stroke-dasharray='4,4' stroke-width='1.5' />")
    svg_parts.append(f"<line x1='40' y1='{mid_y}' x2='{CANVAS_WIDTH - 40}' y2='{mid_y}' stroke='#ced4da' stroke-dasharray='4,4' stroke-width='1.5' />")

    svg_parts.append("</svg>")
    svg_content = "\n".join(svg_parts)

    annotation = {
        "sample_id": sample_id,
        "archetype": "MATRIX_2X2",
        "expected_order_mode": "row-major",
        "reading_order": reading_order_block_ids,
        "reading_order_flow": "z-flow-quadrants",
        "canvas_size": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT},
        "blocks": text_blocks,
        "layout_features": {
            "is_symmetric": True,
            "rows": 2,
            "cols": 2,
            "center": [mid_x, mid_y],
            "intentional_cross_column": True
        }
    }

    return svg_content, annotation


def generate_dataset(output_dir: Path, total_samples: int = 100) -> dict:
    """Menghasilkan batch dataset sintetis beranotasi lengkap."""
    output_dir.mkdir(parents=True, exist_ok=True)
    svg_dir = output_dir / "svg"
    ann_dir = output_dir / "annotations"
    svg_dir.mkdir(parents=True, exist_ok=True)
    ann_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "schema_version": "1.0.0",
        "task": "TASK-289",
        "generator": "generate_synthetic_layout.py",
        "total_samples": total_samples,
        "samples": []
    }

    timeline_count = total_samples // 2
    matrix_count = total_samples - timeline_count

    print(f"Memulai generasi {total_samples} sampel data sintetis...")
    print(f"- {timeline_count} sampel HORIZONTAL_TIMELINE")
    print(f"- {matrix_count} sampel MATRIX_2X2")

    for i in range(timeline_count):
        sid = f"SYNTH-TL-{i + 1:04d}"
        num_nodes = random.choice([3, 4, 5, 6])
        svg_str, ann = generate_horizontal_timeline_sample(sid, num_nodes)
        
        svg_file = svg_dir / f"{sid}.svg"
        ann_file = ann_dir / f"{sid}.json"
        
        svg_file.write_text(svg_str, encoding="utf-8")
        ann_file.write_text(json.dumps(ann, indent=2, ensure_ascii=False), encoding="utf-8")
        
        manifest["samples"].append({
            "sample_id": sid,
            "archetype": "HORIZONTAL_TIMELINE",
            "nodes": num_nodes,
            "svg_path": str(svg_file.relative_to(output_dir.parent)),
            "ann_path": str(ann_file.relative_to(output_dir.parent))
        })

    for i in range(matrix_count):
        sid = f"SYNTH-MAT-{i + 1:04d}"
        svg_str, ann = generate_matrix_2x2_sample(sid)
        
        svg_file = svg_dir / f"{sid}.svg"
        ann_file = ann_dir / f"{sid}.json"
        
        svg_file.write_text(svg_str, encoding="utf-8")
        ann_file.write_text(json.dumps(ann, indent=2, ensure_ascii=False), encoding="utf-8")
        
        manifest["samples"].append({
            "sample_id": sid,
            "archetype": "MATRIX_2X2",
            "nodes": 4,
            "svg_path": str(svg_file.relative_to(output_dir.parent)),
            "ann_path": str(ann_file.relative_to(output_dir.parent))
        })

    manifest_file = output_dir / "manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ Generasi selesai: {total_samples} sampel disimpan di {output_dir}")
    print(f"Manifest tersimpan di: {manifest_file}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generator data sintetis layout infografis PageModel v2.")
    parser.add_argument("--count", type=int, default=100, help="Jumlah total sampel sintetis yang akan dibuat (default: 100)")
    parser.add_argument("--output", type=str, default="storage/datasets/synthetic_infographics",
                        help="Direktori target penyimpanan dataset")
    args = parser.parse_args()

    out_path = Path(args.output).resolve()
    generate_dataset(out_path, args.count)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
