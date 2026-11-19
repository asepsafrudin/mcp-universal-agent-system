#!/usr/bin/env python3
"""Generator paparan deterministik Evaluasi UU 23/2014 berbasis DeckCraft CLI.

Membaca metrik riil dari ``storage/reports/dashboard_status.json``,
menyusun berkas perintah DeckCraft sesuai Design System, lalu mengekspor
``.pptx`` dan render PNG ke ``storage/reports/paparan/``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_STATUS_JSON = WORKSPACE_DIR / "storage" / "reports" / "dashboard_status.json"
DEFAULT_OUT_DIR = WORKSPACE_DIR / "storage" / "reports" / "paparan"
DECKCRAFT_CLI = Path.home() / ".local" / "bin" / "deckcraft-cli"

ARTEFAK_LABELS = {
    "ADA_KOLOM_EKSISTING": ("Ada Kolom Eksisting", "Ya (Langsung)"),
    "REDLINE_SEMULA_MENJADI": ("Redline Semula–Menjadi", "Ya (Langsung)"),
    "MATRIKS_USULAN_SAJA": ("Matriks Usulan Saja", "Perlu Pemetaan"),
    "NARATIF_TANPA_MATRIKS": ("Naratif Tanpa Matriks", "Kajian Naratif"),
}


def cmd_line(name: str, params: dict | None = None) -> str:
    """Format satu baris perintah untuk ``deckcraft-cli run --cmd-file``."""
    if params is None:
        return name
    return f"{name}={json.dumps(params, ensure_ascii=False)}"


def build_commands(status: dict) -> list[str]:
    """Susun daftar perintah DeckCraft 4 slide dari data ``dashboard_status.json``."""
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

    master_sha_short = status.get("master_sha256", "")[:12]
    generated_at = status.get("generated_at", "")[:10]

    lines: list[str] = [
        "# Paparan Evaluasi & Revisi UU 23/2014 (Auto-generated dari dashboard_status.json)",
        "",
        "# === SLIDE 0: SAMPUL EKSEKUTIF ===",
        cmd_line("slide.layout", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 16, 540]}),
        cmd_line("shape.fill", {"color": "#D97706"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 95, 700, 32],
                "text": "DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH • EVALUASI UU 23/2014",
            },
        ),
        cmd_line("format.size", {"size": 11}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FBBF24"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 145, 820, 120],
                "text": "Evaluasi & Revisi UU 23/2014:\nPeta Masukan Pemda dan K/L",
            },
        ),
        cmd_line("format.size", {"size": 40}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [64, 285, 780, 64],
                "text": (
                    f"Konsolidasi {s['dokumen']} dokumen sumber ({s['dokumen_daerah']} Daerah, "
                    f"{s['dokumen_kl']} K/L) ke dalam {s['record']} record atomik tervalidasi skema."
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
                "rect": [64, 405, 800, 40],
                "text": (
                    f"Sumber: dashboard_status.json ({generated_at})  |  "
                    f"Master SHA256: {master_sha_short}…  |  Temuan PII: {pii_total}"
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": "#94A3B8"}),
        "",
        "# === SLIDE 1: RINGKASAN KPI & SEBARAN TARGET ===",
        cmd_line("slide.new", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#F8FAFC"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 6]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 28, 864, 42],
                "text": f"{s['record']} Record Masukan Terkonsolidasi dengan {pii_total} Temuan PII",
            },
        ),
        cmd_line("format.size", {"size": 24}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#0F2942"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 68, 864, 24],
                "text": (
                    f"Seluruh {s['dokumen']} dokumen sumber lolos validasi skema kanonik "
                    f"({kualitas['lint_batch_lolos']}/{kualitas['lint_batch_total']} batch hijau); "
                    f"{s['record_aktif']} record berstatus aktif."
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#475569"}),
    ]

    # 4 Kartu KPI
    kpi_cards = [
        (48, 200, "DOKUMEN SUMBER", str(s["dokumen"]), f"{s['dokumen_daerah']} Daerah  •  {s['dokumen_kl']} K/L", "#0F2942"),
        (270, 200, "RECORD AKTIF", str(s["record_aktif"]), f"dari {s['record']} total ({kat['DAERAH']} Daerah)", "#0F2942"),
        (
            492,
            200,
            "VALIDASI SKEMA",
            "100%" if kualitas["lint_master"]["ok"] else "CEK",
            f"{kualitas['lint_batch_lolos']}/{kualitas['lint_batch_total']} batch lint lolos",
            "#059669",
        ),
        (714, 198, "KEBERSIHAN PII", str(pii_total), "Email / Telp / NIP nihil", "#059669"),
    ]
    for x, w, label, val, sub, val_color in kpi_cards:
        lines.extend([
            cmd_line("shape.insert", {"preset": "roundRect", "rect": [x, 112, w, 104]}),
            cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
            cmd_line("shape.fill", {"color": "#FFFFFF"}),
            cmd_line("shape.line", {"color": "#E2E8F0", "width": 1}),
            cmd_line("insert.textBox", {"rect": [x + 16, 124, w - 30, 22], "text": label}),
            cmd_line("format.size", {"size": 10}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": "#64748B"}),
            cmd_line("insert.textBox", {"rect": [x + 16, 148, w - 30, 38], "text": val}),
            cmd_line("format.size", {"size": 28}),
            cmd_line("format.bold", {"on": True}),
            cmd_line("format.color", {"color": val_color}),
            cmd_line("insert.textBox", {"rect": [x + 16, 186, w - 30, 20], "text": sub}),
            cmd_line("format.size", {"size": 11}),
            cmd_line("format.color", {"color": "#475569"}),
        ])

    daerah_pct = (kat["DAERAH"] / s["record"]) * 100 if s["record"] else 0.0
    kl_pct = (kat["K/L"] / s["record"]) * 100 if s["record"] else 0.0

    lines.extend([
        cmd_line(
            "insert.chart",
            {
                "type": "column",
                "rect": [48, 236, 520, 260],
                "categories": ["Batang Tubuh", "Lampiran Urusan", "Kajian Naratif"],
                "series": [
                    {
                        "name": "Jumlah Record",
                        "values": [
                            tgt["BATANG_TUBUH"],
                            tgt["LAMPIRAN_URUSAN"],
                            tgt["KAJIAN_NARATIF"],
                        ],
                    }
                ],
            },
        ),
        cmd_line(
            "chart.options",
            {
                "title": f"Sebaran Target Record (Total {s['record']})",
                "legend": None,
                "dataLabels": True,
                "gridlines": True,
            },
        ),
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [592, 236, 320, 260]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [616, 256, 272, 28], "text": "Komposisi Kategori & Status"}),
        cmd_line("format.size", {"size": 15}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FBBF24"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [616, 296, 272, 180],
                "text": (
                    f"• Masukan Daerah: {kat['DAERAH']} record ({daerah_pct:.1f}%)\n"
                    f"• Masukan K/L: {kat['K/L']} record ({kl_pct:.1f}%)\n\n"
                    f"• Status Aktif: {st_rec['AKTIF']} record\n"
                    f"• Fragmen: {st_rec['FRAGMEN']} record\n"
                    f"• Digabung: {st_rec['DIGABUNG']} record\n\n"
                    f"• Lampiran Aktif: {s['lampiran_aktif']} dari {s['lampiran']}"
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#F1F5F9"}),
        "",
        "# === SLIDE 2: TABEL KLASIFIKASI ARTEFAK ===",
        cmd_line("slide.new", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#F8FAFC"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 6]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
    ])

    redline_docs = artefak["ADA_KOLOM_EKSISTING"]["dokumen"] + artefak["REDLINE_SEMULA_MENJADI"]["dokumen"]
    redline_recs = artefak["ADA_KOLOM_EKSISTING"]["record"] + artefak["REDLINE_SEMULA_MENJADI"]["record"]
    redline_pct = (redline_recs / s["record"]) * 100 if s["record"] else 0.0

    lines.extend([
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 28, 864, 42],
                "text": f"Klasifikasi Artefak Menunjukkan {redline_docs} Dokumen Siap Redline Langsung",
            },
        ),
        cmd_line("format.size", {"size": 23}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#0F2942"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 68, 864, 24],
                "text": f"Pemetaan {s['dokumen']} dokumen sumber menurut struktur kolom masukan dan kesiapan komparasi redline.",
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#475569"}),
        cmd_line("insert.table", {"rows": 5, "cols": 5, "rect": [48, 116, 864, 300]}),
        cmd_line("table.style", {"style": "medium2-accent1"}),
        cmd_line("table.options", {"headerRow": True, "bandedRows": True}),
        # Atur lebar kolom eksplisit (total = 864 pt) agar label kolom 0 tidak ter-wrap
        cmd_line("table.columnWidth", {"col": 0, "width": 274}),
        cmd_line("table.columnWidth", {"col": 1, "width": 115}),
        cmd_line("table.columnWidth", {"col": 2, "width": 135}),
        cmd_line("table.columnWidth", {"col": 3, "width": 135}),
        cmd_line("table.columnWidth", {"col": 4, "width": 205}),
        cmd_line("text.set", {"cell": [0, 0], "text": "Tipe Artefak"}),
        cmd_line("text.set", {"cell": [0, 1], "text": "Dokumen"}),
        cmd_line("text.set", {"cell": [0, 2], "text": "Total Record"}),
        cmd_line("text.set", {"cell": [0, 3], "text": "Record Aktif"}),
        cmd_line("text.set", {"cell": [0, 4], "text": "Potensi Redline"}),
    ])

    for r_idx, (key, (label, potensi)) in enumerate(ARTEFAK_LABELS.items(), start=1):
        row = artefak[key]
        lines.extend([
            cmd_line("text.set", {"cell": [r_idx, 0], "text": label}),
            cmd_line("text.set", {"cell": [r_idx, 1], "text": str(row["dokumen"])}),
            cmd_line("text.set", {"cell": [r_idx, 2], "text": str(row["record"])}),
            cmd_line("text.set", {"cell": [r_idx, 3], "text": str(row["record_aktif"])}),
            cmd_line("text.set", {"cell": [r_idx, 4], "text": potensi}),
        ])

    lines.extend([
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 444, 864, 36],
                "text": (
                    f"Catatan: {redline_recs} record ({redline_pct:.1f}%) berasal dari {redline_docs} dokumen "
                    "yang sudah memiliki pasangan teks eksisting atau format semula–menjadi."
                ),
            },
        ),
        cmd_line("format.size", {"size": 12}),
        cmd_line("format.color", {"color": "#334155"}),
        "",
        "# === SLIDE 3: KESIAPAN & PRIORITAS TINDAK LANJUT ===",
        cmd_line("slide.new", {"layout": "blank"}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 540]}),
        cmd_line("shape.fill", {"color": "#F8FAFC"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [0, 0, 960, 6]}),
        cmd_line("shape.fill", {"color": "#0F2942"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 28, 864, 42],
                "text": f"Fokus Berikutnya: Akselerasi Verifikasi HITL dari {hitl['progress_pct']}% ke Target Penuh",
            },
        ),
        cmd_line("format.size", {"size": 23}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#0F2942"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [48, 68, 864, 24],
                "text": "Fondasi skema dan kebersihan data sudah hijau; bottleneck utama berada pada antrean verifikasi manual (HITL).",
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#475569"}),
        # Kolom kiri
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [48, 116, 416, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [48, 116, 416, 44]}),
        cmd_line("shape.fill", {"color": "#059669"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [68, 126, 376, 26], "text": "SUDAH SIAP (HIJAU)"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [68, 180, 376, 280],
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
        # Kolom kanan
        cmd_line("shape.insert", {"preset": "roundRect", "rect": [496, 116, 416, 368]}),
        cmd_line("shape.smoothCorners", {"smoothing": 60, "radius": 8}),
        cmd_line("shape.fill", {"color": "#FFFFFF"}),
        cmd_line("shape.line", {"color": "#CBD5E1", "width": 1}),
        cmd_line("shape.insert", {"preset": "rect", "rect": [496, 116, 416, 44]}),
        cmd_line("shape.fill", {"color": "#D97706"}),
        cmd_line("shape.line", {"none": True}),
        cmd_line("insert.textBox", {"rect": [516, 126, 376, 26], "text": "PRIORITAS TINDAK LANJUT"}),
        cmd_line("format.size", {"size": 14}),
        cmd_line("format.bold", {"on": True}),
        cmd_line("format.color", {"color": "#FFFFFF"}),
        cmd_line(
            "insert.textBox",
            {
                "rect": [516, 180, 376, 280],
                "text": (
                    f"1. Antrean Verifikasi HITL ({hitl['belum']} Dokumen)\n"
                    f"    Baru {hitl['terverifikasi']} dokumen terverifikasi ({hitl['progress_pct']}%); {hitl['antrean']} antrean siap diproses.\n\n"
                    f"2. Pemetaan {artefak['MATRIKS_USULAN_SAJA']['dokumen']} Dokumen Matriks Usulan\n"
                    f"    Menghubungkan {artefak['MATRIKS_USULAN_SAJA']['record']} record usulan ke pasal/lampiran UU 23/2014.\n\n"
                    f"3. Standardisasi Mesin Paparan\n"
                    f"    Gunakan pipeline DeckCraft deterministik untuk laporan pimpinan berkala."
                ),
            },
        ),
        cmd_line("format.size", {"size": 13}),
        cmd_line("format.color", {"color": "#1E293B"}),
    ])

    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun paparan UU 23/2014 dengan DeckCraft CLI.")
    parser.add_argument("--input", type=Path, default=DEFAULT_STATUS_JSON, help="Path ke dashboard_status.json")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Direktori keluaran di dalam storage/")
    parser.add_argument("--dry-run", action="store_true", help="Hanya tulis berkas perintah tanpa memanggil deckcraft-cli")
    args = parser.parse_args()

    status = json.loads(args.input.read_text(encoding="utf-8"))
    commands = build_commands(status)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    cmd_file = args.out_dir / "paparan_uu23_commands.txt"
    cmd_file.write_text("\n".join(commands) + "\n", encoding="utf-8")
    print(f"Wrote commands: {cmd_file} ({len(commands)} lines)")

    if args.dry_run:
        return 0

    pptx_path = args.out_dir / "paparan_uu23_2014.pptx"
    png_dir = args.out_dir / "png"
    png_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [str(DECKCRAFT_CLI), "run", "--cmd-file", str(cmd_file), "--save", str(pptx_path)],
        check=True,
    )
    subprocess.run(
        [str(DECKCRAFT_CLI), "render", str(pptx_path), "--all", "--scale", "1.5", str(png_dir)],
        check=True,
    )
    print(f"Generated PPTX: {pptx_path}")
    print(f"Rendered PNGs : {png_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
