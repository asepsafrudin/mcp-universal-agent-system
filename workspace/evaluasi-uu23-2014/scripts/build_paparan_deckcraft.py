#!/usr/bin/env python3
"""Generator paparan deterministik 12 slide Evaluasi Undang-Undang Nomor 23 Tahun 2014.

Arsitektur 2 tahap yang ramah multi-mesin:
1. Lapis 1 (``build_payload``): Menarik seluruh metrik & substansi riil dari:
   - ``storage/reports/dashboard_status.json``
   - ``serve/peta_data.py`` (``get_payload()``)
   - ``storage/reports/strict-presentasi.jsonl``
   - ``inputs/master/sarmak_master_atomik.jsonl``
   Menghasilkan ``paparan_payload.json`` (engine-agnostic) agar dapat dipakai ulang
   oleh mesin alternatif lain (PptxGenJS, python-pptx, Marp, Slidev, Quarto, Typst).
2. Lapis 2 (``build_commands``): Merender payload 12 slide ke DeckCraft CLI
   dengan tema cerah & penuh warna (Vibrant Light Theme) serta bahasa Indonesia baku
   tanpa singkatan informal.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import re
import subprocess
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = WORKSPACE_DIR / "storage" / "reports"
SERVE_DIR = WORKSPACE_DIR / "serve"
DEFAULT_STATUS_JSON = REPORTS_DIR / "dashboard_status.json"
DEFAULT_STRICT_PRESENTASI = REPORTS_DIR / "strict-presentasi.jsonl"
DEFAULT_MASTER_JSONL = WORKSPACE_DIR / "inputs" / "master" / "sarmak_master_atomik.jsonl"
DEFAULT_TEMPLATE = WORKSPACE_DIR / "design" / "template_uu23_bangda.pptx"
DEFAULT_OUT_DIR = REPORTS_DIR / "paparan"
DECKCRAFT_CLI = Path.home() / ".local" / "bin" / "deckcraft-cli"

# Palet Cerah & Penuh Warna (Vibrant Light Theme)
PALETTE = {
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
}

ARTEFAK_LABELS = {
    "ADA_KOLOM_EKSISTING": ("Ada Kolom Eksisting", "Ya (Langsung)"),
    "REDLINE_SEMULA_MENJADI": ("Komparasi Semula–Menjadi", "Ya (Langsung)"),
    "MATRIKS_USULAN_SAJA": ("Matriks Usulan Saja", "Perlu Pemetaan"),
    "NARATIF_TANPA_MATRIKS": ("Naratif Tanpa Matriks", "Kajian Naratif"),
}

PASAL_KRUSIAL_URUT = ["Pasal 12", "Pasal 27", "Pasal 251", "Pasal 14", "Pasal 279"]

PASAL_RINGKASAN_YURIDIS = {
    "Pasal 12": (
        "Nomenklatur dan Pembagian Urusan",
        "Nomenklatur komunikasi dan informatika serta persandian belum mewadahi transformasi digital dan keamanan siber; pemisahan tata ruang–agraria serta rincian lalu lintas jalan dinilai belum sinkron.",
    ),
    "Pasal 27": (
        "Kewenangan Laut 0–12 Mil",
        "Penarikan penuh kewenangan laut 0–12 mil ke pemerintah provinsi membatasi ruang gerak kabupaten dan kota (pariwisata bahari serta perikanan) dan memicu friksi zonasi daerah kepulauan.",
    ),
    "Pasal 251": (
        "Pengawasan dan Harmonisasi Peraturan Daerah",
        "Mekanisme pengawasan dan pembatalan Peraturan Daerah pascaputusan Mahkamah Konstitusi serta lambatnya harmonisasi membuat banyak regulasi daerah tidak sinkron dengan peraturan pusat.",
    ),
    "Pasal 14": (
        "Kewenangan Energi dan Bagi Hasil",
        "Ketidakjelasan batas kewenangan pengelolaan minyak dan gas bumi serta pemanfaatan langsung panas bumi di kabupaten dan kota, serta tuntutan kepastian bagi hasil daerah penghasil dan nonpenghasil.",
    ),
    "Pasal 279": (
        "Prinsip Pendanaan dan Wakil Pemerintah Pusat",
        "Pelaksanaan urusan desentralisasi dan tugas Gubernur sebagai Wakil Pemerintah Pusat belum diikuti kepastian alokasi transfer Anggaran Pendapatan dan Belanja Negara ke daerah.",
    ),
}


def _formal_instansi(name: str) -> str:
    """Pertahankan nama instansi resmi secara baku tanpa singkatan informal."""
    replacements = {
        "Kementerian Perencanaan Pembangunan Nasional/Badan Perencanaan Pembangunan Nasional": "Kementerian Perencanaan Pembangunan Nasional/Bappenas",
        "Kementerian Kelautan dan Perikanan Republik Indonesia": "Kementerian Kelautan dan Perikanan",
        "Kementerian Koordinator Bidang Pangan Republik Indonesia": "Kementerian Koordinator Bidang Pangan",
        "Kementerian Ketenagakerjaan Republik Indonesia": "Kementerian Ketenagakerjaan",
        "Kementerian Komunikasi dan Digital RI": "Kementerian Komunikasi dan Digital",
        "Kementerian Sosial RI": "Kementerian Sosial",
        "Badan Siber dan Sandi Negara (BSSN)": "Badan Siber dan Sandi Negara",
        "Badan Pengawas Obat dan Makanan (BPOM)": "Badan Pengawas Obat dan Makanan",
    }
    out = name
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out.strip()


def load_peta_payload() -> dict:
    """Muat payload kanonik dari ``serve/peta_data.py``."""
    if str(SERVE_DIR) not in sys.path:
        sys.path.insert(0, str(SERVE_DIR))
    import peta_data  # type: ignore

    return peta_data.get_payload()


def build_payload(
    status: dict,
    peta: dict,
    presentasi_rows: list[dict],
    master_by_id: dict[str, dict],
) -> dict:
    """Bangun payload JSON terstruktur 12 slide (engine-agnostic, bahasa baku)."""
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

    pasal_stats: list[dict] = []
    for p_name in PASAL_KRUSIAL_URUT:
        pat = re.compile(rf"\b{re.escape(p_name)}\b(?!\d)", re.I)
        matched = [r for r in presentasi_rows if pat.search(r.get("lokus") or "")]
        inst_cnt = Counter()
        for r in matched:
            m = master_by_id.get(r["id_usulan"], {})
            inst = _formal_instansi(m.get("asal_instansi") or r["id_usulan"].rsplit("-", 1)[0])
            inst_cnt[inst] += 1
        top_inst = [{"nama": k, "n": v} for k, v in inst_cnt.most_common(3)]
        judul_isu, pokok = PASAL_RINGKASAN_YURIDIS[p_name]
        pasal_stats.append({
            "pasal": p_name,
            "jumlah": len(matched),
            "judul_isu": judul_isu,
            "pokok_yuridis": pokok,
            "pengusul": top_inst,
        })

    lam = peta["lampiran"]
    bidang_list = lam["bidang"]
    bidang_baru = [b for b in bidang_list if not b["resmi"]]
    sub_baru_all = lam["sub_baru"]
    n_sub_baru_murni = sum(1 for x in sub_baru_all if x.get("jenis") == "baru")
    n_sub_penambahan = sum(1 for x in sub_baru_all if x.get("jenis") != "baru")

    pemda_pct = round((peta["n_daerah_kat"] / peta["total_record"]) * 100)
    kl_pct = round((peta["n_kl_kat"] / peta["total_record"]) * 100)

    return {
        "meta": {
            "judul": "Evaluasi dan Revisi Undang-Undang Nomor 23 Tahun 2014",
            "subjudul": "Dashboard Terpadu, Pasal Krusial, dan Harmonisasi Urusan Konkuren",
            "generated_at": status.get("generated_at", "")[:10],
            "master_sha256": status.get("master_sha256", "")[:12],
            "total_slides": 12,
            "tema": "Vibrant Light Theme",
            "bahasa": "Bahasa Indonesia Baku",
        },
        "slide_01_sampul": {
            "dokumen": s["dokumen"],
            "record": s["record"],
            "pii": pii_total,
            "dokumen_daerah": s["dokumen_daerah"],
            "dokumen_kl": s["dokumen_kl"],
        },
        "slide_02_kpi_dashboard": {
            "dokumen": s["dokumen"],
            "dokumen_daerah": s["dokumen_daerah"],
            "dokumen_kl": s["dokumen_kl"],
            "record": s["record"],
            "record_aktif": s["record_aktif"],
            "fragmen": st_rec["FRAGMEN"],
            "digabung": st_rec["DIGABUNG"],
            "lampiran": s["lampiran"],
            "lampiran_aktif": s["lampiran_aktif"],
            "pii": pii_total,
            "lint_batch_lolos": kualitas["lint_batch_lolos"],
            "lint_batch_total": kualitas["lint_batch_total"],
            "lint_ok": kualitas["lint_master"]["ok"],
            "kategori_record": kat,
        },
        "slide_03_pemangku_kepentingan": {
            "pemda": {
                "usulan": peta["n_daerah_kat"],
                "instansi": peta["n_daerah"],
                "persen": pemda_pct,
                "peran": "menjalankan undang-undang ini di lapangan",
                "top5": [{"nama": _formal_instansi(x["nama"]), "n": x["n"]} for x in peta["instansi_daerah"][:5]],
            },
            "kl": {
                "usulan": peta["n_kl_kat"],
                "instansi": peta["n_kl"],
                "persen": kl_pct,
                "peran": "membina dan mengawasi bidang terkait",
                "top5": [{"nama": _formal_instansi(x["nama"]), "n": x["n"]} for x in peta["instansi_kl"][:5]],
            },
        },
        "slide_04_target_hitl_kanal": {
            "target_record": tgt,
            "hitl": hitl,
            "kanal": kanal,
        },
        "slide_05_artefak": {
            "dokumen": s["dokumen"],
            "record": s["record"],
            "rows": [
                {
                    "kode": key,
                    "label": label,
                    "dokumen": artefak[key]["dokumen"],
                    "record": artefak[key]["record"],
                    "record_aktif": artefak[key]["record_aktif"],
                    "potensi": potensi,
                }
                for key, (label, potensi) in ARTEFAK_LABELS.items()
            ],
        },
        "slide_06_08_pasal_krusial": pasal_stats,
        "slide_09_10_harmonisasi_urusan": {
            "n_bidang": lam["n_bidang"],
            "n_resmi": lam["n_resmi"],
            "n_usulan": lam["n"],
            "n_bidang_baru": lam["n_bidang_baru"],
            "n_usulan_bidang_baru": lam["n_usulan_bidang_baru"],
            "n_lintas_bidang": lam["n_tanpa_bidang"],
            "top10_bidang": bidang_list[:10],
            "bidang_baru": bidang_baru,
            "tabel_bidang": sorted(
                bidang_list[:12] + [b for b in bidang_baru if b not in bidang_list[:12]],
                key=lambda x: (-x["n"], x["label"]),
            ),
        },
        "slide_11_12_sub_urusan_baru": {
            "total_usulan": lam["n_usulan_sub_baru"],
            "n_baru": n_sub_baru_murni,
            "n_penambahan": n_sub_penambahan,
            "items": sub_baru_all,
        },
    }


def cmd_line(name: str, params: dict | None = None) -> str:
    """Format satu baris perintah untuk ``deckcraft-cli run --cmd-file``."""
    if params is None:
        return name
    return f"{name}={json.dumps(params, ensure_ascii=False)}"


def start_light_slide(title: str, subtitle: str, slide_num: int, total_slides: int, accent_color: str) -> list[str]:
    """Bangun kanvas cerah dengan pita aksen warna-warni di atas dan footer sitasi."""
    return [
        cmd_line("slide.new", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": PALETTE["bg"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 8]}),
        cmd_line("shape.fill", {"color": accent_color}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [48, 22, 864, 40], "text": title}),
        cmd_line("format.size", {"size": 20}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
        cmd_line("insert.textBox", {"rect": [48, 62, 864, 24], "text": subtitle}),
        cmd_line("format.size", {"size": 11.5}),
        cmd_line("format.color", {"color": PALETTE["muted"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 508, 864, 20],
                "text": f"Dashboard Evaluasi Undang-Undang Nomor 23 Tahun 2014  •  Data Terkurasi  |  Halaman {slide_num} dari {total_slides}",
            },
        ),
        cmd_line("format.size", {"size": 9}),
        cmd_line("format.color", {"color": PALETTE["subtle"]}),
    ]


def add_colorful_kpi_card(
    x: int, y: int, w: int, h: int, label: str, value: str, sub: str, accent: str, bg: str
) -> list[str]:
    """Kartu metrik utama cerah dengan strip warna aksen di sisi atas."""
    return [
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [x, y, w, h]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": bg}),
        cmd_line("shape.line", {"color": accent, "width": 1.25}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [x + 12, y + 10, 36, 4]}),
        cmd_line("shape.fill", {"color": accent}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [x + 14, y + 20, w - 28, 18], "text": label}),
        cmd_line("format.size", {"size": 9.5}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["muted"]}),
        cmd_line("insert.textBox", {"rect": [x + 14, y + 40, w - 28, 36], "text": value}),
        cmd_line("format.size", {"size": 26}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": accent}),
        cmd_line("insert.textBox", {"rect": [x + 14, y + 78, w - 28, 20], "text": sub}),
        cmd_line("format.size", {"size": 10}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
    ]


def add_paged_table_slides(
    title: str,
    subtitle: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[int],
    start_slide_num: int,
    total_slides: int,
    accent_color: str,
    max_rows_per_slide: int = 7,
    font_size: int = 10.5,
    footer_note: str | None = None,
) -> list[str]:
    """Bangun satu atau lebih slide tabel cerah dengan *auto-pagination*."""
    cmds: list[str] = []
    chunks = [rows[i : i + max_rows_per_slide] for i in range(0, max(len(rows), 1), max_rows_per_slide)]
    total_pages = len(chunks)

    for page_idx, chunk in enumerate(chunks):
        slide_num = start_slide_num + page_idx
        page_title = title if total_pages == 1 else f"{title} ({page_idx + 1}/{total_pages})"
        cmds.extend(["", f"# === SLIDE {slide_num} ==="])
        cmds.extend(start_light_slide(page_title, subtitle, slide_num, total_slides, accent_color))

        table_h = 310 if footer_note else 376
        cmds.extend([
            cmd_line("insert.table", {"rows": len(chunk) + 1, "cols": len(headers), "rect": [48, 102, 864, table_h]}),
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
                cmd_line("format.size", {"size": 11.5}),
                cmd_line("format.color", {"color": PALETTE["muted"]}),
            ])
    return cmds


def build_commands(payload: dict) -> list[str]:
    """Terjemahkan ``paparan_payload.json`` menjadi 12 slide cerah berbahasa baku."""
    total = 12
    meta = payload["meta"]
    s1 = payload["slide_01_sampul"]
    s2 = payload["slide_02_kpi_dashboard"]
    s3 = payload["slide_03_pemangku_kepentingan"]
    s4 = payload["slide_04_target_hitl_kanal"]
    s5 = payload["slide_05_artefak"]
    pasal_list = payload["slide_06_08_pasal_krusial"]
    harm = payload["slide_09_10_harmonisasi_urusan"]
    sub_u = payload["slide_11_12_sub_urusan_baru"]

    # === SLIDE 1: SAMPUL CERAH & PENUH WARNA ===
    lines: list[str] = [
        "# Paparan Dashboard 12 Slide — Tema Cerah & Bahasa Indonesia Baku",
        "",
        "# === SLIDE 1: SAMPUL CERAH ===",
        cmd_line("slide.layout", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": PALETTE["bg_soft"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 240, 10]}),
        cmd_line("shape.fill", {"color": PALETTE["blue"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [240, 0, 240, 10]}),
        cmd_line("shape.fill", {"color": PALETTE["teal"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [480, 0, 240, 10]}),
        cmd_line("shape.fill", {"color": PALETTE["orange"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [720, 0, 240, 10]}),
        cmd_line("shape.fill", {"color": PALETTE["violet"]}),
        cmd_line("shape.line", {"none": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 68, 840, 28],
                "text": "KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA  •  DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH",
            },
        ),
        cmd_line("format.size", {"size": 10.5}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["blue"]}),
        cmd_line(
            "insert.textBox",
            {"rect": [64, 110, 840, 112], "text": "Dashboard Evaluasi dan Revisi\nUndang-Undang Nomor 23 Tahun 2014"},
        ),
        cmd_line("format.size", {"size": 36}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
        cmd_line("insert.textBox", {"rect": [64, 236, 820, 48], "text": meta["subjudul"]}),
        cmd_line("format.size", {"size": 16}),
        cmd_line("format.color", {"color": PALETTE["muted"]}),
    ]
    pills = [
        (64, f"{s1['dokumen']} Dokumen", f"{s1['dokumen_daerah']} Daerah dan {s1['dokumen_kl']} Kementerian/Lembaga", PALETTE["blue"], "#FFFFFF"),
        (344, f"{s1['record']} Butir Data", "Tervalidasi Skema Kanonik", PALETTE["teal"], "#FFFFFF"),
        (624, f"{s1['pii']} Data Pribadi", "Bersih untuk Kanal Publik", PALETTE["emerald"], "#FFFFFF"),
    ]
    for px, p_title, p_sub, p_col, p_bg in pills:
        lines.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [px, 314, 256, 98]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": p_bg}),
            cmd_line("shape.line", {"color": p_col, "width": 1.5}),
            cmd_line("shape.insert", {"preset": "rect", "rect": [px, 314, 10, 98]}),
            cmd_line("shape.fill", {"color": p_col}),
            cmd_line("shape.line", {"none": True}),
            cmd_line("insert.textBox", {"rect": [px + 22, 326, 222, 34], "text": p_title}),
            cmd_line("format.size", {"size": 21}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": p_col}),
            cmd_line("insert.textBox", {"rect": [px + 22, 364, 222, 38], "text": p_sub}),
            cmd_line("format.size", {"size": 10.5}),
            cmd_line("format.color", {"color": PALETTE["muted"]}),
        ])
    lines.extend([
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 466, 820, 28],
                "text": f"Sumber: Data Dashboard Terkurasi ({meta['generated_at']})  |  Kode Verifikasi Master: {meta['master_sha256']}…",
            },
        ),
        cmd_line("format.size", {"size": 10.5}),
        cmd_line("format.color", {"color": PALETTE["subtle"]}),
    ])

    # === SLIDE 2: GAMBARAN UMUM DASHBOARD ===
    lines.extend(["", "# === SLIDE 2: GAMBARAN UMUM DASHBOARD ==="])
    lines.extend(
        start_light_slide(
            f"{s2['record']} Butir Masukan Terkonsolidasi dari {s2['dokumen']} Dokumen Sumber",
            "Ringkasan indikator utama dashboard evaluasi masukan revisi Undang-Undang Nomor 23 Tahun 2014.",
            2,
            total,
            PALETTE["blue"],
        )
    )
    lines.extend(add_colorful_kpi_card(48, 106, 200, 108, "DOKUMEN SUMBER", str(s2["dokumen"]), f"{s2['dokumen_daerah']} Daerah • {s2['dokumen_kl']} Pusat", PALETTE["blue"], PALETTE["sky_card"]))
    lines.extend(add_colorful_kpi_card(270, 106, 200, 108, "BUTIR AKTIF", str(s2["record_aktif"]), f"dari {s2['record']} total butir", PALETTE["teal"], PALETTE["teal_card"]))
    lines.extend(add_colorful_kpi_card(492, 106, 200, 108, "LAMPIRAN AKTIF", str(s2["lampiran_aktif"]), f"dari {s2['lampiran']} lampiran", PALETTE["orange"], PALETTE["orange_card"]))
    lines.extend(add_colorful_kpi_card(714, 106, 198, 108, "VALIDASI SKEMA", f"{s2['lint_batch_lolos']}/{s2['lint_batch_total']}", f"Kelompok lolos • {s2['pii']} data pribadi", PALETTE["emerald"], "#ECFDF5"))
    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "column",
                "rect": [48, 236, 520, 250],
                "categories": ["Aktif", "Fragmen", "Digabung"],
                "series": [{"name": "Jumlah Butir", "values": [s2["record_aktif"], s2["fragmen"], s2["digabung"]]}],
            },
        ),
        cmd_line("chart.options", {"title": f"Status Pemrosesan Butir (Total {s2['record']})", "legend": None, "dataLabels": True, "gridlines": True}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [592, 236, 320, 250]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": PALETTE["violet_card"]}),
        cmd_line("shape.line", {"color": PALETTE["violet"], "width": 1.25}),
        cmd_line("insert.textBox", {"rect": [614, 254, 276, 28], "text": "Sorotan Kualitas Data"}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["violet"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [614, 294, 276, 178],
                "text": (
                    f"• Validasi Skema Master: {'LOLOS' if s2['lint_ok'] else 'PERIKSA'} ({s2['record']}/{s2['record']})\n"
                    f"• Validasi Kelompok: {s2['lint_batch_lolos']} dari {s2['lint_batch_total']} kelompok lulus\n"
                    f"• Kebersihan Data Pribadi: {s2['pii']} surel, telepon, dan nomor induk pegawai\n"
                    f"• Sebaran Kategori: {s2['kategori_record']['DAERAH']} Daerah dan {s2['kategori_record']['K/L']} Kementerian/Lembaga"
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
    ])

    # === SLIDE 3: REKAPITULASI ASPIRASI PEMANGKU KEPENTINGAN ===
    pemda = s3["pemda"]
    kl = s3["kl"]
    lines.extend(["", "# === SLIDE 3: PEMANGKU KEPENTINGAN ==="])
    lines.extend(
        start_light_slide(
            f"Rekapitulasi Aspirasi Pemangku Kepentingan: Daerah ({pemda['usulan']}) dan Pusat ({kl['usulan']})",
            "Perbandingan kontribusi instansi pelaksana di lapangan dengan kementerian dan lembaga pembina sektor.",
            3,
            total,
            PALETTE["teal"],
        )
    )
    stakeholders = [
        (48, "PEMERINTAH DAERAH", f"{pemda['usulan']} usulan", f"{pemda['instansi']} instansi  •  {pemda['persen']}% dari total", f"Peran: {pemda['peran']}", pemda["top5"], PALETTE["teal"], PALETTE["teal_card"]),
        (496, "KEMENTERIAN DAN LEMBAGA", f"{kl['usulan']} usulan", f"{kl['instansi']} instansi  •  {kl['persen']}% dari total", f"Peran: {kl['peran']}", kl["top5"], PALETTE["orange"], PALETTE["orange_card"]),
    ]
    for sx, s_title, s_val, s_meta, s_role, s_top5, s_col, s_bg in stakeholders:
        top_txt = "\n".join(f"• {item['nama']}: {item['n']} usulan" for item in s_top5)
        lines.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [sx, 108, 416, 376]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": s_bg}),
            cmd_line("shape.line", {"color": s_col, "width": 1.5}),
            cmd_line("shape.insert", {"preset": "rect", "rect": [sx, 108, 416, 44]}),
            cmd_line("shape.fill", {"color": s_col}),
            cmd_line("shape.line", {"none": True}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 118, 376, 24], "text": s_title}),
            cmd_line("format.size", {"size": 14}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": "#FFFFFF"}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 162, 376, 40], "text": s_val}),
            cmd_line("format.size", {"size": 28}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": s_col}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 206, 376, 22], "text": s_meta}),
            cmd_line("format.size", {"size": 11.5}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 230, 376, 22], "text": s_role}),
            cmd_line("format.size", {"size": 11}),
            cmd_line("format.color", {"color": PALETTE["muted"]}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 262, 376, 22], "text": "Lima Instansi Pengusul Terbanyak:"}),
            cmd_line("format.size", {"size": 11.5}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [sx + 20, 286, 376, 186], "text": top_txt}),
            cmd_line("format.size", {"size": 10.5}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
        ])

    # === SLIDE 4: SEBARAN TARGET MUATAN & PROGRES VERIFIKASI ===
    tgt = s4["target_record"]
    hitl = s4["hitl"]
    kanal = s4["kanal"]
    lines.extend(["", "# === SLIDE 4: TARGET & VERIFIKASI ==="])
    lines.extend(
        start_light_slide(
            f"Target Muatan: {tgt['BATANG_TUBUH']} Batang Tubuh dan {tgt['LAMPIRAN_URUSAN']} Lampiran Urusan",
            f"Distribusi sasaran muatan serta progres verifikasi manual ({hitl['progress_pct']}%) dan kesiapan kanal baca.",
            4,
            total,
            PALETTE["orange"],
        )
    )
    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "column",
                "rect": [48, 108, 520, 368],
                "categories": ["Batang Tubuh", "Lampiran Urusan", "Kajian Naratif"],
                "series": [{"name": "Jumlah Butir", "values": [tgt["BATANG_TUBUH"], tgt["LAMPIRAN_URUSAN"], tgt["KAJIAN_NARATIF"]]}],
            },
        ),
        cmd_line("chart.options", {"title": "Sebaran Target Muatan Undang-Undang", "legend": None, "dataLabels": True, "gridlines": True}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [592, 108, 320, 174]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": PALETTE["orange_card"]}),
        cmd_line("shape.line", {"color": PALETTE["orange"], "width": 1.25}),
        cmd_line("insert.textBox", {"rect": [612, 122, 280, 24], "text": "Progres Verifikasi Manual"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["orange"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [612, 152, 280, 118],
                "text": (
                    f"• Terverifikasi: {hitl['terverifikasi']} dokumen ({hitl['progress_pct']}%)\n"
                    f"• Belum Verifikasi: {hitl['belum']} dokumen ({hitl['antrean']} antrean)\n"
                    f"• Atestasi Valid: {hitl['attestasi_valid']} dari {hitl['attestasi_total']} (nihil tanda tunda)"
                ),
            },
        ),
        cmd_line("format.size", {"size": 11.5}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [592, 302, 320, 174]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": PALETTE["sky_card"]}),
        cmd_line("shape.line", {"color": PALETTE["blue"], "width": 1.25}),
        cmd_line("insert.textBox", {"rect": [612, 316, 280, 24], "text": "Kesiapan Kanal Publikasi"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["blue"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [612, 346, 280, 118],
                "text": (
                    f"• Dokumen Kanal: {kanal['dokumen']} aktif ({kanal['arsip']} arsip)\n"
                    f"• Antrean Tinjauan: {kanal['review']} dokumen\n"
                    f"• Materi Publik Aktif: {kanal['public_items']} item siap tayang"
                ),
            },
        ),
        cmd_line("format.size", {"size": 11.5}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
    ])

    # === SLIDE 5: PETA 4 TIPE ARTEFAK MASUKAN ===
    art_rows = [
        [r["label"], str(r["dokumen"]), str(r["record"]), str(r["record_aktif"]), r["potensi"]]
        for r in s5["rows"]
    ]
    redline_docs = s5["rows"][0]["dokumen"] + s5["rows"][1]["dokumen"]
    redline_recs = s5["rows"][0]["record"] + s5["rows"][1]["record"]
    lines.extend(
        add_paged_table_slides(
            title=f"Klasifikasi Artefak: {redline_docs} Dokumen ({redline_recs} Butir) Siap Komparasi Langsung",
            subtitle=f"Pemetaan {s5['dokumen']} dokumen sumber menurut struktur kolom masukan pada dashboard.",
            headers=["Tipe Artefak", "Dokumen", "Total Butir", "Butir Aktif", "Kesiapan Komparasi"],
            rows=art_rows,
            col_widths=[274, 115, 135, 135, 205],
            start_slide_num=5,
            total_slides=total,
            accent_color=PALETTE["violet"],
            max_rows_per_slide=7,
            font_size=11.5,
            footer_note=f"Catatan: {(redline_recs / s5['record']) * 100:.1f}% total butir sudah memiliki pasangan teks eksisting atau format semula–menjadi.",
        )
    )

    # === SLIDE 6: KLASTER PRIORITAS MATERI MUATAN PASAL KRUSIAL (GRAFIK) ===
    top5_total = sum(p["jumlah"] for p in pasal_list)
    lines.extend(["", "# === SLIDE 6: TOP 5 PASAL KRUSIAL ==="])
    lines.extend(
        start_light_slide(
            f"Klaster Prioritas Pasal Krusial: {top5_total} Telaah Terkonsentrasi pada Lima Pasal",
            "Inventarisasi lima pasal dengan konsentrasi telaah tertinggi pada materi muatan revisi undang-undang.",
            6,
            total,
            PALETTE["blue"],
        )
    )
    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "column",
                "rect": [48, 108, 540, 368],
                "categories": [p["pasal"] for p in pasal_list],
                "series": [{"name": "Jumlah Telaah", "values": [p["jumlah"] for p in pasal_list]}],
            },
        ),
        cmd_line("chart.options", {"title": "Lima Pasal dengan Konsentrasi Telaah Tertinggi", "legend": None, "dataLabels": True, "gridlines": True}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [612, 108, 300, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": PALETTE["sky_card"]}),
        cmd_line("shape.line", {"color": PALETTE["blue"], "width": 1.25}),
        cmd_line("insert.textBox", {"rect": [632, 128, 260, 28], "text": "Peta Klaster Materi Muatan"}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["blue"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [632, 168, 260, 290],
                "text": (
                    f"1. Urusan dan Kelautan ({pasal_list[0]['jumlah'] + pasal_list[1]['jumlah'] + pasal_list[3]['jumlah']} butir):\n"
                    "   Pasal 12 (21), Pasal 27 (21), Pasal 14 (10)\n\n"
                    f"2. Produk Hukum Daerah ({pasal_list[2]['jumlah']} butir):\n"
                    "   Pasal 251 (12) — Peraturan Daerah\n\n"
                    f"3. Keuangan Daerah ({pasal_list[4]['jumlah']} butir):\n"
                    "   Pasal 279 (8) — Transfer dan Pendanaan"
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
    ])

    # === SLIDE 7: BEDAH YURIDIS PASAL KRUSIAL (1/2) — PASAL 12, 27, 251 ===
    lines.extend(["", "# === SLIDE 7: BEDAH PASAL 12, 27, 251 ==="])
    lines.extend(
        start_light_slide(
            "Pokok Permasalahan Yuridis (1/2): Pasal 12, Pasal 27, dan Pasal 251",
            "Identifikasi isu hukum utama dan instansi pengusul pada tiga pasal terpadat.",
            7,
            total,
            PALETTE["teal"],
        )
    )
    pillar_colors = [
        (PALETTE["blue"], PALETTE["sky_card"]),
        (PALETTE["teal"], PALETTE["teal_card"]),
        (PALETTE["orange"], PALETTE["orange_card"]),
    ]
    for idx, p_item in enumerate(pasal_list[:3]):
        col_w, gutter = 272, 24
        px = 48 + idx * (col_w + gutter)
        acc, bg = pillar_colors[idx]
        pengusul_str = "; ".join(f"{x['nama']} ({x['n']})" for x in p_item["pengusul"][:3])
        lines.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [px, 108, col_w, 376]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": bg}),
            cmd_line("shape.line", {"color": acc, "width": 1.25}),
            cmd_line("shape.insert", {"preset": "rect", "rect": [px, 108, col_w, 40]}),
            cmd_line("shape.fill", {"color": acc}),
            cmd_line("shape.line", {"none": True}),
            cmd_line("insert.textBox", {"rect": [px + 16, 116, col_w - 32, 24], "text": f"{p_item['pasal']}  •  {p_item['jumlah']} Butir"}),
            cmd_line("format.size", {"size": 13}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": "#FFFFFF"}),
            cmd_line("insert.textBox", {"rect": [px + 16, 158, col_w - 32, 44], "text": p_item["judul_isu"]}),
            cmd_line("format.size", {"size": 13}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [px + 16, 206, col_w - 32, 164], "text": p_item["pokok_yuridis"]}),
            cmd_line("format.size", {"size": 11}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [px + 16, 376, col_w - 32, 98], "text": f"Pengusul utama: {pengusul_str}"}),
            cmd_line("format.size", {"size": 10}),
            cmd_line("format.color", {"color": PALETTE["muted"]}),
        ])

    # === SLIDE 8: BEDAH YURIDIS PASAL KRUSIAL (2/2) — PASAL 14 & PASAL 279 ===
    lines.extend(["", "# === SLIDE 8: BEDAH PASAL 14 & 279 ==="])
    lines.extend(
        start_light_slide(
            "Pokok Permasalahan Yuridis (2/2): Pasal 14 dan Pasal 279",
            "Pembagian kewenangan energi dan sumber daya mineral serta konsistensi prinsip pendanaan desentralisasi.",
            8,
            total,
            PALETTE["violet"],
        )
    )
    pair_colors = [(PALETTE["violet"], PALETTE["violet_card"]), (PALETTE["emerald"], "#ECFDF5")]
    for idx, p_item in enumerate(pasal_list[3:5]):
        px = 48 + idx * 448
        acc, bg = pair_colors[idx]
        pengusul_str = "; ".join(f"{x['nama']} ({x['n']})" for x in p_item["pengusul"][:3])
        lines.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [px, 108, 416, 368]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": bg}),
            cmd_line("shape.line", {"color": acc, "width": 1.25}),
            cmd_line("shape.insert", {"preset": "rect", "rect": [px, 108, 416, 44]}),
            cmd_line("shape.fill", {"color": acc}),
            cmd_line("shape.line", {"none": True}),
            cmd_line("insert.textBox", {"rect": [px + 20, 118, 376, 26], "text": f"{p_item['pasal']}  •  {p_item['jumlah']} Butir Telaah"}),
            cmd_line("format.size", {"size": 14}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": "#FFFFFF"}),
            cmd_line("insert.textBox", {"rect": [px + 20, 166, 376, 46], "text": p_item["judul_isu"]}),
            cmd_line("format.size", {"size": 15}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [px + 20, 218, 376, 146], "text": p_item["pokok_yuridis"]}),
            cmd_line("format.size", {"size": 12}),
            cmd_line("format.color", {"color": PALETTE["ink"]}),
            cmd_line("insert.textBox", {"rect": [px + 20, 372, 376, 92], "text": f"Instansi pengusul utama:\n{pengusul_str}"}),
            cmd_line("format.size", {"size": 10.5}),
            cmd_line("format.color", {"color": PALETTE["muted"]}),
        ])

    # === SLIDE 9: HARMONISASI PEMBAGIAN URUSAN KONKUREN ===
    lines.extend(["", "# === SLIDE 9: HARMONISASI URUSAN KONKUREN ==="])
    lines.extend(
        start_light_slide(
            f"Harmonisasi Urusan Konkuren: {harm['n_bidang']} Bidang dan {harm['n_usulan']} Usulan Lampiran",
            f"{harm['n_resmi']} bidang kanonik, {harm['n_bidang_baru']} bidang baru ({harm['n_usulan_bidang_baru']} usulan), serta {harm['n_lintas_bidang']} usulan lintas bidang.",
            9,
            total,
            PALETTE["blue"],
        )
    )
    top10 = harm["top10_bidang"]
    short_bidang = {
        "Perumahan dan Kawasan Permukiman": "Perumahan dan Permukiman",
        "Pemberdayaan Masyarakat dan Desa": "Pemberdayaan Desa",
    }
    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "bar",
                "rect": [174, 108, 414, 368],
                "categories": [short_bidang.get(b["label"], b["label"]) for b in reversed(top10)],
                "series": [{"name": "Usulan", "values": [b["n"] for b in reversed(top10)]}],
            },
        ),
        cmd_line("chart.options", {"title": "Sepuluh Bidang Urusan Terpadat", "legend": None, "dataLabels": True, "gridlines": True}),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [612, 108, 300, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": PALETTE["orange_card"]}),
        cmd_line("shape.line", {"color": PALETTE["orange"], "width": 1.5}),
        cmd_line("insert.textBox", {"rect": [632, 126, 260, 28], "text": f"Sorotan {harm['n_bidang_baru']} Bidang Baru"}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": PALETTE["orange"]}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [632, 164, 260, 290],
                "text": (
                    "Usulan nomenklatur di luar 32 bidang kanonik Lampiran Undang-Undang:\n\n"
                    + "\n\n".join(f"• {b['label']}: {b['n']} usulan" for b in harm["bidang_baru"])
                    + f"\n\n• Lintas Bidang: {harm['n_lintas_bidang']} usulan"
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": PALETTE["ink"]}),
    ])

    # === SLIDE 10: MATRIKS REKAPITULASI BIDANG URUSAN KONKUREN ===
    top_plus_new = harm["top10_bidang"][:4] + harm["bidang_baru"]
    bidang_tbl_rows = [
        [
            b["label"],
            str(b["n"]),
            "Bidang Baru" if not b["resmi"] else "Kanonik (Volume Tertinggi)",
        ]
        for b in top_plus_new
    ]
    lines.extend(
        add_paged_table_slides(
            title="Matriks Lampiran: Bidang Terpadat dan Tiga Usulan Bidang Baru",
            subtitle=f"Rekapitulasi dari {harm['n_bidang']} bidang ({harm['n_usulan']} usulan) yang menyorot empat volume tertinggi dan tiga bidang baru.",
            headers=["Bidang Urusan Konkuren", "Volume Usulan", "Status Nomenklatur"],
            rows=bidang_tbl_rows,
            col_widths=[454, 160, 250],
            start_slide_num=10,
            total_slides=total,
            accent_color=PALETTE["teal"],
            max_rows_per_slide=7,
            font_size=11,
        )
    )

    # === SLIDE 11–12: USULAN SUB-URUSAN BARU ===
    sub_rows = [
        [
            item["label"],
            item["bidang"],
            "Sub-Urusan Baru" if item["jenis"] == "baru" else "Penambahan Eksisting",
        ]
        for item in sub_u["items"]
    ]
    lines.extend(
        add_paged_table_slides(
            title=f"Usulan Sub-Urusan Baru: {sub_u['total_usulan']} Usulan ({sub_u['n_baru']} Baru, {sub_u['n_penambahan']} Penambahan)",
            subtitle="Sepuluh usulan belum ada di Lampiran Undang-Undang; empat lainnya penambahan eksisting.",
            headers=["Usulan Sub-Urusan", "Bidang Urusan Induk", "Kategori Usulan"],
            rows=sub_rows,
            col_widths=[414, 240, 210],
            start_slide_num=11,
            total_slides=total,
            accent_color=PALETTE["violet"],
            max_rows_per_slide=7,
            font_size=10,
        )
    )

    return lines


from slide_engine import (  # noqa: E402
    SessionAuditStore,
    compile_deck_outline,
    compile_deckcraft_commands,
    compile_speaker_script_markdown,
    verify_numbers,
)


def build_v2_outline(
    payload: dict,
    audit_store: SessionAuditStore | None = None,
) -> dict:
    """Bangun dan kompilasi Outline JSON v2.1 terverifikasi untuk 12 slide Evaluasi UU 23/2014."""
    store = audit_store if audit_store is not None else SessionAuditStore()
    meta = payload["meta"]
    s1 = payload["slide_01_sampul"]
    s2 = payload["slide_02_kpi_dashboard"]
    s3 = payload["slide_03_pemangku_kepentingan"]
    s4 = payload["slide_04_target_hitl_kanal"]
    s5 = payload["slide_05_artefak"]
    pasal_list = payload["slide_06_08_pasal_krusial"]
    harm = payload["slide_09_10_harmonisasi_urusan"]
    sub_u = payload["slide_11_12_sub_urusan_baru"]

    pemda = s3["pemda"]
    kl = s3["kl"]
    tgt = s4["target_record"]
    hitl = s4["hitl"]
    kanal = s4["kanal"]
    redline_docs = s5["rows"][0]["dokumen"] + s5["rows"][1]["dokumen"]
    redline_recs = s5["rows"][0]["record"] + s5["rows"][1]["record"]
    redline_pct = round((redline_recs / s5["record"]) * 100.0, 1)
    top5_total = sum(p["jumlah"] for p in pasal_list)

    # Langkah 4 SOP: Verifikasi seluruh klaim angka turunan secara deterministik
    ver_res = verify_numbers(
        claims=[
            {
                "claim_id": "c_pemda_share",
                "type": "share",
                "series": [pemda["usulan"], s2["record"]],
                "stated": f"kontribusi pemerintah daerah mencapai {pemda['persen']}% dari total usulan",
            },
            {
                "claim_id": "c_kl_share",
                "type": "share",
                "series": [kl["usulan"], s2["record"]],
                "stated": f"kontribusi kementerian dan lembaga mencapai {kl['persen']}% dari total usulan",
            },
            {
                "claim_id": "c_target_sum",
                "type": "sum",
                "series": [tgt["BATANG_TUBUH"], tgt["LAMPIRAN_URUSAN"], tgt["KAJIAN_NARATIF"]],
                "stated": f"total {s2['record']} butir sasaran muatan",
            },
            {
                "claim_id": "c_redline_share",
                "type": "share",
                "series": [redline_recs, s5["record"]],
                "stated": f"kesiapan komparasi langsung mencapai {redline_pct}% dari total butir",
            },
            {
                "claim_id": "c_pasal_sum",
                "type": "sum",
                "series": [p["jumlah"] for p in pasal_list],
                "stated": f"terkonsentrasi {top5_total} telaah pada lima pasal krusial",
            },
            {
                "claim_id": "c_sub_sum",
                "type": "sum",
                "series": [sub_u["n_baru"], sub_u["n_penambahan"]],
                "stated": f"total {sub_u['total_usulan']} usulan sub-urusan baru dan penambahan",
            },
        ],
        audit_store=store,
    )
    ver_map = {r["claim_id"]: r["verification_id"] for r in ver_res["results"] if r["verified"]}

    cit_status = "storage/reports/dashboard_status.json"
    cit_peta = "serve/peta_data.py (sarmak_master_atomik.jsonl)"
    cit_strict = "storage/reports/strict-presentasi.jsonl & sarmak_master_atomik.jsonl"

    slides_input = [
        # Slide 1: Cover
        {
            "slide_number": 1,
            "template_id": "tpl_cover_executive_v2",
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": "Dashboard Evaluasi dan Revisi\nUndang-Undang Nomor 23 Tahun 2014",
                        "subtitle": meta["subjudul"],
                    },
                },
                {
                    "slot_id": "slot_2_highlight_pills",
                    "component_type": "metric_card_group",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "cards": [
                            {
                                "label": "DOKUMEN",
                                "value": f"{s1['dokumen']} Dokumen",
                                "subtext": f"{s1['dokumen_daerah']} Daerah & {s1['dokumen_kl']} Pusat",
                            },
                            {
                                "label": "BUTIR DATA",
                                "value": f"{s1['record']} Butir Data",
                                "subtext": "Tervalidasi Skema Kanonik",
                            },
                            {
                                "label": "DATA PRIBADI",
                                "value": f"{s1['pii']} Data Pribadi",
                                "subtext": "Bersih untuk Kanal Publik",
                            },
                        ]
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Paparan ini menyajikan konsolidasi {s1['dokumen']} dokumen sumber menjadi {s1['record']} butir data tervalidasi dengan {s1['pii']} kebocoran data pribadi.",
                "source_citation": cit_status,
            },
        },
        # Slide 2: KPI Dashboard
        {
            "slide_number": 2,
            "template_id": "tpl_hybrid_kpi_chart_callout_v2",
            "accent_color": PALETTE["blue"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"{s2['record']} Butir Masukan Terkonsolidasi dari {s2['dokumen']} Dokumen Sumber",
                        "subtitle": "Ringkasan indikator utama dashboard evaluasi masukan revisi Undang-Undang Nomor 23 Tahun 2014.",
                    },
                },
                {
                    "slot_id": "slot_2_kpi_strip",
                    "component_type": "metric_card_group",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "cards": [
                            {"label": "DOKUMEN SUMBER", "value": str(s2["dokumen"]), "subtext": f"{s2['dokumen_daerah']} Daerah • {s2['dokumen_kl']} Pusat", "accent": "blue"},
                            {"label": "BUTIR AKTIF", "value": str(s2["record_aktif"]), "subtext": f"dari {s2['record']} total butir", "accent": "teal"},
                            {"label": "LAMPIRAN AKTIF", "value": str(s2["lampiran_aktif"]), "subtext": f"dari {s2['lampiran']} lampiran", "accent": "orange"},
                            {"label": "VALIDASI SKEMA", "value": f"{s2['lint_batch_lolos']}/{s2['lint_batch_total']}", "subtext": f"Lolos • {s2['pii']} data pribadi", "accent": "emerald"},
                        ]
                    },
                },
                {
                    "slot_id": "slot_3_chart",
                    "component_type": "chart_dataset",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "chart_type": "column",
                        "value_semantics": "snapshot",
                        "unit": "butir",
                        "title": f"Status Pemrosesan Butir (Total {s2['record']})",
                        "alt_text": f"Grafik kolom status pemrosesan butir: {s2['record_aktif']} aktif, {s2['fragmen']} fragmen, dan {s2['digabung']} digabung.",
                        "data_points": [
                            {"label": "Aktif", "value": s2["record_aktif"]},
                            {"label": "Fragmen", "value": s2["fragmen"]},
                            {"label": "Digabung", "value": s2["digabung"]},
                        ],
                        "key_takeaway": f"Sebanyak {s2['record_aktif']} butir berstatus aktif setelah pembersihan fragmen.",
                    },
                },
                {
                    "slot_id": "slot_4_callout",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "heading": "Sorotan Kualitas Data",
                        "accent": "violet",
                        "bullets": [
                            f"Validasi Skema Master: LOLOS ({s2['record']}/{s2['record']})",
                            f"Validasi Kelompok: {s2['lint_batch_lolos']}/{s2['lint_batch_total']} kelompok lulus",
                            f"Kebersihan Data Pribadi: {s2['pii']} temuan",
                            f"Sebaran: {s2['kategori_record']['DAERAH']} Daerah & {s2['kategori_record']['K/L']} Pusat",
                        ],
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Dari {s2['record']} butir masukan, {s2['record_aktif']} butir telah berstatus aktif dan lulus 100% pemeriksaan skema.",
                "source_citation": cit_status,
            },
        },
        # Slide 3: Pemangku Kepentingan
        {
            "slide_number": 3,
            "template_id": "tpl_two_column_a8f91c2b4e",
            "accent_color": PALETTE["teal"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Rekapitulasi Aspirasi Pemangku Kepentingan: Daerah ({pemda['usulan']}) dan Pusat ({kl['usulan']})",
                        "subtitle": "Perbandingan kontribusi instansi pelaksana di lapangan dengan kementerian dan lembaga pembina sektor.",
                    },
                },
                {
                    "slot_id": "slot_2_narrative_block",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "verification_ids": [ver_map["c_pemda_share"]],
                    "payload": {
                        "badge": "PEMERINTAH DAERAH",
                        "value": f"{pemda['usulan']} usulan",
                        "heading": f"{pemda['instansi']} instansi • {pemda['persen']}% dari total",
                        "accent": "teal",
                        "bullets": [f"{item['nama']}: {item['n']} usulan" for item in pemda["top5"]],
                    },
                },
                {
                    "slot_id": "slot_3_chart_or_visual",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "verification_ids": [ver_map["c_kl_share"]],
                    "payload": {
                        "badge": "KEMENTERIAN DAN LEMBAGA",
                        "value": f"{kl['usulan']} usulan",
                        "heading": f"{kl['instansi']} instansi • {kl['persen']}% dari total",
                        "accent": "orange",
                        "bullets": [f"{item['nama']}: {item['n']} usulan" for item in kl["top5"]],
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Pemerintah daerah menyumbang {pemda['usulan']} usulan ({pemda['persen']}%), sedangkan kementerian dan lembaga menyumbang {kl['usulan']} usulan ({kl['persen']}%).",
                "source_citation": cit_peta,
            },
        },
        # Slide 4: Target Muatan & HITL
        {
            "slide_number": 4,
            "template_id": "tpl_hybrid_chart_dual_cards_v2",
            "accent_color": PALETTE["orange"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Target Muatan: {tgt['BATANG_TUBUH']} Batang Tubuh dan {tgt['LAMPIRAN_URUSAN']} Lampiran Urusan",
                        "subtitle": f"Distribusi sasaran muatan serta progres verifikasi manual ({hitl['progress_pct']}%) dan kesiapan kanal baca.",
                    },
                },
                {
                    "slot_id": "slot_2_chart",
                    "component_type": "chart_dataset",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "verification_ids": [ver_map["c_target_sum"]],
                    "payload": {
                        "chart_type": "column",
                        "value_semantics": "snapshot",
                        "unit": "butir",
                        "title": "Sebaran Target Muatan Undang-Undang",
                        "alt_text": f"Grafik kolom target muatan: Batang Tubuh {tgt['BATANG_TUBUH']} butir, Lampiran Urusan {tgt['LAMPIRAN_URUSAN']} butir, dan Kajian Naratif {tgt['KAJIAN_NARATIF']} butir.",
                        "data_points": [
                            {"label": "Batang Tubuh", "value": tgt["BATANG_TUBUH"]},
                            {"label": "Lampiran Urusan", "value": tgt["LAMPIRAN_URUSAN"]},
                            {"label": "Kajian Naratif", "value": tgt["KAJIAN_NARATIF"]},
                        ],
                        "key_takeaway": f"Sasaran revisi terbagi atas {tgt['BATANG_TUBUH']} Batang Tubuh dan {tgt['LAMPIRAN_URUSAN']} Lampiran Urusan.",
                    },
                },
                {
                    "slot_id": "slot_3_top_card",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "heading": "Progres Verifikasi Manual",
                        "accent": "orange",
                        "bullets": [
                            f"Terverifikasi: {hitl['terverifikasi']} dokumen ({hitl['progress_pct']}%)",
                            f"Belum Verifikasi: {hitl['belum']} dokumen ({hitl['antrean']} antrean)",
                            f"Atestasi Valid: {hitl['attestasi_valid']} dari {hitl['attestasi_total']}",
                        ],
                    },
                },
                {
                    "slot_id": "slot_4_bottom_card",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "payload": {
                        "heading": "Kesiapan Kanal Publikasi",
                        "accent": "blue",
                        "bullets": [
                            f"Dokumen Kanal: {kanal['dokumen']} aktif ({kanal['arsip']} arsip)",
                            f"Antrean Tinjauan: {kanal['review']} dokumen",
                            f"Materi Publik Aktif: {kanal['public_items']} item siap tayang",
                        ],
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Sebanyak {tgt['BATANG_TUBUH']} butir menyasar Batang Tubuh dan {tgt['LAMPIRAN_URUSAN']} butir menyasar Lampiran Urusan.",
                "source_citation": cit_status,
            },
        },
        # Slide 5: Klasifikasi 4 Tipe Artefak
        {
            "slide_number": 5,
            "template_id": "tpl_grid_table_A_v2",
            "accent_color": PALETTE["violet"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Klasifikasi Artefak: {redline_docs} Dokumen ({redline_recs} Butir) Siap Komparasi Langsung",
                        "subtitle": f"Pemetaan {s5['dokumen']} dokumen sumber menurut struktur kolom masukan pada dashboard.",
                    },
                },
                {
                    "slot_id": "slot_2_table",
                    "component_type": "comparison_table",
                    "provenance": "factual",
                    "source_citation": cit_status,
                    "verification_ids": [ver_map["c_redline_share"]],
                    "payload": {
                        "headers": ["Tipe Artefak", "Dokumen", "Total Butir", "Butir Aktif", "Kesiapan Komparasi"],
                        "rows": [
                            [r["label"], str(r["dokumen"]), str(r["record"]), str(r["record_aktif"]), r["potensi"]]
                            for r in s5["rows"]
                        ],
                        "col_widths_pt": [274, 115, 135, 135, 205],
                        "footer_note": f"Catatan: {redline_pct}% total butir sudah memiliki pasangan teks eksisting atau format semula–menjadi.",
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Sebanyak {redline_docs} dokumen ({redline_recs} butir atau {redline_pct}%) siap dikomparasi langsung dalam matriks persandingan.",
                "source_citation": cit_status,
            },
        },
        # Slide 6: Top 5 Pasal Krusial
        {
            "slide_number": 6,
            "template_id": "tpl_hybrid_anchor_chart_panel_v2",
            "accent_color": PALETTE["blue"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Klaster Prioritas Pasal Krusial: {top5_total} Telaah Terkonsentrasi pada Lima Pasal",
                        "subtitle": "Inventarisasi lima pasal dengan konsentrasi telaah tertinggi pada materi muatan revisi undang-undang.",
                    },
                },
                {
                    "slot_id": "slot_2_chart",
                    "component_type": "chart_dataset",
                    "provenance": "factual",
                    "source_citation": cit_strict,
                    "verification_ids": [ver_map["c_pasal_sum"]],
                    "payload": {
                        "chart_type": "column",
                        "value_semantics": "snapshot",
                        "unit": "telaah",
                        "title": "Lima Pasal dengan Konsentrasi Telaah Tertinggi",
                        "alt_text": (
                            "Grafik kolom lima pasal terpadat: "
                            + ", ".join(f"{p['pasal']} ({p['jumlah']} telaah)" for p in pasal_list)
                            + "."
                        ),
                        "data_points": [{"label": p["pasal"], "value": p["jumlah"]} for p in pasal_list],
                        "key_takeaway": f"Lima pasal teratas menghimpun {top5_total} telaah yang dipimpin oleh Pasal 12 dan Pasal 27.",
                    },
                },
                {
                    "slot_id": "slot_3_context_panel",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_strict,
                    "payload": {
                        "heading": "Peta Klaster Materi Muatan",
                        "accent": "blue",
                        "bullets": [
                            f"1. Urusan dan Kelautan ({pasal_list[0]['jumlah'] + pasal_list[1]['jumlah'] + pasal_list[3]['jumlah']} butir): Pasal 12, Pasal 27, Pasal 14",
                            f"2. Produk Hukum Daerah ({pasal_list[2]['jumlah']} butir): Pasal 251 — Peraturan Daerah",
                            f"3. Keuangan Daerah ({pasal_list[4]['jumlah']} butir): Pasal 279 — Transfer dan Pendanaan",
                        ],
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Konsentrasi usulan pasal tertinggi berada pada Pasal 12 ({pasal_list[0]['jumlah']} butir) dan Pasal 27 ({pasal_list[1]['jumlah']} butir).",
                "source_citation": cit_strict,
            },
        },
        # Slide 7: Bedah Yuridis Pasal 12, 27, 251
        {
            "slide_number": 7,
            "template_id": "tpl_grid_three_pillars_v2",
            "accent_color": PALETTE["teal"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": "Pokok Permasalahan Yuridis (1/2): Pasal 12, Pasal 27, dan Pasal 251",
                        "subtitle": "Identifikasi isu hukum utama dan instansi pengusul pada tiga pasal terpadat.",
                    },
                },
                *[
                    {
                        "slot_id": f"slot_{idx + 2}_pillar_{idx + 1}",
                        "component_type": "narrative_block",
                        "provenance": "factual",
                        "source_citation": cit_strict,
                        "payload": {
                            "badge": f"{p_item['pasal']}  •  {p_item['jumlah']} Butir",
                            "heading": p_item["judul_isu"],
                            "accent": ["blue", "teal", "orange"][idx],
                            "bullets": [p_item["pokok_yuridis"]],
                            "footer_text": "Pengusul: " + "; ".join(f"{x['nama']} ({x['n']})" for x in p_item["pengusul"][:2]),
                        },
                    }
                    for idx, p_item in enumerate(pasal_list[:3])
                ],
            ],
            "speaker_notes": {
                "text": "Pasal 12 menyoroti pembaruan nomenklatur urusan, Pasal 27 menyoroti kewenangan laut 0-12 mil, dan Pasal 251 menyoroti pengawasan Peraturan Daerah.",
                "source_citation": cit_strict,
            },
        },
        # Slide 8: Bedah Yuridis Pasal 14 & 279
        {
            "slide_number": 8,
            "template_id": "tpl_two_column_deep_dive_v2",
            "accent_color": PALETTE["violet"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": "Pokok Permasalahan Yuridis (2/2): Pasal 14 dan Pasal 279",
                        "subtitle": "Pembagian kewenangan energi dan sumber daya mineral serta konsistensi prinsip pendanaan desentralisasi.",
                    },
                },
                *[
                    {
                        "slot_id": "slot_2_left_card" if idx == 0 else "slot_3_right_card",
                        "component_type": "narrative_block",
                        "provenance": "factual",
                        "source_citation": cit_strict,
                        "payload": {
                            "badge": f"{p_item['pasal']}  •  {p_item['jumlah']} Butir Telaah",
                            "heading": p_item["judul_isu"],
                            "accent": "violet" if idx == 0 else "emerald",
                            "bullets": [p_item["pokok_yuridis"]],
                            "footer_text": "Pengusul utama: " + "; ".join(f"{x['nama']} ({x['n']})" for x in p_item["pengusul"][:3]),
                        },
                    }
                    for idx, p_item in enumerate(pasal_list[3:5])
                ],
            ],
            "speaker_notes": {
                "text": "Pasal 14 membahas batas kewenangan pengelolaan energi dan bagi hasil, sedangkan Pasal 279 menegaskan prinsip pendanaan pelaksanaan urusan.",
                "source_citation": cit_strict,
            },
        },
        # Slide 9: Harmonisasi Pembagian Urusan Konkuren
        {
            "slide_number": 9,
            "template_id": "tpl_hybrid_anchor_chart_panel_v2",
            "accent_color": PALETTE["blue"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Harmonisasi Urusan Konkuren: {harm['n_bidang']} Bidang dan {harm['n_usulan']} Usulan Lampiran",
                        "subtitle": f"{harm['n_resmi']} bidang kanonik, {harm['n_bidang_baru']} bidang baru ({harm['n_usulan_bidang_baru']} usulan), serta {harm['n_lintas_bidang']} usulan lintas bidang.",
                    },
                },
                {
                    "slot_id": "slot_2_chart",
                    "component_type": "chart_dataset",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "payload": {
                        "chart_type": "bar",
                        "value_semantics": "snapshot",
                        "unit": "usulan",
                        "title": "Sepuluh Bidang Urusan Terpadat",
                        "alt_text": (
                            "Grafik batang horizontal 10 bidang urusan terpadat, dipimpin oleh "
                            + ", ".join(f"{b['label']} ({b['n']} usulan)" for b in harm["top10_bidang"][:3])
                            + "."
                        ),
                        "data_points": [
                            {"label": b["label"], "value": b["n"]} for b in reversed(harm["top10_bidang"])
                        ],
                        "key_takeaway": f"Terdapat {harm['n_usulan']} usulan lampiran yang tersebar pada {harm['n_bidang']} bidang urusan.",
                    },
                },
                {
                    "slot_id": "slot_3_context_panel",
                    "component_type": "narrative_block",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "payload": {
                        "heading": f"Sorotan {harm['n_bidang_baru']} Bidang Baru",
                        "accent": "orange",
                        "bullets": [
                            f"{b['label']}: {b['n']} usulan" for b in harm["bidang_baru"]
                        ] + [f"Lintas Bidang: {harm['n_lintas_bidang']} usulan"],
                    },
                },
            ],
            "speaker_notes": {
                "text": f"Selain {harm['n_resmi']} bidang urusan kanonik, muncul {harm['n_bidang_baru']} usulan bidang baru dengan total {harm['n_usulan_bidang_baru']} usulan.",
                "source_citation": cit_peta,
            },
        },
        # Slide 10: Matriks Rekapitulasi Bidang Urusan
        {
            "slide_number": 10,
            "template_id": "tpl_grid_table_A_v2",
            "accent_color": PALETTE["teal"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": "Matriks Lampiran: Bidang Terpadat dan Tiga Usulan Bidang Baru",
                        "subtitle": f"Rekapitulasi dari {harm['n_bidang']} bidang ({harm['n_usulan']} usulan) yang menyorot empat volume tertinggi dan tiga bidang baru.",
                    },
                },
                {
                    "slot_id": "slot_2_table",
                    "component_type": "comparison_table",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "payload": {
                        "headers": ["Bidang Urusan Konkuren", "Volume Usulan", "Status Nomenklatur"],
                        "rows": [
                            [
                                b["label"],
                                str(b["n"]),
                                "Bidang Baru" if not b["resmi"] else "Kanonik (Volume Tertinggi)",
                            ]
                            for b in (harm["top10_bidang"][:4] + harm["bidang_baru"])
                        ],
                        "col_widths_pt": [454, 160, 250],
                    },
                },
            ],
            "speaker_notes": {
                "text": "Matriks ini menyandingkan empat bidang kanonik bervolume tertinggi dengan tiga usulan nomenklatur bidang baru.",
                "source_citation": cit_peta,
            },
        },
        # Slide 11: Usulan Sub-Urusan Baru (1/2) -> memakai tpl_grid_table_B_v2 agar bebas E_TEMPLATE_REPEAT
        {
            "slide_number": 11,
            "template_id": "tpl_grid_table_B_v2",
            "accent_color": PALETTE["violet"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Usulan Sub-Urusan Baru: {sub_u['total_usulan']} Usulan (1/2)",
                        "subtitle": "Sepuluh usulan baru di luar Lampiran Undang-Undang; empat penambahan eksisting.",
                    },
                },
                {
                    "slot_id": "slot_2_table",
                    "component_type": "comparison_table",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "verification_ids": [ver_map["c_sub_sum"]],
                    "payload": {
                        "headers": ["Usulan Sub-Urusan", "Bidang Urusan Induk", "Kategori Usulan"],
                        "rows": [
                            [
                                item["label"],
                                item["bidang"],
                                "Sub-Urusan Baru" if item["jenis"] == "baru" else "Penambahan Eksisting",
                            ]
                            for item in sub_u["items"][:7]
                        ],
                        "col_widths_pt": [414, 240, 210],
                    },
                },
            ],
            "speaker_notes": {
                "text": "Bagian pertama menampilkan tujuh usulan sub-urusan baru murni yang belum tercantum dalam Lampiran UU 23/2014.",
                "source_citation": cit_peta,
            },
        },
        # Slide 12: Usulan Sub-Urusan Baru (2/2) -> kembali ke tpl_grid_table_A_v2
        {
            "slide_number": 12,
            "template_id": "tpl_grid_table_A_v2",
            "accent_color": PALETTE["violet"],
            "slots_data": [
                {
                    "slot_id": "slot_1_slide_title",
                    "component_type": "slide_title",
                    "payload": {
                        "text": f"Usulan Sub-Urusan Baru: {sub_u['total_usulan']} Usulan (2/2)",
                        "subtitle": "Tiga sisa usulan baru serta empat penambahan pada sub-urusan yang sudah ada.",
                    },
                },
                {
                    "slot_id": "slot_2_table",
                    "component_type": "comparison_table",
                    "provenance": "factual",
                    "source_citation": cit_peta,
                    "verification_ids": [ver_map["c_sub_sum"]],
                    "payload": {
                        "headers": ["Usulan Sub-Urusan", "Bidang Urusan Induk", "Kategori Usulan"],
                        "rows": [
                            [
                                item["label"],
                                item["bidang"],
                                "Sub-Urusan Baru" if item["jenis"] == "baru" else "Penambahan Eksisting",
                            ]
                            for item in sub_u["items"][7:14]
                        ],
                        "col_widths_pt": [414, 240, 210],
                    },
                },
            ],
            "speaker_notes": {
                "text": "Bagian kedua menampilkan tiga sisa usulan sub-urusan baru serta empat usulan penambahan pada sub-urusan eksisting.",
                "source_citation": cit_peta,
            },
        },
    ]

    return compile_deck_outline(
        topic=meta["judul"],
        target_audience="pimpinan",
        mode="final",
        slides=slides_input,
        language="id",
        audit_store=store,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paparan 12 slide Evaluasi UU 23/2014 (Bahasa Baku).")
    parser.add_argument("--input", type=Path, default=DEFAULT_STATUS_JSON, help="Path ke dashboard_status.json")
    parser.add_argument("--presentasi", type=Path, default=DEFAULT_STRICT_PRESENTASI, help="Path ke strict-presentasi.jsonl")
    parser.add_argument("--master", type=Path, default=DEFAULT_MASTER_JSONL, help="Path ke sarmak_master_atomik.jsonl")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="Master Template .pptx")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Direktori keluaran di dalam storage/")
    parser.add_argument("--dry-run", action="store_true", help="Hanya tulis payload JSON dan berkas perintah tanpa memanggil deckcraft-cli")
    args = parser.parse_args()

    status = json.loads(args.input.read_text(encoding="utf-8"))
    peta = load_peta_payload()
    with args.presentasi.open(encoding="utf-8") as f:
        presentasi_rows = [json.loads(line) for line in f if line.strip()]
    with args.master.open(encoding="utf-8") as f:
        master_by_id = {
            r["id_usulan"]: r
            for r in (json.loads(line) for line in f if line.strip())
            if r.get("id_usulan")
        }

    payload = build_payload(status, peta, presentasi_rows, master_by_id)
    commands = build_commands(payload)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    audit_file = args.out_dir / "audit_verifications.json"
    audit_store = SessionAuditStore(persist_path=audit_file)
    outline_v2 = build_v2_outline(payload, audit_store=audit_store)
    if not outline_v2.get("ok"):
        raise RuntimeError(f"Kompilasi Outline v2.1 gagal: {outline_v2.get('errors')}")

    payload_file = args.out_dir / "paparan_payload.json"
    outline_v2_file = args.out_dir / "paparan_outline_v2.json"
    script_v2_file = args.out_dir / "naskah_paparan_v2.md"
    cmd_file = args.out_dir / "paparan_uu23_commands.txt"

    payload_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    outline_v2_file.write_text(json.dumps(outline_v2, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    script_v2_file.write_text(compile_speaker_script_markdown(outline_v2), encoding="utf-8")
    cmd_file.write_text("\n".join(commands) + "\n", encoding="utf-8")
    print(f"Wrote payload    : {payload_file}")
    print(f"Wrote outline v2 : {outline_v2_file}")
    print(f"Wrote script v2  : {script_v2_file}")
    print(f"Wrote commands   : {cmd_file} ({len(commands)} lines)")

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
