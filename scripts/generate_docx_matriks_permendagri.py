#!/usr/bin/env python3
"""
Generator Matriks Indeks Resmi Peraturan Menteri Dalam Negeri (PERMENDAGRI)
Khusus Produk Hukum Inisiasi Direktorat Jenderal Bina Pembangunan Daerah
Tahun 2020 s.d. 2026 (Definitif 10 Regulasi)
Sumber: APLIKASI REKAP - DATA.csv (Ditjen Bina Bangda) & Salinan Resmi 2026.
Sesuai Golden Pattern Kemendagri Ditjen Bina Bangda.
"""
import os
import shutil
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION, WD_ORIENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

PROJECT_ROOT = "/home/aseps/MCP"
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "storage/reports")
OUTPUT_DOCX = os.path.join(OUTPUT_DIR, "Matriks_Indeks_Permendagri_2020_2026.docx")
ONEDRIVE_TARGET = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Matriks_Indeks_Permendagri_2020_2026.docx"

# Data 10 Regulasi Murni Inisiasi Ditjen Bina Bangda (2020 - 2026)
DATA_PERMENDAGRI = [
    {
        "no": 1,
        "nomor_tahun": "Permendagri No. 40 Tahun 2020",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2021",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "09 Juni 2020",
        "bnri": "Tahun 2020 No. 583",
        "status": "Berlaku Historis (Siklus RKPD 2021)",
        "direktorat": "Direktorat PEIPD\n(Subdit Wilayah 4)",
        "keterangan": "Salinan GDrive (267 hal, 2.6 MB)"
    },
    {
        "no": 2,
        "nomor_tahun": "Permendagri No. 53 Tahun 2020",
        "tentang": "Tata Kerja Penyelarasan Kerja Serta Pembinaan Kelembagaan dan Sumber Daya Manusia Tim Koordinasi Penanggulangan Kemiskinan Provinsi dan Tim Koordinasi Penanggulangan Kemiskinan Kabupaten/Kota",
        "kluster": "Penanggulangan Kemiskinan & Sosial Budaya",
        "tgl_pengesahan": "21 Juli 2020",
        "bnri": "Tahun 2020 No. 794",
        "status": "Berlaku",
        "direktorat": "Direktorat SUPD III\n(Subdit Sosial)",
        "keterangan": "Salinan GDrive (16 hal, 168 KB)"
    },
    {
        "no": 3,
        "nomor_tahun": "Permendagri No. 59 Tahun 2021",
        "tentang": "Penerapan Standar Pelayanan Minimal (Perubahan atas Permendagri No. 100 Tahun 2018)",
        "kluster": "Standar Pelayanan Minimal (SPM)",
        "tgl_pengesahan": "15 Desember 2021",
        "bnri": "Tahun 2021 No. 1400",
        "status": "Berlaku",
        "direktorat": "Sekretariat Ditjen\n(Sekretariat Ditjen / Tim SPM)",
        "keterangan": "Salinan GDrive (292 hal, 2.5 MB)"
    },
    {
        "no": 4,
        "nomor_tahun": "Permendagri No. 81 Tahun 2022",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2023",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "13 Juni 2022",
        "bnri": "Tahun 2022 No. 574",
        "status": "Berlaku Historis (Siklus RKPD 2023)",
        "direktorat": "Direktorat PEIPD",
        "keterangan": "Salinan GDrive (109 hal, 1.44 MB)"
    },
    {
        "no": 5,
        "nomor_tahun": "Permendagri No. 87 Tahun 2022",
        "tentang": "Percepatan Layanan Sanitasi Berkelanjutan di Daerah Tahun 2022-2024",
        "kluster": "Sarana & Prasarana Daerah / Sanitasi Lingkungan",
        "tgl_pengesahan": "22 November 2022",
        "bnri": "Tahun 2022 No. 1162",
        "status": "Berlaku (Target 2022–2024)",
        "direktorat": "Direktorat SUPD II",
        "keterangan": "Salinan GDrive (24 hal, 594 KB)"
    },
    {
        "no": 6,
        "nomor_tahun": "Permendagri No. 10 Tahun 2023",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2024",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "09 Agustus 2023",
        "bnri": "Tahun 2023 No. 630",
        "status": "Berlaku Historis (Siklus RKPD 2024)",
        "direktorat": "Direktorat PEIPD",
        "keterangan": "Salinan Resmi PUU 2023 (146 hal, 2.12 MB)"
    },
    {
        "no": 7,
        "nomor_tahun": "Permendagri No. 12 Tahun 2024",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2025",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "20 Agustus 2024",
        "bnri": "Tahun 2024 No. 518",
        "status": "Berlaku (Siklus RKPD 2025)",
        "direktorat": "Direktorat PEIPD",
        "keterangan": "Salinan GDrive (78 hal, 24.8 MB)"
    },
    {
        "no": 8,
        "nomor_tahun": "Permendagri No. 10 Tahun 2025",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2026",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "23 Juni 2025",
        "bnri": "Tahun 2025 No. 412",
        "status": "Berlaku (Siklus RKPD 2026)",
        "direktorat": "Direktorat PEIPD",
        "keterangan": "Salinan GDrive (133 hal, 70.8 MB)"
    },
    {
        "no": 9,
        "nomor_tahun": "Permendagri No. 14 Tahun 2026",
        "tentang": "Pedoman Penyusunan Rencana Kerja Pemerintah Daerah Tahun 2027",
        "kluster": "Perencanaan Pembangunan Daerah (RKPD)",
        "tgl_pengesahan": "11 Juni 2026",
        "bnri": "Tahun 2026 No. 395",
        "status": "Berlaku (Siklus RKPD 2027)",
        "direktorat": "Direktorat PEIPD",
        "keterangan": "Salinan GDrive (116 hal, 1.44 MB)"
    },
    {
        "no": 10,
        "nomor_tahun": "Permendagri No. 15 Tahun 2026",
        "tentang": "Penyerahan Prasarana, Sarana, dan Utilitas Umum Perumahan Kepada Pemerintah Daerah Kabupaten/Kota",
        "kluster": "Perumahan & Pemukiman (SUPD II)",
        "tgl_pengesahan": "17 Juni 2026",
        "bnri": "Tahun 2026 No. 424",
        "status": "Berlaku",
        "direktorat": "Direktorat SUPD II",
        "keterangan": "Salinan GDrive (50 hal, 678 KB)"
    }
]

