#!/usr/bin/env python3
"""Ekspor ``data/<periode>.json`` menjadi berkas yang mudah dibaca manusia.

Keluaran:
1. ``.xlsx`` — sheet **Laporan** (5 kolom SIKERJA) + **Jejak** + **Tanpa Slot**.
2. ``.docx`` — tabel lanskap siap cetak (bisa dikonversi ke PDF).
3. ``.md`` — tabel Markdown untuk dibaca di editor.

Tidak menyentuh portal maupun spreadsheet daring; hanya membaca berkas lokal.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

REPO_ROOT = Path(__file__).resolve().parents[2]
WIB = timezone(timedelta(hours=7))
HEADER = [
    "Uraian Tugas",
    "Tanggal, Jam Mulai",
    "Tanggal, Jam Selesai",
    "Keterangan Pekerjaan",
    "Perbaikan Keterangan Pekerjaan",
]
BULAN = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}


def baca_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def hari_kerja_kosong(rows: list[list[str]], periode: str) -> list[str]:
    """Daftar hari kerja pada periode yang belum punya baris."""

    nama, tahun = periode.split()
    bulan = BULAN[nama.lower()]
    awal = datetime(int(tahun), bulan, 1).date()
    berikut = datetime(int(tahun) + (bulan == 12), (bulan % 12) + 1, 1).date()
    semua = [awal + timedelta(days=i) for i in range((berikut - awal).days)]
    kerja = {d.isoformat() for d in semua if d.weekday() < 5}
    terisi = {baris[1][:10] for baris in rows}
    return sorted(kerja - terisi)


def tulis_xlsx(keluaran: Path, rows: list[list[str]], jejak: dict, tanpa_slot: dict) -> None:
    """Tulis XLSX: sheet Laporan (5 kolom), Jejak, dan Tanpa Slot."""

    buku = Workbook()
    lembar = buku.active
    lembar.title = "Laporan"
    lembar.append(HEADER)
    for baris in rows:
        lembar.append(baris)

    kepala = PatternFill("solid", fgColor="1F4E78")
    for sel in lembar[1]:
        sel.font = Font(bold=True, color="FFFFFF")
        sel.fill = kepala
        sel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for indeks, ukuran in enumerate([56, 19, 19, 62, 62], start=1):
        lembar.column_dimensions[get_column_letter(indeks)].width = ukuran
    for baris in lembar.iter_rows(min_row=2):
        for sel in baris:
            sel.alignment = Alignment(vertical="top", wrap_text=True)
    lembar.freeze_panes = "A2"
    lembar.auto_filter.ref = f"A1:E{len(rows) + 1}"
    lembar.page_setup.orientation = "landscape"
    lembar.page_setup.paperSize = lembar.PAPERSIZE_A4
    lembar.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    lembar.page_setup.fitToWidth = 1
    lembar.page_setup.fitToHeight = 0
    lembar.print_title_rows = "1:1"

    jejak_sheet = buku.create_sheet("Jejak")
    jejak_sheet.append(
        ["Tanggal", "Blok", "Jam", "Opsi", "Kategori", "Asal", "Berkas", "Alasan pemetaan", "Kolom E"]
    )
    for item in jejak.get("baris_detail", []):
        jejak_sheet.append(
            [
                item["tanggal"],
                item["blok"],
                item["jam"],
                item["opsi_skp"],
                item["kategori_taksonomi"],
                item["asal"],
                item["file"],
                item["alasan_mapping"],
                item["kolom_e"],
            ]
        )
    for sel in jejak_sheet[1]:
        sel.font = Font(bold=True, color="FFFFFF")
        sel.fill = kepala
    for indeks, ukuran in enumerate([13, 8, 12, 6, 30, 10, 46, 40, 46], start=1):
        jejak_sheet.column_dimensions[get_column_letter(indeks)].width = ukuran
    jejak_sheet.freeze_panes = "A2"

    slot_sheet = buku.create_sheet("Tanpa Slot")
    slot_sheet.append(["Tanggal", "Jam dokumen", "Sumber", "Berkas", "Kegiatan"])
    for item in tanpa_slot.get("item", []):
        slot_sheet.append(
            [
                item["tanggal"],
                item.get("jam_dokumen") or "-",
                item["sumber_id"],
                item["file"],
                item["kegiatan"],
            ]
        )
    for sel in slot_sheet[1]:
        sel.font = Font(bold=True, color="FFFFFF")
        sel.fill = kepala
    for indeks, ukuran in enumerate([13, 14, 12, 46, 70], start=1):
        slot_sheet.column_dimensions[get_column_letter(indeks)].width = ukuran

    keluaran.parent.mkdir(parents=True, exist_ok=True)
    buku.save(keluaran)


def tulis_docx(
    keluaran: Path, rows: list[list[str]], tanpa_slot: dict, periode: str
) -> None:
    """Tulis DOCX lanskap: tabel 6 kolom + lampiran tanpa slot & hari kosong."""

    dokumen = Document()
    bagian = dokumen.sections[0]
    bagian.orientation = WD_ORIENT.LANDSCAPE
    bagian.page_width, bagian.page_height = Cm(29.7), Cm(21.0)
    bagian.left_margin = bagian.right_margin = Cm(1.5)
    bagian.top_margin = bagian.bottom_margin = Cm(1.5)

    judul = dokumen.add_paragraph()
    judul.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = judul.add_run(f"Laporan Kinerja Harian SIKERJA — {periode}")
    run.bold = True
    run.font.size = Pt(14)

    meta = dokumen.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(
        f"{len(rows)} baris · diekspor {datetime.now(WIB).strftime('%d-%m-%Y %H:%M WIB')} · "
        "sumber: folder mentah + SRIKANDI + keputusan pemilik data"
    ).font.size = Pt(9)

    tabel = dokumen.add_table(rows=1, cols=6)
    tabel.style = "Table Grid"
    tabel.autofit = False
    lebar_kolom = [Cm(0.9), Cm(5.8), Cm(3.3), Cm(3.3), Cm(6.7), Cm(6.7)]
    for indeks, teks in enumerate(["No", *HEADER]):
        sel = tabel.rows[0].cells[indeks]
        sel.text = ""
        sel.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        par = sel.paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = par.add_run(teks)
        run.bold = True
        run.font.size = Pt(8)
    # Header berulang pada setiap halaman cetak.
    tr_pr = tabel.rows[0]._tr.get_or_add_trPr()
    penanda = OxmlElement("w:tblHeader")
    penanda.set(qn("w:val"), "true")
    tr_pr.append(penanda)

    for nomor, baris in enumerate(rows, start=1):
        sel = tabel.add_row().cells
        for indeks, nilai in enumerate([str(nomor), *baris]):
            sel[indeks].text = ""
            sel[indeks].width = lebar_kolom[indeks]
            sel[indeks].vertical_alignment = WD_ALIGN_VERTICAL.TOP
            par = sel[indeks].paragraphs[0]
            par.paragraph_format.space_after = Pt(0)
            if indeks == 0:
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = par.add_run(nilai)
            run.font.size = Pt(7)
    for indeks, sel in enumerate(tabel.rows[0].cells):
        sel.width = lebar_kolom[indeks]

    dokumen.add_paragraph()
    dokumen.add_paragraph().add_run(
        "Lampiran A — data tanpa slot (tidak masuk laporan)"
    ).bold = True
    for item in tanpa_slot.get("item", []):
        par = dokumen.add_paragraph(style="List Bullet")
        par.add_run(
            f"{item['tanggal']} · {item.get('jam_dokumen') or '-'} · {item['sumber_id']} · "
            f"{item['kegiatan'][:110]}"
        ).font.size = Pt(8)

    kosong = hari_kerja_kosong(rows, periode)
    dokumen.add_paragraph()
    dokumen.add_paragraph().add_run("Lampiran B — hari kerja tanpa bukti").bold = True
    isi_kosong = dokumen.add_paragraph(", ".join(kosong) if kosong else "(tidak ada)")
    isi_kosong.runs[0].font.size = Pt(8)

    dokumen.add_paragraph()
    catatan = dokumen.add_paragraph()
    catatan.add_run(
        "Catatan: kolom A memakai teks kanonik dropdown; kolom E disusun dari A+D (EYD) tanpa menambah fakta. "
        "Baris bertanda 'sebagai panitia penyusun undangan' berasal dari keputusan pemilik data."
    ).font.size = Pt(7)

    keluaran.parent.mkdir(parents=True, exist_ok=True)
    dokumen.save(keluaran)


def tulis_md(
    keluaran: Path, rows: list[list[str]], jejak: dict, tanpa_slot: dict, periode: str
) -> None:
    """Tulis tabel Markdown lengkap agar bisa dibaca di editor."""

    kosong = hari_kerja_kosong(rows, periode)
    opsi = jejak.get("per_opsi", {})
    teks = [
        f"# Laporan Kinerja Harian SIKERJA — {periode}",
        "",
        f"**Baris:** {len(rows)} · **Dibuat:** {datetime.now(WIB).strftime('%Y-%m-%d %H:%M WIB')}",
        "**Opsi A:** " + " · ".join(f"opsi {k} = {v}" for k, v in sorted(opsi.items())),
        "",
        "| No | Uraian Tugas | Jam Mulai | Jam Selesai | Keterangan Pekerjaan | Perbaikan Keterangan Pekerjaan |",
        "|---:|---|---|---|---|---|",
    ]
    for nomor, baris in enumerate(rows, start=1):
        teks.append(
            f"| {nomor} | {baris[0]} | {baris[1]} | {baris[2]} | {baris[3]} | {baris[4]} |"
        )
    teks += ["", f"## Lampiran A — tanpa slot ({tanpa_slot.get('jumlah', 0)})", ""]
    for item in tanpa_slot.get("item", []):
        teks.append(
            f"- {item['tanggal']} · {item.get('jam_dokumen') or '-'} · "
            f"{item['sumber_id']} · {item['kegiatan'][:120]}"
        )
    teks += [
        "",
        "## Lampiran B — hari kerja tanpa bukti",
        "",
        ", ".join(kosong) if kosong else "(tidak ada)",
        "",
    ]
    keluaran.parent.mkdir(parents=True, exist_ok=True)
    keluaran.write_text("\n".join(teks) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ekspor data laporan SIKERJA ke XLSX/DOCX/MD")
    parser.add_argument("--data", required=True, help="Path data/<periode>.json")
    parser.add_argument("--penempatan", required=True, help="Path penempatan.json")
    parser.add_argument("--tanpa-slot", required=True, help="Path tanpa-slot.json")
    parser.add_argument("--periode", default="November 2026")
    parser.add_argument("--keluaran", required=True, help="Direktori keluaran")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    values = baca_json(Path(args.data)).get("values", [])
    rows = values[1:] if values else []
    if not rows:
        raise SystemExit("tidak ada baris untuk diekspor")
    jejak = baca_json(Path(args.penempatan))
    tanpa_slot = baca_json(Path(args.tanpa_slot))

    keluar = Path(args.keluaran)
    slug = args.periode.lower().replace(" ", "-")
    berkas_xlsx = keluar / f"laporan-sikerja-{slug}.xlsx"
    berkas_docx = keluar / f"laporan-sikerja-{slug}.docx"
    berkas_md = keluar / f"laporan-sikerja-{slug}.md"

    tulis_xlsx(berkas_xlsx, rows, jejak, tanpa_slot)
    tulis_docx(berkas_docx, rows, tanpa_slot, args.periode)
    tulis_md(berkas_md, rows, jejak, tanpa_slot, args.periode)

    print(f"Baris    : {len(rows)}")
    print(f"XLSX     : {berkas_xlsx}")
    print(f"DOCX     : {berkas_docx}")
    print(f"Markdown : {berkas_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
