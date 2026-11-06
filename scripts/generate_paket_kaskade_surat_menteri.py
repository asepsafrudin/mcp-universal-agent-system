#!/usr/bin/env python3
"""
Generator Paket 3-Tier Naskah Dinas Pelaporan Tindak Lanjut SE Mendagri No. 100.4/8038/SJ
(Revisi Presisi v2: Perfect Page Fit, Native Word Hyperlinks, Repeating Headers, CantSplit).

Target:
1. ND_PUU_ke_Sesditjen_Inventarisasi_Produk_Hukum_2026.docx (Pas 1 Halaman)
2. ND_Sesditjen_ke_Dirjen_Inventarisasi_Produk_Hukum_2026.docx (Pas 1 Halaman)
3. Surat_Dirjen_ke_Sekjen_Laporan_Inventarisasi_Produk_Hukum_2026.docx (Surat Pas 1 Halaman, Lampiran Hal 2+)
"""

import os
import sqlite3
import shutil
import subprocess
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

DB_PATH = "/home/aseps/MCP/storage/admin_data/surat_menteri.db"
OUTPUT_DIR = "/home/aseps/MCP/storage/naskah_dinas_output"
WIN_ONEDRIVE_DIR = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def enforce_a4_and_margins(section, top_cm=1.6, bottom_cm=1.0, left_cm=2.5, right_cm=2.0):
    """Set strict A4 size and official Ditjen Bangda margins."""
    section.page_width = Inches(8.27)   # 21.0 cm
    section.page_height = Inches(11.69) # 29.7 cm
    section.top_margin = Inches(top_cm / 2.54)
    section.bottom_margin = Inches(bottom_cm / 2.54)
    section.left_margin = Inches(left_cm / 2.54)
    section.right_margin = Inches(right_cm / 2.54)

def make_table_borderless(table):
    """Ensure table has zero borders across all cells and table props."""
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        for b in tblPr[0].xpath('w:tblBorders'):
            tblPr[0].remove(b)
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    for shd in tcPr.xpath('w:shd'):
        tcPr.remove(shd)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=40, bottom=40, left=60, right=60):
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

def set_table_borders(table, color="B0B0B0", sz="4", val="single"):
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

def format_run(run, font_name="Arial", size_pt=11.0, bold=False, italic=False, underline=False, color_rgb=(0,0,0)):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    run.font.color.rgb = RGBColor(*color_rgb)