def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_shading(cell, color_hex):
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shd)

def set_table_borders(table, color="D0D7DE", sz="4", val="single"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def build_docx():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    doc = docx.Document()

    # Set Orientasi Landscape A4
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11.69)
    section.page_height = Inches(8.27)
    section.top_margin = Inches(0.6)
    section.bottom_margin = Inches(0.6)
    section.left_margin = Inches(0.6)
    section.right_margin = Inches(0.6)

    # Header Dokumen
    p_lead = doc.add_paragraph()
    p_lead.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_lead = p_lead.add_run("KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA\nDIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH")
    r_lead.bold = True
    r_lead.font.name = "Bookman Old Style"
    r_lead.font.size = Pt(11)
    r_lead.font.color.rgb = RGBColor(0, 51, 102) # Navy
    p_lead.paragraph_format.space_before = Pt(0)
    p_lead.paragraph_format.space_after = Pt(2)
    p_lead.paragraph_format.line_spacing = 1.05

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p_title.add_run("MATRIKS INDEKS PERATURAN MENTERI DALAM NEGERI (PERMENDAGRI)\nINISIASI DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH\nTAHUN 2020 S.D. 2026")
    r_title.bold = True
    r_title.font.name = "Bookman Old Style"
    r_title.font.size = Pt(12.5)
    r_title.font.color.rgb = RGBColor(17, 24, 39)
    p_title.paragraph_format.space_before = Pt(2)
    p_title.paragraph_format.space_after = Pt(2)
    p_title.paragraph_format.line_spacing = 1.1

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_sub = p_sub.add_run("Sumber Data Kanonik: APLIKASI REKAP - DATA.csv (Ditjen Bina Pembangunan Daerah)\nSubstansi Peraturan Perundang-undangan (PUU) – Sekretariat Ditjen Bina Pembangunan Daerah")
    r_sub.italic = True
    r_sub.font.name = "Bookman Old Style"
    r_sub.font.size = Pt(9)
    r_sub.font.color.rgb = RGBColor(100, 116, 139)
    p_sub.paragraph_format.space_before = Pt(0)
    p_sub.paragraph_format.space_after = Pt(12)

    # Tabel Matriks (8 Kolom)
    # Total lebar: 0.35 + 1.25 + 3.25 + 1.35 + 1.20 + 1.10 + 1.15 + 1.25 = 10.9 inci
    headers = [
        ("No", 0.35),
        ("Nomor & Tahun", 1.25),
        ("Judul / Tentang Peraturan", 3.25),
        ("Kluster Urusan", 1.35),
        ("Tgl Pengesahan", 1.20),
        ("Berita Negara", 1.10),
        ("Status", 1.15),
        ("Direktorat Pemrakarsa", 1.25)
    ]

    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, color="D0D7DE", sz="4")

    # Header Row
    hdr_cells = table.rows[0].cells
    for i, (title, w) in enumerate(headers):
        cell = hdr_cells[i]
        cell.width = Inches(w)
        set_cell_margins(cell, top=120, bottom=120, left=90, right=90)
        set_cell_shading(cell, "1A365D") # Dark Navy
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(title)
        r.bold = True
        r.font.name = "Arial"
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(255, 255, 255)

    # Repeat header row & cantSplit
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

    # Data Rows
    for row_idx, item in enumerate(DATA_PERMENDAGRI):
        row = table.add_row()
        trPr = row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

        shading_color = "FFFFFF" if row_idx % 2 == 0 else "F8FAFC"
        cells = row.cells

        values = [
            (str(item["no"]), WD_ALIGN_PARAGRAPH.CENTER, True, Pt(8.5), RGBColor(71, 85, 105)),
            (item["nomor_tahun"], WD_ALIGN_PARAGRAPH.CENTER, True, Pt(8.5), RGBColor(15, 23, 42)),
            (item["tentang"], WD_ALIGN_PARAGRAPH.LEFT, False, Pt(8.5), RGBColor(15, 23, 42)),
            (item["kluster"], WD_ALIGN_PARAGRAPH.LEFT, False, Pt(8), RGBColor(30, 41, 59)),
            (item["tgl_pengesahan"], WD_ALIGN_PARAGRAPH.CENTER, False, Pt(8), RGBColor(51, 65, 85)),
            (item["bnri"], WD_ALIGN_PARAGRAPH.CENTER, False, Pt(8), RGBColor(30, 41, 59)),
            (item["status"], WD_ALIGN_PARAGRAPH.CENTER, True, Pt(8), RGBColor(16, 120, 80) if "Berlaku" in item["status"] and "Historis" not in item["status"] else (RGBColor(30, 64, 175) if "Historis" in item["status"] else RGBColor(180, 83, 9))),
            (item["direktorat"], WD_ALIGN_PARAGRAPH.LEFT, False, Pt(8), RGBColor(30, 41, 59))
        ]

        for i, (val, align, is_bold, fsz, col) in enumerate(values):
            cell = cells[i]
            cell.width = Inches(headers[i][1])
            set_cell_margins(cell, top=100, bottom=100, left=80, right=80)
            set_cell_shading(cell, shading_color)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            p = cell.paragraphs[0]
            p.alignment = align
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05

            r = p.add_run(val)
            r.bold = is_bold
            r.font.name = "Arial"
            r.font.size = fsz
            r.font.color.rgb = col

    # Footer Catatan & Autentikasi
    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_before = Pt(14)
    p_note.paragraph_format.space_after = Pt(4)
    p_note.paragraph_format.line_spacing = 1.1
    r_nh = p_note.add_run("Catatan Substansi Yuridis Ditjen Bina Pembangunan Daerah:")
    r_nh.bold = True
    r_nh.font.name = "Bookman Old Style"
    r_nh.font.size = Pt(8.5)
    r_nh.font.color.rgb = RGBColor(15, 23, 42)

    notes = [
        "1. Matriks ini secara murni hanya memuat 10 Peraturan Menteri Dalam Negeri (PERMENDAGRI) yang diinisiasi langsung oleh unit kerja di lingkungan Direktorat Jenderal Bina Pembangunan Daerah (Direktorat PEIPD, SUPD II, SUPD III, dan Sekretariat Ditjen Bangda).",
        "2. Regulasi di luar kewenangan teknis Ditjen Bina Bangda (seperti Permendagri No. 13 Tahun 2021 tentang SOTK Kemendagri yang diinisiasi oleh Biro Ortala Setjen Kemendagri) telah dikeluarkan dari matriks ini.",
        "3. Dari 10 regulasi di atas, 7 regulasi merupakan Pedoman Penyusunan RKPD tahunan (RKPD 2021, RKPD 2023, RKPD 2024, RKPD 2025, RKPD 2026, dan RKPD 2027) di bawah pengawalan Direktorat PEIPD, 1 regulasi SPM di bawah Sekretariat Ditjen, 1 regulasi Sanitasi Berkelanjutan di bawah Direktorat SUPD II, dan 1 regulasi Penyerahan PSU Perumahan di bawah Direktorat SUPD II.",
        "4. Seluruh dokumen fisik salinan resmi dan salinan digital (PDF) tersimpan secara tertib pada repositori Google Drive dan OneDrive PUU Ditjen Bina Pembangunan Daerah."
    ]
    for n in notes:
        p_n = doc.add_paragraph()
        p_n.paragraph_format.space_before = Pt(0)
        p_n.paragraph_format.space_after = Pt(1)
        p_n.paragraph_format.line_spacing = 1.05
        p_n.paragraph_format.left_indent = Inches(0.2)
        rn = p_n.add_run(n)
        rn.font.name = "Bookman Old Style"
        rn.font.size = Pt(8)
        rn.font.color.rgb = RGBColor(71, 85, 105)

    doc.save(OUTPUT_DOCX)
    print(f"✅ Matriks DOCX berhasil disimpan ke: {OUTPUT_DOCX}")

    if os.path.exists(os.path.dirname(ONEDRIVE_TARGET)):
        shutil.copy2(OUTPUT_DOCX, ONEDRIVE_TARGET)
        print(f"✅ Matriks DOCX berhasil disalin ke OneDrive: {ONEDRIVE_TARGET}")

if __name__ == '__main__':
    build_docx()
