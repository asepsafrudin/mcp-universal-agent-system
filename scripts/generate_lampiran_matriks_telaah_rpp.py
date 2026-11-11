#!/usr/bin/env python3
"""
Generator Lampiran Matriks Telaahan Yuridis Pasal demi Pasal (Alternatif 2)
Lampiran Nota Dinas Analis Hukum Ahli Madya / PJ Substansi PUU ke Sesditjen Bangda
Nomor: 100.4.4.1/        /PUU Tanggal 9 November 2026.

Format: Landscape A4, 6 Kolom, CantSplit, Repeating Header, Font Arial.
"""

import os
import shutil
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

OUTPUT_DOCX = "/home/aseps/MCP/storage/naskah_dinas_output/Lampiran_Matriks_Telaah_Yuridis_RPP_Dalev_2026.docx"
WIN_ONEDRIVE_DIR = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/PAK PP dalev"

def set_cell_margins(cell, top=60, bottom=60, left=80, right=80):
    tcPr = cell._element.get_or_add_tcPr()
    for m in tcPr.xpath('w:tcMar'):
        tcPr.remove(m)
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    for shd in tcPr.xpath('w:shd'):
        tcPr.remove(shd)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_table_borders(table, color="A0A0A0", sz="4", val="single"):
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        for b in tblPr[0].xpath('w:tblBorders'):
            tblPr[0].remove(b)
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)

def make_row_header_and_cant_split(row):
    trPr = row._element.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

def make_row_cant_split(row):
    trPr = row._element.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

def format_run(run, font_name="Arial", size_pt=9.5, bold=False, italic=False):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)