def add_body_paragraph(doc, text="", first_line_indent_pt=24, line_spacing=1.06, space_after_pt=2.5, bold=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Pt(first_line_indent_pt)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.space_before = Pt(0)
    if text:
        r = p.add_run(text)
        format_run(r, "Arial", 10.5, bold=bold)
    return p

def add_hanging_bullet(doc, num_str, title_str, body_str, line_spacing=1.06, space_after_pt=2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Pt(16)
    p.paragraph_format.first_line_indent = Pt(-16)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.space_before = Pt(0)

    r_num = p.add_run(f"{num_str} ")
    format_run(r_num, "Arial", 10.5, bold=False)

    if title_str:
        r_title = p.add_run(f"{title_str}: ")
        format_run(r_title, "Arial", 10.5, bold=True)

    r_body = p.add_run(body_str)
    format_run(r_body, "Arial", 10.5)
    return p

def add_signature_block_compact(doc, jabatan, nama, pangkat=None, nip=None, left_indent_in=3.8, sig_space_pt=36, lead_space_pt=4, bold_signatory=True):
    """
    Format blok tanda tangan presisi:
    - Jika Eselon I (Dirjen ke Menteri/Sekjen): bold_signatory=False, tanpa pangkat/NIP.
    - Jika Eselon II / Fungsional: bold_signatory=True, dengan pangkat dan NIP.
    """
    p_jab = doc.add_paragraph()
    p_jab.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_jab.paragraph_format.left_indent = Inches(left_indent_in)
    p_jab.paragraph_format.line_spacing = 1.0
    p_jab.paragraph_format.space_before = Pt(lead_space_pt)
    p_jab.paragraph_format.space_after = Pt(sig_space_pt)
    r_jab = p_jab.add_run(jabatan)
    format_run(r_jab, "Arial", 11.0, bold=bold_signatory)

    p_nama = doc.add_paragraph()
    p_nama.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_nama.paragraph_format.left_indent = Inches(left_indent_in)
    p_nama.paragraph_format.line_spacing = 1.0
    p_nama.paragraph_format.space_before = Pt(0)
    p_nama.paragraph_format.space_after = Pt(1) if (pangkat or nip) else Pt(3)
    r_nama = p_nama.add_run(nama)
    format_run(r_nama, "Arial", 11.0, bold=bold_signatory)

    if pangkat:
        p_pkt = doc.add_paragraph()
        p_pkt.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_pkt.paragraph_format.left_indent = Inches(left_indent_in)
        p_pkt.paragraph_format.line_spacing = 1.0
        p_pkt.paragraph_format.space_before = Pt(0)
        p_pkt.paragraph_format.space_after = Pt(1)
        r_pkt = p_pkt.add_run(pangkat)
        format_run(r_pkt, "Arial", 10.0)

    if nip:
        p_nip = doc.add_paragraph()
        p_nip.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_nip.paragraph_format.left_indent = Inches(left_indent_in)
        p_nip.paragraph_format.line_spacing = 1.0
        p_nip.paragraph_format.space_before = Pt(0)
        p_nip.paragraph_format.space_after = Pt(2)
        r_nip = p_nip.add_run(nip)
        format_run(r_nip, "Arial", 10.0)

def add_word_hyperlink(paragraph, url, text):
    """Create a genuine clickable Word hyperlink XML element."""
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)

    hyperlink = parse_xml(f'<w:hyperlink {nsdecls("w")} {nsdecls("r")} r:id="{r_id}"/>')
    r = parse_xml(
        f'<w:r {nsdecls("w")}>'
        f'<w:rPr>'
        f'<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>'
        f'<w:sz w:val="17"/>'  # 8.5 pt = 17 half-points
        f'<w:color w:val="0000CC"/>'
        f'<w:u w:val="single"/>'
        f'</w:rPr>'
        f'<w:t>{text}</w:t>'
        f'</w:r>'
    )
    hyperlink.append(r)
    paragraph._p.append(hyperlink)

# ==============================================================================
# NASKAH 1: NOTA DINAS PUU KE SESDITJEN (PAS 1 HALAMAN)
# ==============================================================================
def generate_naskah_1():
    print("Generating Naskah 1: ND PUU ke Sesditjen (Strict 1-Page)...")
    template_path = "/home/aseps/MCP/storage/templates/naskah_dinas/nota_dinas/master_nd_pengantar_ke_sesditjen.docx"
    doc = docx.Document(template_path)
    enforce_a4_and_margins(doc.sections[0], top_cm=1.6, bottom_cm=1.0, left_cm=2.5, right_cm=2.0)

    # Table 0: Metadata Header
    t0 = doc.tables[0]
    make_table_borderless(t0)
    t0.rows[0].cells[2].text = "Bapak Sekretaris Ditjen Bina Pembangunan Daerah"
    t0.rows[1].cells[2].text = "Analis Hukum Ahli Madya"
    t0.rows[2].cells[2].text = "-"
    t0.rows[3].cells[2].text = "28 Oktober 2026"
    t0.rows[4].cells[2].text = "100.4.4.1/        /PUU"
    t0.rows[5].cells[2].text = "Segera"
    t0.rows[6].cells[2].text = "Satu berkas"
    t0.rows[7].cells[2].text = "Penyampaian Laporan Hasil Inventarisasi Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya dan Konsep Nota Dinas Pengantar kepada Direktur Jenderal"

    for r in t0.rows:
        for c in r.cells:
            set_cell_margins(c, top=20, bottom=20, left=40, right=40)
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(10.0)
                    if c == r.cells[2] and r == t0.rows[7]:
                        run.bold = True

    # Remove extra elements after Table 0, keep sectPr
    t0_elem = t0._element
    body_elem = doc._body._element
    found_t0 = False
    elements_to_remove = []
    for child in body_elem:
        if child.tag.endswith("sectPr"):
            continue
        if child == t0_elem:
            found_t0 = True
            continue
        if found_t0:
            elements_to_remove.append(child)
    for elem in elements_to_remove:
        body_elem.remove(elem)

    # Paragraphs (Ultra-compact for 1-page fit)
    add_body_paragraph(
        doc,
        "Menindaklanjuti lembar disposisi Bapak Sekretaris Ditjen tanggal 22 Oktober 2026 "
        "(Nomor Agenda: 0696/Set/L/2026) atas arahan lembar disposisi Bapak Direktur Jenderal "
        "tanggal 21 Oktober 2026 (Nomor Agenda: 1642/L) mengenai Surat Kepala Biro Hukum "
        "Kementerian Dalam Negeri Nomor 100.4/8365/SJ tanggal 20 Oktober 2026 perihal "
        "Penyampaian Surat Edaran Menteri Dalam Negeri Nomor 100.4/8038/SJ tentang Tertib "
        "Pembentukan Produk Hukum di Lingkungan Kementerian Dalam Negeri, dengan hormat dilaporkan:",
        line_spacing=1.05, space_after_pt=2
    )

    add_hanging_bullet(
        doc, "1.", "Penelusuran & Ekstraksi Arsip",
        "Tim Kerja Perundang-undangan telah melakukan penelusuran arsip menyeluruh dan digitalisasi OCR "
        "terhadap seluruh produk hukum dan dokumen kebijakan yang diterbitkan Pejabat Pimpinan Tinggi "
        "Madya di lingkungan Ditjen Bina Bangda kurun waktu 2020 s.d. 2026.",
        line_spacing=1.05, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "2.", "Pembangunan Pangkalan Data",
        "Seluruh naskah telah ditata ke dalam pangkalan data terstruktur (surat_menteri_documents) "
        "sebanyak 55 dokumen terverifikasi (Tahun 2026: 34 berkas, 2025: 1 berkas, 2022: 2 berkas, "
        "2021: 2 berkas, dan 2020: 16 berkas).",
        line_spacing=1.05, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "3.", "Penyiapan Instrumen Pelaporan",
        "Sebagai tindak lanjut, disiapkan draf Nota Dinas Bapak Sekretaris Ditjen kepada Bapak Direktur "
        "Jenderal serta Konsep Surat Dinas Direktur Jenderal kepada Sekretaris Jenderal Kemendagri "
        "c.q. Kepala Biro Hukum beserta Lampiran Matriks 55 Dokumen Kebijakan.",
        line_spacing=1.05, space_after_pt=2
    )

    add_body_paragraph(
        doc,
        "Berkenan dengan hal tersebut, bersama ini kami sampaikan konsep Nota Dinas Bapak "
        "Sekretaris Ditjen yang ditujukan kepada Bapak Direktur Jenderal untuk mohon perkenan "
        "tanda tangan, serta konsep Surat Direktur Jenderal kepada Sekretaris Jenderal "
        "Kementerian Dalam Negeri untuk mohon perkenan paraf koordinasi.",
        line_spacing=1.05, space_after_pt=2
    )

    add_body_paragraph(
        doc,
        "Demikian dilaporkan, mohon perkenan tanda tangan dan arahan Bapak Sekretaris Ditjen lebih lanjut. Terima kasih.",
        line_spacing=1.05, space_after_pt=2
    )

    # Compact Signature Block
    add_signature_block_compact(
        doc,
        jabatan="Analis Hukum Ahli Madya,",
        nama="Lady Diana Handayani, MH",
        pangkat="Pembina Tingkat I (IV/b)",
        nip="NIP 19830306 200812 2 001",
        left_indent_in=3.8,
        sig_space_pt=34,
        lead_space_pt=3
    )

    out_file = os.path.join(OUTPUT_DIR, "ND_PUU_ke_Sesditjen_Inventarisasi_Produk_Hukum_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Saved & Overwritten: {out_file}")

# ==============================================================================
# NASKAH 2: NOTA DINAS SESDITJEN KE DIRJEN (PAS 1 HALAMAN)
# ==============================================================================
def generate_naskah_2():
    print("Generating Naskah 2: ND Sesditjen ke Dirjen (Strict 1-Page)...")
    template_path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/ND Sekretaris ke Dirjen MOU Apindo.docx"
    doc = docx.Document(template_path)
    enforce_a4_and_margins(doc.sections[0], top_cm=1.6, bottom_cm=1.0, left_cm=2.5, right_cm=2.0)

    # Table 0: Metadata Header
    t0 = doc.tables[0]
    make_table_borderless(t0)
    t0.rows[0].cells[2].text = "Bapak Dirjen Bina Pembangunan Daerah"
    t0.rows[1].cells[2].text = "Sekretaris Ditjen Bina Pembangunan Daerah"
    t0.rows[2].cells[2].text = "-"
    t0.rows[3].cells[2].text = "   November 2026"
    t0.rows[4].cells[2].text = "100.4.2/        /Set/Bangda"
    t0.rows[5].cells[2].text = "Segera"
    t0.rows[6].cells[2].text = "Satu berkas"
    t0.rows[7].cells[2].text = "Penyampaian Laporan Inventarisasi Produk Hukum/Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya dan Konsep Surat Direktur Jenderal kepada Sekretaris Jenderal Kementerian Dalam Negeri"

    for r in t0.rows:
        for c in r.cells:
            set_cell_margins(c, top=20, bottom=20, left=40, right=40)
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(10.0)
                    if c == r.cells[2] and r == t0.rows[7]:
                        run.bold = True

    # Remove extra elements after Table 0, keep sectPr
    t0_elem = t0._element
    body_elem = doc._body._element
    found_t0 = False
    elements_to_remove = []
    for child in body_elem:
        if child.tag.endswith("sectPr"):
            continue
        if child == t0_elem:
            found_t0 = True
            continue
        if found_t0:
            elements_to_remove.append(child)
    for elem in elements_to_remove:
        body_elem.remove(elem)

    # Compact body paragraphs for strict 1-page fit
    add_body_paragraph(
        doc,
        "Menindaklanjuti arahan Disposisi Bapak Direktur Jenderal tanggal 21 Oktober 2026 "
        "(Nomor Agenda: 1642/L) atas Surat Kepala Biro Hukum Kementerian Dalam Negeri "
        "Nomor 100.4/8365/SJ tanggal 20 Oktober 2026 perihal Penyampaian Surat Edaran "
        "Menteri Dalam Negeri Nomor 100.4/8038/SJ tentang Tertib Pembentukan Peraturan "
        "Menteri Dalam Negeri, Keputusan Menteri Dalam Negeri, Surat Edaran Menteri Dalam "
        "Negeri, dan Naskah Dinas Lainnya di Lingkungan Kementerian Dalam Negeri, dengan "
        "hormat dilaporkan kepada Bapak Dirjen hal-hal sebagai berikut:",
        line_spacing=1.06, space_after_pt=2.5
    )

    add_hanging_bullet(
        doc, "1.", "Komitmen Kepatuhan Regulasi",
        "Direktorat Jenderal Bina Pembangunan Daerah berkomitmen penuh mendukung penegakan "
        "tertib tata naskah dinas dan standardisasi produk hukum sesuai ketentuan Permendagri "
        "Nomor 1 Tahun 2023, serta memastikan tertib penerbitan regulasi sesuai tata kelola yang ditetapkan.",
        line_spacing=1.06, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "2.", "Inventarisasi Kebijakan JPT Madya",
        "Sekretariat Direktorat Jenderal telah melakukan inventarisasi dan penataan menyeluruh "
        "terhadap seluruh produk hukum dan dokumen kebijakan yang diterbitkan oleh Pejabat "
        "Pimpinan Tinggi Madya di lingkungan Ditjen Bina Pembangunan Daerah kurun waktu 2020 s.d. 2026.",
        line_spacing=1.06, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "3.", "Rekapitulasi Data Dokumen",
        "Berdasarkan hasil penataan dan verifikasi status keabsahan, terdata sebanyak 55 (lima puluh lima) "
        "dokumen kebijakan dalam pangkalan data naskah dinas Ditjen Bina Pembangunan Daerah "
        "(Tahun 2026: 34 berkas, 2025: 1 berkas, 2022: 2 berkas, 2021: 2 berkas, dan 2020: 16 berkas).",
        line_spacing=1.06, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "4.", "Penyampaian Draf Surat Keluar",
        "Guna menindaklanjuti pelaporan ke tingkat Kementerian, bersama ini kami sampaikan "
        "Konsep Surat Dinas Direktur Jenderal Bina Pembangunan Daerah yang ditujukan kepada "
        "Sekretaris Jenderal Kementerian Dalam Negeri c.q. Kepala Biro Hukum beserta Lampiran Matriks 55 Dokumen.",
        line_spacing=1.06, space_after_pt=2
    )

    add_body_paragraph(
        doc,
        "Berkenaan dengan hal tersebut, terlampir kami sampaikan Konsep Surat Direktur Jenderal "
        "Bina Pembangunan Daerah yang ditujukan kepada Sekretaris Jenderal Kementerian Dalam "
        "Negeri perihal Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan Pejabat "
        "Pimpinan Tinggi Madya beserta matriks lampirannya, untuk mohon perkenan Bapak Dirjen menandatangani.",
        line_spacing=1.06, space_after_pt=2
    )

    add_body_paragraph(
        doc,
        "Demikian dilaporkan, mohon perkenan tanda tangan Bapak Dirjen dan arahan lebih lanjut. Terima kasih.",
        line_spacing=1.06, space_after_pt=2
    )

    # Compact Signature Block
    add_signature_block_compact(
        doc,
        jabatan="Sekretaris Ditjen Bina Pembangunan Daerah,",
        nama="Drs. Maddaremmeng, M.Si",
        pangkat="Pembina Utama Madya (IV/d)",
        nip="NIP 19700920 199101 1 001",
        left_indent_in=3.8,
        sig_space_pt=34,
        lead_space_pt=3
    )

    out_file = os.path.join(OUTPUT_DIR, "ND_Sesditjen_ke_Dirjen_Inventarisasi_Produk_Hukum_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Saved & Overwritten: {out_file}")

# ==============================================================================
# NASKAH 3: SURAT DINAS DIRJEN KE SEKJEN + MATRIKS 55 BERKAS
# ==============================================================================
def generate_naskah_3():
    print("Generating Naskah 3: Surat Dirjen ke Sekjen (Canonical Golden Standard)...")
    template_path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/keputusan bersama ruang bersama indonesia/Surat Sekretaris ke Kepala Biro Hukum - Masukan SKB RBI.docx"
    doc = docx.Document(template_path)

    # Section 0: Surat Inti (Margin Atas 4.0 cm untuk Kop Garuda Resmi)
    sec0 = doc.sections[0]
    sec0.page_width = Inches(8.27)
    sec0.page_height = Inches(11.69)
    sec0.top_margin = Inches(4.0 / 2.54)      # 113.4 pt
    sec0.bottom_margin = Inches(1.0 / 2.54)   # 28.35 pt
    sec0.left_margin = Inches(2.5 / 2.54)     # 70.9 pt
    sec0.right_margin = Inches(2.0 / 2.54)    # 56.7 pt

    p0 = doc.paragraphs[0]
    p0_elem = p0._element
    body_elem = doc._body._element

    # Remove all except p0 and sectPr
    elements_to_remove = []
    for child in body_elem:
        if child == p0_elem or child.tag.endswith("sectPr"):
            continue
        elements_to_remove.append(child)
    for elem in elements_to_remove:
        body_elem.remove(elem)

    # Spacer after Kop
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(2)
    p_sp.paragraph_format.space_after = Pt(0)

    # 4-Column Clean Header Table (Borderless)
    # Col 0: 61.2pt | Col 1: 10.8pt | Col 2: 183.6pt | Col 3: 198.0pt
    t_header = doc.add_table(rows=5, cols=4)
    t_header.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_header.autofit = False
    make_table_borderless(t_header)

    col_widths = [Pt(61.2), Pt(10.8), Pt(183.6), Pt(198.0)]
    for r in t_header.rows:
        for i, w in enumerate(col_widths):
            r.cells[i].width = w
            set_cell_margins(r.cells[i], top=10, bottom=10, left=15, right=15)

    # Row 0
    t_header.rows[0].cells[0].text = "Nomor"
    t_header.rows[0].cells[1].text = ":"
    t_header.rows[0].cells[2].text = "100.4/        /Bangda"
    t_header.rows[0].cells[3].text = "Jakarta,   November 2026"
    t_header.rows[0].cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT

    # Row 1
    t_header.rows[1].cells[0].text = "Sifat"
    t_header.rows[1].cells[1].text = ":"
    t_header.rows[1].cells[2].text = "Biasa"

    # Row 2
    t_header.rows[2].cells[0].text = "Lampiran"
    t_header.rows[2].cells[1].text = ":"
    t_header.rows[2].cells[2].text = "Satu berkas"

    # Row 3 (Hal: Merge Col 2 & Col 3)
    t_header.rows[3].cells[0].text = "Hal"
    t_header.rows[3].cells[1].text = ":"
    cell_hal = t_header.rows[3].cells[2]
    cell_hal.merge(t_header.rows[3].cells[3])
    cell_hal.text = "Penyampaian Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Ditjen Bina Bangda"

    # Row 4 (Tujuan: Merge Col 0, 1, 2)
    cell_yth = t_header.rows[4].cells[0]
    cell_yth.merge(t_header.rows[4].cells[1])
    cell_yth.merge(t_header.rows[4].cells[2])
    p_yth_blank = cell_yth.paragraphs[0]
    p_yth_blank.text = ""
    p_yth = cell_yth.add_paragraph("Yth. Bapak Sekretaris Jenderal")

    for r in t_header.rows:
        for c in r.cells:
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.02
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(11.0)

    # Surat Dinas Body (Golden Indentation & Spacing)
    # P1: Pembuka
    p1 = doc.add_paragraph()
    p1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p1.paragraph_format.first_line_indent = Pt(24.0)
    p1.paragraph_format.line_spacing = 1.06
    p1.paragraph_format.space_after = Pt(6.0)
    p1.paragraph_format.space_before = Pt(0)
    r1 = p1.add_run(
        "Sehubungan dengan Surat Edaran Menteri Dalam Negeri Nomor 100.4/8038/SJ "
        "tanggal 15 Oktober 2026 perihal Tertib Pembentukan Peraturan Menteri Dalam Negeri, "
        "Keputusan Menteri Dalam Negeri, Surat Edaran Menteri Dalam Negeri, dan Naskah Dinas "
        "Lainnya di Lingkungan Kementerian Dalam Negeri serta Surat Kepala Biro Hukum "
        "Nomor 100.4/8365/SJ tanggal 20 Oktober 2026 hal dimaksud, dengan hormat dilaporkan "
        "beberapa hal sebagai berikut:"
    )
    format_run(r1, "Arial", 11.0)

    # P2: Butir 1 (List Paragraph Hanging Indent)
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p2.paragraph_format.left_indent = Pt(23.8)
    p2.paragraph_format.first_line_indent = Pt(-23.8)
    p2.paragraph_format.line_spacing = 1.06
    p2.paragraph_format.space_after = Pt(6.0)
    p2.paragraph_format.space_before = Pt(0)
    r2 = p2.add_run(
        "1.  Direktorat Jenderal Bina Pembangunan Daerah berkomitmen penuh menegakkan tertib tata "
        "naskah dinas dan standardisasi bentuk produk hukum sesuai ketentuan Permendagri Nomor 1 "
        "Tahun 2023, serta telah melakukan penelusuran, inventarisasi, dan penataan menyeluruh "
        "terhadap seluruh dokumen kebijakan dan produk hukum yang diterbitkan oleh Pejabat "
        "Pimpinan Tinggi Madya kurun waktu tahun 2020 sampai dengan tahun 2026."
    )
    format_run(r2, "Arial", 11.0)

    # P3: Butir 2 (List Paragraph Hanging Indent)
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p3.paragraph_format.left_indent = Pt(23.8)
    p3.paragraph_format.first_line_indent = Pt(-23.8)
    p3.paragraph_format.line_spacing = 1.06
    p3.paragraph_format.space_after = Pt(6.0)
    p3.paragraph_format.space_before = Pt(0)
    r3 = p3.add_run(
        "2.  Hasil inventarisasi sebagaimana dimaksud pada angka 1 (satu), telah diidentifikasi dan "
        "diverifikasi keabsahannya sebanyak 55 (lima puluh lima) dokumen kebijakan yang telah tertata "
        "ke dalam pangkalan data naskah dinas Ditjen Bina Pembangunan Daerah, dengan rincian: "
        "Tahun 2026 (34 dokumen), Tahun 2025 (1 dokumen), Tahun 2022 (2 dokumen), Tahun 2021 "
        "(2 dokumen), dan Tahun 2020 (16 dokumen)."
    )
    format_run(r3, "Arial", 11.0)

    # P4: Paragraf Penghubung
    p4 = doc.add_paragraph()
    p4.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p4.paragraph_format.first_line_indent = Pt(24.0)
    p4.paragraph_format.line_spacing = 1.06
    p4.paragraph_format.space_after = Pt(6.0)
    p4.paragraph_format.space_before = Pt(0)
    r4 = p4.add_run(
        "Berkenaan dengan hal tersebut, apabila Bapak Sekretaris Jenderal tidak berpendapat lain, "
        "terlampir disampaikan Laporan Inventarisasi dan Matriks Rekapitulasi 55 Berkas Produk "
        "Hukum/Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Ditjen Bina Bangda "
        "untuk menjadi periksa."
    )
    format_run(r4, "Arial", 11.0)

    # P5: Penutup
    p5 = doc.add_paragraph()
    p5.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p5.paragraph_format.first_line_indent = Pt(24.0)
    p5.paragraph_format.line_spacing = 1.06
    p5.paragraph_format.space_after = Pt(2.0)
    p5.paragraph_format.space_before = Pt(0)
    r5 = p5.add_run("Demikian dilaporkan dan mohon arahan Bapak Sekretaris Jenderal lebih lanjut.")
    format_run(r5, "Arial", 11.0)

    # Signature Block Halaman 1 (Tanda Tangan Eselon I: Tanpa Pangkat, Tanpa NIP, Regular/No Bold)
    add_signature_block_compact(
        doc,
        jabatan="Direktur Jenderal\nBina Pembangunan Daerah,",
        nama="Dr. Ir. Restuardy Daud, M.Sc.",
        left_indent_in=3.8,
        sig_space_pt=28,
        lead_space_pt=2,
        bold_signatory=False
    )

    # Tembusan (Tetap di Halaman 1)
    p_tmb = doc.add_paragraph()
    p_tmb.paragraph_format.space_before = Pt(3)
    p_tmb.paragraph_format.space_after = Pt(1)
    r_tmb = p_tmb.add_run("Tembusan:")
    format_run(r_tmb, "Arial", 10.0, bold=True)

    p_tmb1 = doc.add_paragraph()
    p_tmb1.paragraph_format.left_indent = Pt(12)
    p_tmb1.paragraph_format.space_after = Pt(0.5)
    r_tmb1 = p_tmb1.add_run("1. Bapak Menteri Dalam Negeri (sebagai laporan);")
    format_run(r_tmb1, "Arial", 10.0)

    p_tmb2 = doc.add_paragraph()
    p_tmb2.paragraph_format.left_indent = Pt(12)
    p_tmb2.paragraph_format.space_after = Pt(0)
    r_tmb2 = p_tmb2.add_run("2. Direktur Jenderal Bina Pembangunan Daerah (sebagai pertinggal).")
    format_run(r_tmb2, "Arial", 10.0)

    # =========================================================================
    # LAMPIRAN: MATRIKS 55 BERKAS (SECTION BARU HALAMAN 2 S.D. 6)
    # =========================================================================
    sec1 = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec1.page_width = Inches(8.27)
    sec1.page_height = Inches(11.69)
    sec1.top_margin = Inches(2.5 / 2.54)      # 70.9 pt
    sec1.bottom_margin = Inches(1.0 / 2.54)   # 28.35 pt
    sec1.left_margin = Inches(2.5 / 2.54)     # 70.9 pt
    sec1.right_margin = Inches(2.0 / 2.54)    # 56.7 pt

    p_lamp_title = doc.add_paragraph()
    p_lamp_title.paragraph_format.space_after = Pt(2)
    r_lt = p_lamp_title.add_run("LAMPIRAN ")
    format_run(r_lt, "Arial", 11.0)

    p_lamp_no = doc.add_paragraph()
    p_lamp_no.paragraph_format.space_after = Pt(0)
    r_lno = p_lamp_no.add_run("Nomor     : 100.4/        /Bangda")
    format_run(r_lno, "Arial", 11.0)

    p_lamp_tgl = doc.add_paragraph()
    p_lamp_tgl.paragraph_format.space_after = Pt(0)
    r_ltgl = p_lamp_tgl.add_run("Tanggal   : November 2026")
    format_run(r_ltgl, "Arial", 11.0)

    p_lamp_hal = doc.add_paragraph()
    p_lamp_hal.paragraph_format.space_after = Pt(6)
    p_lamp_hal.paragraph_format.left_indent = Pt(60.9)
    p_lamp_hal.paragraph_format.first_line_indent = Pt(-60.9)
    r_lhal = p_lamp_hal.add_run("Hal       \t: Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan JPT Madya")
    format_run(r_lhal, "Arial", 11.0)

    p_matriks_hdr = doc.add_paragraph()
    p_matriks_hdr.paragraph_format.space_after = Pt(6)
    r_mh = p_matriks_hdr.add_run(
        "MATRIKS REKAPITULASI INVENTARISASI PRODUK HUKUM DAN DOKUMEN KEBIJAKAN "
        "PEJABAT PIMPINAN TINGGI MADYA DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH "
        "TAHUN 2020 S.D. 2026"
    )
    format_run(r_mh, "Arial", 11.0, bold=True)

    # Query 55 records
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT nomor_surat_clean, tanggal_surat, hal, gdrive_link 
        FROM surat_menteri_documents 
        ORDER BY subfolder_tahun DESC, tanggal_surat DESC
    """)
    rows = cur.fetchall()
    conn.close()

    print(f"Injecting {len(rows)} records into 5-column attachment table...")

    # Table: 5 Columns (Canonical Standard Bangda)
    # Col 0: No (35.2 pt) | Col 1: Nomor Naskah (127.6 pt) | Col 2: Tanggal (70.8 pt) | Col 3: Perihal (163.0 pt) | Col 4: Tautan (78.0 pt)
    # Total = 474.6 pt (~6.59 in)
    t_matriks = doc.add_table(rows=1, cols=5)
    tblPr = t_matriks._element.xpath('w:tblPr')
    if tblPr:
        for s in tblPr[0].xpath('w:tblStyle'):
            tblPr[0].remove(s)
        tblPr[0].append(parse_xml(f'<w:tblStyle {nsdecls("w")} w:val="TableGridLight"/>'))
        for w_elem in tblPr[0].xpath('w:tblW'):
            tblPr[0].remove(w_elem)
        tblPr[0].insert(0, parse_xml(f'<w:tblW {nsdecls("w")} w:w="0" w:type="auto"/>'))

    # Strict tblGrid definition for exact column widths across Word & LibreOffice
    tblGrid = t_matriks._tbl.find('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblGrid')
    if tblGrid is not None:
        t_matriks._tbl.remove(tblGrid)
    new_grid = parse_xml(
        f'<w:tblGrid {nsdecls("w")}>'
        f'<w:gridCol w:w="704"/>'
        f'<w:gridCol w:w="2552"/>'
        f'<w:gridCol w:w="1417"/>'
        f'<w:gridCol w:w="3260"/>'
        f'<w:gridCol w:w="1560"/>'
        f'</w:tblGrid>'
    )
    tblPr_elem = t_matriks._tbl.find('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblPr')
    idx_pr = list(t_matriks._tbl).index(tblPr_elem)
    t_matriks._tbl.insert(idx_pr + 1, new_grid)

    t_matriks.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_matriks.autofit = False

    col_widths = [Pt(35.2), Pt(127.6), Pt(70.85), Pt(163.0), Pt(78.0)]
    headers = ["No.", "Nomor Naskah", "Tanggal", "Perihal Kebijakan", "Tautan"]

    # Header Row
    hdr_row = t_matriks.rows[0]
    make_row_header_and_cant_split(hdr_row)
    for i, h_text in enumerate(headers):
        hdr_row.cells[i].text = h_text
        hdr_row.cells[i].width = col_widths[i]
        p = hdr_row.cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            format_run(run, "Arial", 11.0, bold=True)

    # Data Rows
    for idx, row in enumerate(rows, start=1):
        no_srt, tgl, hal, link = row
        new_row = t_matriks.add_row()
        make_row_cant_split(new_row)
        row_cells = new_row.cells

        # 0: No
        row_cells[0].text = str(idx)
        row_cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 1: Nomor Naskah
        row_cells[1].text = str(no_srt) if no_srt else "-"
        row_cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT

        # 2: Tanggal
        row_cells[2].text = str(tgl) if tgl else "-"
        row_cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 3: Perihal
        row_cells[3].text = str(hal) if hal else "-"
        row_cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT

        # 4: Tautan Hyperlink Asli Word
        p_link = row_cells[4].paragraphs[0]
        p_link.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if link:
            add_word_hyperlink(p_link, link, "Buka Berkas")
        else:
            r_dash = p_link.add_run("-")
            format_run(r_dash, "Arial", 11.0)

        for c_idx, cell in enumerate(row_cells):
            cell.width = col_widths[c_idx]
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            for run in p.runs:
                if c_idx != 4:
                    format_run(run, "Arial", 11.0)

    # Closing Signature of Attachment (Halaman Terakhir)
    p_att_sp = doc.add_paragraph()
    p_att_sp.paragraph_format.space_before = Pt(6)

    add_signature_block_compact(
        doc,
        jabatan="Direktur Jenderal\nBina Pembangunan Daerah,",
        nama="Dr. Ir. Restuardy Daud, M.Sc.",
        left_indent_in=3.8,
        sig_space_pt=28,
        lead_space_pt=2,
        bold_signatory=False
    )

    out_file = os.path.join(OUTPUT_DIR, "Surat_Dirjen_ke_Sekjen_Laporan_Inventarisasi_Produk_Hukum_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Saved & Overwritten: {out_file}")

    # Generate PDF mirroring
    try:
        subprocess.run(["libreoffice", "--headless", "--convert-to", "pdf", out_file, "--outdir", OUTPUT_DIR], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pdf_file = out_file.replace(".docx", ".pdf")
        if os.path.exists(pdf_file) and os.path.exists(WIN_ONEDRIVE_DIR):
            shutil.copy2(pdf_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(pdf_file)))
        print(f"PDF Generated & Synced: {pdf_file}")
    except Exception as e:
        print(f"PDF generation warning: {e}")

if __name__ == "__main__":
    generate_naskah_1()
    generate_naskah_2()
    generate_naskah_3()
    print("All 3 DOCX files regenerated and overwritten successfully!")