def generate_matrix_document():
    print("Membangun Dokumen Lampiran Matriks Telaahan Yuridis (Landscape A4)...")
    doc = docx.Document()

    # Section Setup: Landscape A4
    sec = doc.sections[0]
    sec.page_width = Inches(11.69)  # 29.7 cm
    sec.page_height = Inches(8.27)  # 21.0 cm
    sec.top_margin = Inches(2.0 / 2.54)
    sec.bottom_margin = Inches(1.5 / 2.54)
    sec.left_margin = Inches(2.0 / 2.54)
    sec.right_margin = Inches(1.5 / 2.54)

    # Header Lampiran
    p_h1 = doc.add_paragraph()
    p_h1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_h1.paragraph_format.space_before = Pt(0)
    p_h1.paragraph_format.space_after = Pt(2)
    p_h1.paragraph_format.line_spacing = 1.05
    r_h1 = p_h1.add_run("LAMPIRAN NOTA DINAS")
    format_run(r_h1, "Arial", 9.5, bold=True)

    header_lines = [
        "Nomor\t: 100.4.4.1/        /PUU",
        "Tanggal\t: 9 November 2026",
        "Perihal\t: Telaahan Yuridis Pasal demi Pasal Berita Acara Selesai PAK RPP Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan"
    ]
    for hl in header_lines:
        p_hl = doc.add_paragraph()
        p_hl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_hl.paragraph_format.space_before = Pt(0)
        p_hl.paragraph_format.space_after = Pt(1)
        p_hl.paragraph_format.line_spacing = 1.0
        r_hl = p_hl.add_run(hl)
        format_run(r_hl, "Arial", 9.0)

    # Judul Matriks
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(12)
    p_title.paragraph_format.line_spacing = 1.15
    r_title = p_title.add_run(
        "MATRIKS TELAAHAN YURIDIS PASAL DEMI PASAL\n"
        "RANCANGAN PERATURAN PEMERINTAH TENTANG TATA CARA PENGENDALIAN DAN EVALUASI PELAKSANAAN RENCANA PEMBANGUNAN\n"
        "(PERUBAHAN ATAS PERATURAN PEMERINTAH NOMOR 39 TAHUN 2006)"
    )
    format_run(r_title, "Arial", 11.0, bold=True)

    # DATA MATRIKS TELAAH (6 KOLOM)
    # Col 0: No (28 pt)
    # Col 1: Bab & Pasal (110 pt)
    # Col 2: Materi Muatan Norma (170 pt)
    # Col 3: Rujukan Regulasi Terkait (130 pt)
    # Col 4: Telaahan Yuridis Tim PUU (175 pt)
    # Col 5: Catatan Pendamping Harmonisasi (155 pt)
    col_widths = [Pt(28.0), Pt(105.0), Pt(165.0), Pt(125.0), Pt(180.0), Pt(165.0)]

    matrix_data = [
        (
            "1.",
            "BAB I\nKetentuan Umum\n\nPasal 1 angka 6, 7, 8, 10, 14, 15",
            "Mendefinisikan batasan pengertian dokumen rencana pembangunan nasional (RPJP, RPJM, RKP), rencana pembangunan daerah (RPJPD, RPJMD, RKPD, Renstra, dan Renja), serta batasan Intervensi dan Pemerintah Daerah.",
            "• UU No. 23/2014 tentang Pemerintahan Daerah;\n• UU No. 25/2004 tentang SPPN;\n• UU No. 59/2024 tentang RPJPN 2025–2045;\n• Permendagri No. 86/2017.",
            "Definisi dokumen rencana daerah telah konsisten dengan nomenklatur UU No. 23/2014. Namun perlu dipastikan bahwa istilah 'Intervensi' tidak mempersempit fleksibilitas Pemda dalam mengalokasikan program berbasis kearifan lokal dan prioritas daerah otonom.",
            "DISETUJUI DENGAN CATATAN:\nMempertahankan keselarasan definisi dokumen daerah, serta menegaskan bahwa pengendalian terhadap dokumen daerah tetap dalam koridor pembinaan dan pengawasan Kementerian Dalam Negeri."
        ),
        (
            "2.",
            "BAB II\nPengendalian Pelaksanaan Rencana\n\nPasal 8 ayat (1) & (2)",
            "Menetapkan bahwa Kepala Daerah melakukan pemantauan pelaksanaan RKPD Provinsi dan RKPD Kabupaten/Kota sesuai dengan ketentuan peraturan perundang-undangan.",
            "• Pasal 7, 8, 11, 12, dan 373 UU No. 23/2014;\n• PP No. 8/2008 tentang Tahapan, Tata Cara Penyusunan, Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan Daerah.",
            "Norma ini secara tepat mengakui otonomi daerah bahwa wewenang pemantauan RKPD berada pada Kepala Daerah, bukan ditarik sepihak ke kementerian teknis. Hal ini sesuai dengan prinsip desentralisasi urusan pemerintahan.",
            "DISETUJUI PENUH:\nPasal ini menjadi benteng yuridis bahwa kendali teknis perencanaan daerah tetap melekat pada Pemerintah Daerah di bawah pembinaan Menteri Dalam Negeri."
        ),
        (
            "3.",
            "BAB II\nPengendalian Pelaksanaan Rencana\n\nPasal 11 ayat (1) s.d. (6)",
            "Menteri Perencanaan menyelenggarakan Forum Pengendalian melibatkan K/L dan Daerah guna mengendalikan pelaksanaan RKP dan RPJM Nasional. Menghasilkan rencana tindak lanjut memuat: tindakan korektif, penanggung jawab, dan tenggat penyelesaian.",
            "• UU No. 23/2014 (Pasal 259 - Penyelarasan Pembangunan Nasional);\n• Perpres No. 39/2023 (MRPN);\n• PP No. 39/2006.",
            "Forum ini strategis untuk mengatasi sumbatan lintas sektor dan menyinergikan target pusat-daerah. Namun perlu dipastikan forum ini tidak menjadi instrumen koersif yang menabrak kewenangan otonomi daerah atas APBD.",
            "DISETUJUI DENGAN PENEGASAN:\n1. Ditjen Bina Bangda Kemendagri wajib duduk sebagai unsur pimpinan forum bersama Bappenas untuk urusan daerah;\n2. Tindakan korektif harus memperhitungkan kemampuan fiskal APBD masing-masing daerah."
        ),
        (
            "4.",
            "BAB III\nEvaluasi Pelaksanaan Rencana\n\nPasal 14 & Pasal 16",
            "Evaluasi pelaksanaan rencana pembangunan daerah yang mendukung sasaran pembangunan nasional dilakukan oleh Kepala Daerah dan dilaporkan secara berkala. Kementerian PPN/Bappenas melakukan evaluasi makro kinerja nasional.",
            "• Pasal 373 & 374 UU No. 23/2014;\n• PP No. 12/2017 tentang Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Daerah.",
            "Menjaga batas pemisah (*demarcation line*) yang jelas antara evaluasi makro nasional (domain Bappenas) dengan evaluasi pembinaan urusan konkuren pemerintahan daerah (domain Kemendagri).",
            "CATATAN PENGAWALAN:\nAlur pelaporan evaluasi pembangunan daerah wajib berjenjang: Bupati/Wali Kota ke Gubernur selaku GWPP, lalu Gubernur ke Mendagri cq Dirjen Bina Bangda, dengan tembusan data makro ke Bappenas."
        ),
        (
            "5.",
            "BAB IV\nSistem Informasi Pengendalian & Evaluasi\n\nPasal 24 ayat (1) s.d. (5)",
            "Pengendalian dan evaluasi didukung Sistem Informasi yang dilaksanakan secara sistematis, mengedepankan interkoneksi, interoperabilitas data, dan tata kelola data. Sistem K/L dan Pemda wajib terinterkoneksi dan interoperabel.",
            "• Pasal 391–395 UU No. 23/2014 (SIPD);\n• Perpres No. 95/2018 tentang SPBE;\n• Perpres No. 39/2019 tentang Satu Data Indonesia;\n• Permendagri No. 70/2019.",
            "Kewajiban integrasi data harus memanfaatkan basis data Sistem Informasi Pemerintahan Daerah (SIPD Modul Dalev) yang sudah eksis di 546 Pemda guna menghindari beban entri ganda (*double-entry*). Kendala infrastruktur digital di daerah 3T harus dilindungi.",
            "USULAN KLAUSUL HARMONISASI:\n1. Menegaskan pada regulasi turunan bahwa penarikan data daerah wajib memanfaatkan modul SIPD Dalev;\n2. Menambahkan Penjelasan Pasal 24 ayat (3) terkait klausul 'protokol toleransi teknis' bagi Pemda yang terkendala konektivitas jaringan."
        ),
        (
            "6.",
            "BAB V\nInsentif dan Disinsentif\n\nPasal 25 ayat (1) s.d. (4)",
            "Pemberian insentif dan disinsentif kepada K/L dan Pemda dikoordinasikan oleh Menteri Perencanaan berdasarkan 7 kriteria penilaian: kualitas rencana, kepatuhan pelaporan, capaian sasaran nasional, tindak lanjut, dan manajemen risiko.",
            "• UU No. 23/2014;\n• UU No. 1/2022 (HKPD);\n• Perpres No. 42/2020 tentang Penghargaan dan Sanksi kepada K/L dan Pemda.",
            "Kriteria penilaian berisiko memicu penilaian sepihak jika hanya ditentukan oleh Bappenas. Kemendagri memiliki data kinerja riil urusan wajib pelayanan dasar Pemda (SPM) yang wajib dijadikan bobot utama.",
            "CATATAN KRITIS:\nPerumusan indikator, bobot penilaian, dan verifikasi kepatuhan daerah wajib dilaksanakan melalui Tim Bersama (Tripartit: Bappenas, Kemendagri, dan Kemenkeu)."
        ),
        (
            "7.",
            "BAB V\nInsentif dan Disinsentif\n\nPasal 26 ayat (1) s.d. (9)",
            "Insentif/disinsentif diberikan dalam bentuk nonfiskal (penghargaan, teguran tertulis, rencana perbaikan kinerja) dan fiskal. Penilaian disampaikan kepada Menteri Keuangan sebagai dasar pemberian insentif/disinsentif fiskal daerah.",
            "• UU No. 1/2022 (HKPD Pasal 130–135);\n• PP No. 12/2017 (Pasal 23 - Sanksi Administratif oleh Mendagri);\n• Perpres No. 42/2020.",
            "1. Teguran tertulis kepada Kepala Daerah merupakan wewenang atributif Mendagri (UU 23/2014 & PP 12/2017).\n2. Skema sanksi fiskal berpotensi memicu 'defensive policy-making' jika keterlambatan/pemotongan transfer pusat (TKD) tidak diakomodasi sebagai force majeure.",
            "USULAN KLAUSUL HARMONISASI:\n1. Teguran tertulis kepada Pemda diterbitkan oleh/melalui Menteri Dalam Negeri;\n2. Penentuan sanksi fiskal wajib memperhitungkan realisasi Transfer ke Daerah (TKD) guna mencegah disparitas fiskal daerah."
        ),
        (
            "8.",
            "BAB V\nInsentif dan Disinsentif\n\nPasal 27 ayat (1) s.d. (3)",
            "Menteri Perencanaan melakukan pembinaan penyelenggaraan pengendalian dan evaluasi pembangunan berbasis Manajemen Risiko (penguatan kelembagaan, SDM, metode, dan standar evaluasi).",
            "• Perpres No. 39/2023 tentang MRPN;\n• Permendagri No. 86/2017;\n• PP No. 60/2008 tentang SPIP.",
            "Penerapan manajemen risiko di daerah rawan menjadi formalitas administratif (*copy-paste*) karena ketimpangan SDM perencana daerah, serta berisiko tumpang tindih dengan fungsi audit Inspektorat Daerah.",
            "CATATAN PENGAWALAN:\nKemendagri berperan aktif sebagai *capacity builder* dalam penyusunan petunjuk teknis manajemen risiko perencanaan daerah agar aplikatif dan tidak membebani APIP Daerah."
        ),
        (
            "9.",
            "BAB VI & VII\nKetentuan Peralihan & Penutup\n\nPasal 28 – Pasal 30",
            "Pengendalian periode berjalan tetap berlaku sampai berakhirnya periode berkenaan. Peraturan pelaksanaan PP No. 39/2006 masih tetap berlaku sepanjang belum diganti. PP ini berlaku sejak tanggal diundangkan.",
            "• UU No. 12/2011 jo UU No. 13/2022 (Asas Ketertiban dan Kepastian Hukum);\n• PP No. 39/2006.",
            "Ketentuan peralihan ini memberikan kepastian hukum bagi Pemda yang saat ini sedang menyusun dan mengevaluasi dokumen transisi perencanaan pembangunan jangka panjang daerah (RPJPD 2025–2045) dan RPJMD teknokratik.",
            "DISETUJUI PENUH:\nMenjamin tidak adanya kekosongan hukum (*rechtsvacuum*) selama masa transisi penyusunan peraturan pelaksanaan teknis oleh kementerian terkait."
        )
    ]

    table = doc.add_table(rows=len(matrix_data) + 1, cols=6)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, color="808080", sz="4", val="single")

    # Header Row
    headers = [
        "No.",
        "Bab / Pasal Draf RPP",
        "Ringkasan Materi Muatan Norma",
        "Peraturan Perundang-undangan Terkait",
        "Telaahan Yuridis Tim PUU Ditjen Bina Bangda",
        "Catatan Kritis & Usulan Pendamping Harmonisasi"
    ]
    hdr_row = table.rows[0]
    make_row_header_and_cant_split(hdr_row)
    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        cell.width = col_widths[c_idx]
        set_cell_background(cell, "EAEAEA")
        set_cell_margins(cell, top=80, bottom=80, left=60, right=60)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h_text)
        format_run(r, "Arial", 9.5, bold=True)

    # Data Rows
    for r_idx, row_data in enumerate(matrix_data):
        row = table.rows[r_idx + 1]
        make_row_cant_split(row)
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = col_widths[c_idx]
            set_cell_margins(cell, top=60, bottom=60, left=60, right=60)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)

            if c_idx == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(val)
                format_run(r, "Arial", 9.0, bold=True)
            elif c_idx == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(val)
                format_run(r, "Arial", 9.0, bold=True)
            elif c_idx in (2, 3):
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(val)
                format_run(r, "Arial", 8.5)
            elif c_idx == 4:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                r = p.add_run(val)
                format_run(r, "Arial", 8.5)
            elif c_idx == 5:
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                # Pecah status dan isi jika ada
                if "DISETUJUI" in val or "CATATAN" in val or "USULAN" in val:
                    lines = val.split("\n", 1)
                    r_stat = p.add_run(lines[0] + "\n")
                    format_run(r_stat, "Arial", 8.5, bold=True)
                    if len(lines) > 1:
                        r_desc = p.add_run(lines[1])
                        format_run(r_desc, "Arial", 8.5)
                else:
                    r = p.add_run(val)
                    format_run(r, "Arial", 8.5)

    # Blok Tanda Tangan Penutup Lampiran
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(14)
    p_sp.paragraph_format.space_after = Pt(0)

    p_jab = doc.add_paragraph()
    p_jab.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_jab.paragraph_format.left_indent = Inches(7.5) # Posisi kanan landscape
    p_jab.paragraph_format.line_spacing = 1.0
    p_jab.paragraph_format.space_before = Pt(4)
    p_jab.paragraph_format.space_after = Pt(36)
    r_jab = p_jab.add_run("Analis Hukum Ahli Madya / Penanggung Jawab\nSubstansi Perundang-undangan,")
    format_run(r_jab, "Arial", 9.5, bold=True)

    p_nama = doc.add_paragraph()
    p_nama.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_nama.paragraph_format.left_indent = Inches(7.5)
    p_nama.paragraph_format.line_spacing = 1.0
    p_nama.paragraph_format.space_before = Pt(0)
    p_nama.paragraph_format.space_after = Pt(1)
    r_nama = p_nama.add_run("Lady Diana Handayani, MH")
    format_run(r_nama, "Arial", 9.5, bold=True)

    p_pkt = doc.add_paragraph()
    p_pkt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_pkt.paragraph_format.left_indent = Inches(7.5)
    p_pkt.paragraph_format.line_spacing = 1.0
    p_pkt.paragraph_format.space_before = Pt(0)
    p_pkt.paragraph_format.space_after = Pt(1)
    r_pkt = p_pkt.add_run("Pembina Tingkat I (IV/b)")
    format_run(r_pkt, "Arial", 9.0)

    p_nip = doc.add_paragraph()
    p_nip.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_nip.paragraph_format.left_indent = Inches(7.5)
    p_nip.paragraph_format.line_spacing = 1.0
    p_nip.paragraph_format.space_before = Pt(0)
    p_nip.paragraph_format.space_after = Pt(0)
    r_nip = p_nip.add_run("NIP 19830306 200812 2 001")
    format_run(r_nip, "Arial", 9.0)

    # Simpan Berkas
    doc.save(OUTPUT_DOCX)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(OUTPUT_DOCX, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(OUTPUT_DOCX)))
    print(f"Lampiran Matriks Telaah (Alternatif 2) berhasil dibuat:\n- {OUTPUT_DOCX}\n- {WIN_ONEDRIVE_DIR}")

if __name__ == "__main__":
    generate_matrix_document()

