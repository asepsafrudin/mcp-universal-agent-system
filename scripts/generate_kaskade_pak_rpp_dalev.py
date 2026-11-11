#!/usr/bin/env python3
"""
Generator Paket Naskah Dinas Kaskade 3-Tier Telaahan Berita Acara Selesai PAK
RPP Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan (Perubahan PP 39/2006).

Otoritas & Standar:
- Permendagri No. 1 Tahun 2023 tentang Tata Naskah Dinas
- Permendagri No. 83 Tahun 2022 tentang Kode Klasifikasi Arsip
- Format Golden Pattern Ditjen Bangda Kemendagri 2026

Target Berkas:
1. Tier 1: ND_PUU_ke_Sesditjen_Telaah_PAK_RPP_Dalev_2026.docx (Pas 1 Halaman)
2. Tier 2: ND_Sesditjen_ke_Dirjen_Telaah_PAK_RPP_Dalev_2026.docx (Pas 1 Halaman)
3. Tier 3: Surat_Dirjen_ke_Sestama_Bappenas_Paraf_BA_PAK_Dalev_2026.docx (Surat Resmi Eksternal)
"""

import os
import shutil
import subprocess
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

OUTPUT_DIR = "/home/aseps/MCP/storage/naskah_dinas_output"
WIN_ONEDRIVE_DIR = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/PAK PP dalev"
os.makedirs(OUTPUT_DIR, exist_ok=True)
if os.path.exists(WIN_ONEDRIVE_DIR):
    os.makedirs(WIN_ONEDRIVE_DIR, exist_ok=True)

def enforce_a4_and_margins(section, top_cm=1.6, bottom_cm=1.0, left_cm=2.5, right_cm=2.0):
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(top_cm / 2.54)
    section.bottom_margin = Inches(bottom_cm / 2.54)
    section.left_margin = Inches(left_cm / 2.54)
    section.right_margin = Inches(right_cm / 2.54)

def make_table_borderless(table):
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

def set_cell_margins(cell, top=30, bottom=30, left=45, right=45):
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

def format_run(run, font_name="Arial", size_pt=10.0, bold=False, italic=False):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)

def add_body_paragraph(doc, text="", first_line_indent_pt=20, line_spacing=1.05, space_after_pt=2.0, bold=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Pt(first_line_indent_pt)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.space_before = Pt(0)
    if text:
        r = p.add_run(text)
        format_run(r, "Arial", 9.8, bold=bold)
    return p

def add_hanging_bullet(doc, num_str, title_str, body_str, line_spacing=1.05, space_after_pt=1.8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Pt(14)
    p.paragraph_format.first_line_indent = Pt(-14)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.space_before = Pt(0)

    r_num = p.add_run(f"{num_str} ")
    format_run(r_num, "Arial", 9.8, bold=False)

    if title_str:
        r_title = p.add_run(f"{title_str}: ")
        format_run(r_title, "Arial", 9.8, bold=True)

    r_body = p.add_run(body_str)
    format_run(r_body, "Arial", 9.8)
    return p

def add_sub_bullet(doc, alpha_str, title_str, body_str, line_spacing=1.04, space_after_pt=1.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Pt(26)
    p.paragraph_format.first_line_indent = Pt(-12)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.space_before = Pt(0)

    r_alpha = p.add_run(f"{alpha_str} ")
    format_run(r_alpha, "Arial", 9.5, bold=False)

    if title_str:
        r_title = p.add_run(f"{title_str}: ")
        format_run(r_title, "Arial", 9.5, bold=True)

    r_body = p.add_run(body_str)
    format_run(r_body, "Arial", 9.5)
    return p

def add_signature_block_compact(doc, jabatan, nama, pangkat=None, nip=None, left_indent_in=3.8, sig_space_pt=30, lead_space_pt=3, bold_signatory=True):
    p_jab = doc.add_paragraph()
    p_jab.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_jab.paragraph_format.left_indent = Inches(left_indent_in)
    p_jab.paragraph_format.line_spacing = 1.0
    p_jab.paragraph_format.space_before = Pt(lead_space_pt)
    p_jab.paragraph_format.space_after = Pt(sig_space_pt)
    r_jab = p_jab.add_run(jabatan)
    format_run(r_jab, "Arial", 10.0, bold=bold_signatory)

    p_nama = doc.add_paragraph()
    p_nama.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_nama.paragraph_format.left_indent = Inches(left_indent_in)
    p_nama.paragraph_format.line_spacing = 1.0
    p_nama.paragraph_format.space_before = Pt(0)
    p_nama.paragraph_format.space_after = Pt(1) if (pangkat or nip) else Pt(2)
    r_nama = p_nama.add_run(nama)
    format_run(r_nama, "Arial", 10.0, bold=bold_signatory)

    if pangkat:
        p_pkt = doc.add_paragraph()
        p_pkt.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_pkt.paragraph_format.left_indent = Inches(left_indent_in)
        p_pkt.paragraph_format.line_spacing = 1.0
        p_pkt.paragraph_format.space_before = Pt(0)
        p_pkt.paragraph_format.space_after = Pt(1)
        r_pkt = p_pkt.add_run(pangkat)
        format_run(r_pkt, "Arial", 9.0)

    if nip:
        p_nip = doc.add_paragraph()
        p_nip.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_nip.paragraph_format.left_indent = Inches(left_indent_in)
        p_nip.paragraph_format.line_spacing = 1.0
        p_nip.paragraph_format.space_before = Pt(0)
        p_nip.paragraph_format.space_after = Pt(1)
        r_nip = p_nip.add_run(nip)
        format_run(r_nip, "Arial", 9.0)


# ==============================================================================
# TIER 1: NOTA DINAS PUU KE SESDITJEN (1 HALAMAN)
# ==============================================================================
def generate_tier_1():
    print("Menyusun Tier 1: ND PUU ke Sesditjen (Strict 1-Page)...")
    template_path = "/home/aseps/MCP/storage/templates/naskah_dinas/nota_dinas/master_nd_pengantar_ke_sesditjen.docx"
    doc = docx.Document(template_path)
    enforce_a4_and_margins(doc.sections[0], top_cm=1.4, bottom_cm=0.9, left_cm=2.5, right_cm=2.0)

    # Table 0: Metadata Header
    t0 = doc.tables[0]
    make_table_borderless(t0)
    t0.rows[0].cells[2].text = "Bapak Sekretaris Ditjen Bina Pembangunan Daerah"
    t0.rows[1].cells[2].text = "Analis Hukum Ahli Madya / Penanggung Jawab Substansi PUU"
    t0.rows[2].cells[2].text = "-"
    t0.rows[3].cells[2].text = "6 November 2026"
    t0.rows[4].cells[2].text = "100.4.4.1/        /PUU"
    t0.rows[5].cells[2].text = "Segera"
    t0.rows[6].cells[2].text = "Satu berkas"
    t0.rows[7].cells[2].text = "Penyampaian Telaahan Yuridis Berita Acara Selesai PAK RPP Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan serta Konsep Nota Dinas Pengantar kepada Direktur Jenderal"

    for r in t0.rows:
        for c in r.cells:
            set_cell_margins(c, top=15, bottom=15, left=35, right=35)
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(9.5)
                    if c == r.cells[2] and r == t0.rows[7]:
                        run.bold = True

    # Bersihkan sisa elemen default setelah Tabel 0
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

    # Isi Batang Tubuh
    add_body_paragraph(
        doc,
        "Menindaklanjuti lembar disposisi Bapak Sekretaris Ditjen tanggal 3 November 2026 (No. Agenda: 0276/Set/PEIPD/2026) "
        "atas Nota Dinas Direktur PEIPD Nomor 000.8/1434/SD.VI/PEIPD perihal Penyampaian Surat Permintaan Paraf pada Berita Acara Selesai PAK "
        "RPP tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan dari Kementerian PPN/Bappenas (Nomor 25871/K/SES/10/2026), "
        "dengan hormat dilaporkan telaahan yuridis sebagai berikut:",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "1.", "Penyelesaian Pembahasan PAK",
        "Rapat PAK penyusunan RPP Perubahan PP No. 39 Tahun 2006 telah dilaksanakan sebanyak 6 (enam) putaran intensif "
        "(23, 25, 29 September serta 1, 15, dan 20 Oktober 2026). Berita Acara Selesai PAK merupakan syarat formal pemrakarsa "
        "mengajukan permohonan harmonisasi ke Kementerian Hukum sesuai Perpres No. 87 Tahun 2014 jo. UU No. 13 Tahun 2022.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "2.", "Pengawalan Kewenangan Daerah (UU 23/2014)",
        "Tim PUU mencermati materi muatan RPP telah mengakomodasi 5 (lima) sikap strategis Ditjen Bina Bangda: "
        "(a) Distribusi Kewenangan: Bappenas pada evaluasi makro nasional, sedangkan evaluasi dokumen perencanaan daerah "
        "(RPJPD/RPJMD/RKPD/Renstra/Renja) tetap pada wewenang Pemda dan pembinaan Kemendagri; "
        "(b) Interoperabilitas SIPD Dalev: Penarikan data kinerja langsung dari basis data SIPD untuk mencegah beban pelaporan ganda (double-entry), "
        "disertai protokol toleransi teknis jaringan; (c) Penerapan MRPN: Penyelarasan Perpres No. 39 Tahun 2023 tanpa membebani APIP daerah; "
        "(d) Keadilan Insentif/Disinsentif: Mematuhi UU No. 1 Tahun 2022 (HKPD) dengan memperhatikan faktor force majeure (TKD) guna mencegah "
        "defensive policy-making; serta (e) Forum Pengendalian Triwulanan lintas sektor.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "3.", "Rekomendasi Tindak Lanjut",
        "Secara yuridis draf Berita Acara Selesai PAK memenuhi kelayakan untuk diparaf Direktur Jenderal Bina Bangda selaku Anggota PAK, "
        "dengan menyertakan catatan penegasan 5 sikap strategis tersebut pada surat jawaban resmi.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_body_paragraph(
        doc,
        "Berkenaan dengan hal tersebut, bersama ini disampaikan konsep Nota Dinas Bapak Sekretaris Ditjen yang ditujukan kepada Bapak Direktur "
        "Jenderal untuk mohon perkenan tanda tangan, serta konsep Surat Jawaban Direktur Jenderal kepada Sestama Bappenas.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_body_paragraph(
        doc,
        "Demikian dilaporkan, mohon perkenan tanda tangan Bapak Sekretaris Ditjen dan arahan lebih lanjut. Terima kasih.",
        line_spacing=1.04, space_after_pt=1.5
    )

    # Tanda Tangan
    add_signature_block_compact(
        doc,
        jabatan="Analis Hukum Ahli Madya,",
        nama="Lady Diana Handayani, MH",
        pangkat="Pembina Tingkat I (IV/b)",
        nip="NIP 19830306 200812 2 001",
        left_indent_in=3.8,
        sig_space_pt=26,
        lead_space_pt=2
    )

    out_file = os.path.join(OUTPUT_DIR, "ND_PUU_ke_Sesditjen_Telaah_PAK_RPP_Dalev_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Berhasil dibuat: {out_file}")


# ==============================================================================
# TIER 2: NOTA DINAS SESDITJEN KE DIRJEN (1 HALAMAN)
# ==============================================================================
def generate_tier_2():
    print("Menyusun Tier 2: ND Sesditjen ke Dirjen (Strict 1-Page)...")
    template_path = "/home/aseps/MCP/storage/templates/naskah_dinas/nota_dinas/master_nd_sesditjen_ke_dirjen.docx"
    doc = docx.Document(template_path)
    enforce_a4_and_margins(doc.sections[0], top_cm=1.4, bottom_cm=0.9, left_cm=2.5, right_cm=2.0)

    # Table 0: Metadata Header (7 Baris)
    t0 = doc.tables[0]
    make_table_borderless(t0)
    t0.rows[0].cells[2].text = "Bapak Direktur Jenderal Bina Pembangunan Daerah"
    t0.rows[1].cells[2].text = "Sekretaris Direktorat Jenderal"
    t0.rows[2].cells[2].text = "6 November 2026"
    t0.rows[3].cells[2].text = "100.4.2/        /Set/Bangda"
    t0.rows[4].cells[2].text = "Segera"
    t0.rows[5].cells[2].text = "Satu berkas"
    t0.rows[6].cells[2].text = "Penyampaian Laporan Hasil Telaahan Berita Acara Selesai PAK RPP Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan dan Konsep Surat Direktur Jenderal kepada Sekretaris Kementerian PPN/Sekretaris Utama Bappenas"

    for r in t0.rows:
        for c in r.cells:
            set_cell_margins(c, top=15, bottom=15, left=35, right=35)
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(9.5)
                    if c == r.cells[2] and r == t0.rows[6]:
                        run.bold = True

    # Bersihkan elemen lama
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

    # Batang Tubuh Manajerial
    add_body_paragraph(
        doc,
        "Menindaklanjuti Nota Dinas Direktur PEIPD Nomor 000.8/1434/SD.VI/PEIPD perihal Penyampaian Surat Permintaan Paraf pada Berita Acara Selesai "
        "PAK RPP tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan atas Surat Sekretaris Kementerian PPN/Sekretaris "
        "Utama Bappenas Nomor 25871/K/SES/10/2026, dengan hormat dilaporkan kepada Bapak Dirjen beberapa hal sebagai berikut:",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "1.", "Penyelesaian Pembahasan PAK",
        "Panitia Antar-Kementerian (PAK) yang ditetapkan melalui Keputusan Menteri PPN/Kepala Bappenas No. KEP.34/M.PPN/HK/03/2026 "
        "telah menyelesaikan pembahasan rancangan perubahan PP No. 39 Tahun 2006 melalui 6 (enam) kali rapat intensif yang dihadiri oleh perwakilan Ditjen Bina Bangda.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "2.", "Pengawalan Substansi Kelembagaan & Otonomi Daerah",
        "Sekretariat Ditjen bersama Dit. PEIPD telah menelaah draf akhir RPP guna mengawal amanat UU No. 23 Tahun 2014, meliputi: "
        "(a) Penegasan batas kewenangan evaluasi makro nasional oleh Bappenas dan evaluasi dokumen perencanaan daerah oleh Kemendagri/Pemda; "
        "(b) Kewajiban integrasi data penilaian daerah secara otomatis melalui modul SIPD Dalev guna mencegah beban pelaporan ganda (double-entry), "
        "disertai toleransi teknis kendala jaringan; (c) Penerapan kerangka Manajemen Risiko Pembangunan Nasional (Perpres No. 39 Tahun 2023) "
        "yang sinergis tanpa membebani APIP daerah; dan (d) Perumusan formula indikator insentif/disinsentif secara terkoordinasi (Tripartit) dengan Kemenkeu "
        "guna mencegah fenomena defensive policy-making di daerah.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_hanging_bullet(
        doc, "3.", "Kesiapan Menuju Harmonisasi",
        "Draf Berita Acara Selesai PAK telah memenuhi syarat formal untuk diparaf oleh Bapak Direktur Jenderal selaku anggota PAK dalam rangka "
        "pengajuan harmonisasi oleh Pemrakarsa ke Kementerian Hukum sesuai Perpres No. 87 Tahun 2014 jo. UU No. 13 Tahun 2022.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_body_paragraph(
        doc,
        "Berkenaan dengan hal tersebut, terlampir disampaikan Berita Acara Selesai PAK serta Konsep Surat Direktur Jenderal Bina Pembangunan "
        "Daerah yang ditujukan kepada Sekretaris Kementerian PPN/Sekretaris Utama Bappenas, untuk mohon perkenan Bapak Dirjen menandatangani.",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_body_paragraph(
        doc,
        "Demikian dilaporkan, mohon perkenan tanda tangan Bapak Dirjen dan arahan lebih lanjut. Terima kasih.",
        line_spacing=1.04, space_after_pt=1.5
    )

    # Tanda Tangan Sesditjen
    add_signature_block_compact(
        doc,
        jabatan="Sekretaris Ditjen Bina Pembangunan Daerah,",
        nama="Drs. Maddaremmeng, M.Si",
        pangkat="Pembina Utama Madya (IV/d)",
        nip="NIP 19700920 199101 1 001",
        left_indent_in=3.8,
        sig_space_pt=26,
        lead_space_pt=2
    )

    out_file = os.path.join(OUTPUT_DIR, "ND_Sesditjen_ke_Dirjen_Telaah_PAK_RPP_Dalev_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Berhasil dibuat: {out_file}")


# ==============================================================================
# TIER 3: SURAT DINAS DIRJEN KE SESTAMA BAPPENAS (SURAT KELUAR RESMI)
# ==============================================================================
def generate_tier_3():
    print("Menyusun Tier 3: Surat Dirjen ke Sestama Bappenas (Canonical Format)...")
    template_path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/keputusan bersama ruang bersama indonesia/Surat Sekretaris ke Kepala Biro Hukum - Masukan SKB RBI.docx"
    doc = docx.Document(template_path)

    sec0 = doc.sections[0]
    enforce_a4_and_margins(sec0, top_cm=3.8, bottom_cm=1.0, left_cm=2.5, right_cm=2.0)

    p0 = doc.paragraphs[0]
    p0_elem = p0._element
    body_elem = doc._body._element

    # Bersihkan paragraf lama, pertahankan p0 (kop drawing) dan sectPr
    elements_to_remove = []
    for child in body_elem:
        if child == p0_elem or child.tag.endswith("sectPr"):
            continue
        elements_to_remove.append(child)
    for elem in elements_to_remove:
        body_elem.remove(elem)

    # Spacer setelah Kop
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(2)
    p_sp.paragraph_format.space_after = Pt(0)

    # Header Surat Dinas Resmi 4 Kolom (Borderless)
    t_header = doc.add_table(rows=5, cols=4)
    t_header.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_header.autofit = False
    make_table_borderless(t_header)

    col_widths = [Pt(61.2), Pt(10.8), Pt(190.0), Pt(190.0)]
    for r in t_header.rows:
        for i, w in enumerate(col_widths):
            r.cells[i].width = w
            set_cell_margins(r.cells[i], top=8, bottom=8, left=12, right=12)

    # Row 0
    t_header.rows[0].cells[0].text = "Nomor"
    t_header.rows[0].cells[1].text = ":"
    t_header.rows[0].cells[2].text = "100.4/        /Bangda"
    t_header.rows[0].cells[3].text = "Jakarta,   November 2026"
    t_header.rows[0].cells[3].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT

    # Row 1
    t_header.rows[1].cells[0].text = "Sifat"
    t_header.rows[1].cells[1].text = ":"
    t_header.rows[1].cells[2].text = "Segera"

    # Row 2
    t_header.rows[2].cells[0].text = "Lampiran"
    t_header.rows[2].cells[1].text = ":"
    t_header.rows[2].cells[2].text = "1 (satu) Berkas"

    # Row 3 (Hal: Merge Col 2 & Col 3)
    t_header.rows[3].cells[0].text = "Hal"
    t_header.rows[3].cells[1].text = ":"
    c_hal = t_header.rows[3].cells[2]
    c_hal.merge(t_header.rows[3].cells[3])
    c_hal.text = "Penyampaian Paraf Berita Acara Selesai PAK Rancangan Peraturan Pemerintah tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan"

    # Row 4 (Tujuan: Merge Col 0, 1, 2)
    c_yth = t_header.rows[4].cells[0]
    c_yth.merge(t_header.rows[4].cells[1])
    c_yth.merge(t_header.rows[4].cells[2])
    c_yth.text = "Yth. Sekretaris Kementerian PPN/Sekretaris Utama Bappenas\n       Jalan Taman Suropati Nomor 2\n       Jakarta 10310"

    # Format Header Table Font
    for r_idx, r in enumerate(t_header.rows):
        for c in r.cells:
            for p in c.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(1)
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(10.0)
                    if r_idx == 3: # Hal
                        run.bold = True

    # Batang Tubuh Surat Dinas
    add_body_paragraph(
        doc,
        "Menindaklanjuti Surat Saudara Nomor 25871/K/SES/10/2026 tanggal 27 Oktober 2026 hal Permintaan Paraf pada Berita Acara Selesai PAK "
        "Rancangan Peraturan Pemerintah tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan, dengan hormat disampaikan hal-hal sebagai berikut:",
        line_spacing=1.05, space_after_pt=2.0
    )

    add_hanging_bullet(
        doc, "1.", "",
        "Kementerian Dalam Negeri menyambut baik penuntasan pembahasan Panitia Antar-Kementerian (PAK) penyusunan Rancangan Peraturan Pemerintah (RPP) "
        "tentang Perubahan atas Peraturan Pemerintah Nomor 39 Tahun 2006 tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan, "
        "serta mendukung kelanjutan tahapan harmonisasi di Kementerian Hukum sesuai amanat Peraturan Presiden Nomor 87 Tahun 2014 jo. Undang-Undang Nomor 13 Tahun 2022.",
        line_spacing=1.05, space_after_pt=2.0
    )

    add_hanging_bullet(
        doc, "2.", "",
        "Terlampir disampaikan 1 (satu) berkas Berita Acara Selesai PAK RPP tentang Tata Cara Pengendalian dan Evaluasi Pelaksanaan Rencana Pembangunan "
        "yang telah dibubuhi paraf persetujuan.",
        line_spacing=1.05, space_after_pt=2.0
    )

    add_hanging_bullet(
        doc, "3.", "",
        "Dalam rangka memastikan keselarasan materi muatan RPP dengan penyelenggaraan urusan pemerintahan konkuren berdasarkan Undang-Undang Nomor 23 "
        "Tahun 2014 tentang Pemerintahan Daerah, Kementerian Dalam Negeri memberikan catatan penegasan sebagai komitmen bersama:",
        line_spacing=1.05, space_after_pt=1.5
    )

    add_sub_bullet(
        doc, "a.", "Distribusi Kewenangan",
        "Kementerian PPN/Bappenas bertanggung jawab atas pengendalian dan evaluasi makro nasional (RPJPN, RPJMN, dan RKP), sedangkan Kementerian Dalam Negeri "
        "bersama Pemerintah Daerah bertanggung jawab atas pembinaan, pengendalian, dan evaluasi dokumen perencanaan daerah (RPJPD, RPJMD, RKPD, serta Renstra dan Renja PD);",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_sub_bullet(
        doc, "b.", "Interoperabilitas SIPD Dalev",
        "Penilaian kepatuhan dan kinerja daerah wajib terintegrasi langsung dengan modul SIPD Dalev guna menghindari kewajiban entri ganda (double-entry), "
        "disertai perumusan protokol toleransi teknis yang berkeadilan bagi daerah dengan kendala infrastruktur digital;",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_sub_bullet(
        doc, "c.", "Manajemen Risiko Pembangunan Nasional (MRPN)",
        "Penyelarasan kerangka MRPN sesuai Perpres Nomor 39 Tahun 2023 difokuskan pada penguatan kapasitas (capacity building) aparatur perencana dan pengawas "
        "daerah tanpa menimbulkan tumpang tindih pengawasan dengan APIP Daerah;",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_sub_bullet(
        doc, "d.", "Skema Insentif dan Disinsentif",
        "Pemberian insentif dan sanksi kinerja wajib mengacu pada Undang-Undang Nomor 1 Tahun 2022 (HKPD) dan Perpres Nomor 42 Tahun 2020, di mana indikator dan "
        "bobot penilaian disusun bersama Kementerian Dalam Negeri dan Kementerian Keuangan dengan mempertimbangkan faktor keadaan kahar (force majeure/TKD) "
        "guna mencegah terjadinya defensive policy-making di daerah; dan",
        line_spacing=1.04, space_after_pt=1.5
    )

    add_sub_bullet(
        doc, "e.", "Forum Pengendalian Triwulanan",
        "Pelaksanaan forum pemantauan triwulanan yang dipimpin Menteri PPN/Kepala Bappenas diarahkan pada identifikasi kendala lintas sektor dan penetapan "
        "tindakan korektif yang konkret.",
        line_spacing=1.04, space_after_pt=2.0
    )

    add_body_paragraph(
        doc,
        "Demikian disampaikan untuk menjadi periksa dan dipergunakan sebagaimana mestinya. Atas perhatian dan kerja sama Saudara, diucapkan terima kasih.",
        line_spacing=1.05, space_after_pt=2.0
    )

    # Blok Tanda Tangan Dirjen (Sesuai Permendagri 1/2023: Tanpa Pangkat/NIP, Huruf Reguler/No Bold)
    p_jab = doc.add_paragraph()
    p_jab.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_jab.paragraph_format.left_indent = Inches(3.8)
    p_jab.paragraph_format.line_spacing = 1.0
    p_jab.paragraph_format.space_before = Pt(3)
    p_jab.paragraph_format.space_after = Pt(30)
    r_jab = p_jab.add_run("Direktur Jenderal\nBina Pembangunan Daerah,")
    format_run(r_jab, "Arial", 10.5, bold=False)

    p_nama = doc.add_paragraph()
    p_nama.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_nama.paragraph_format.left_indent = Inches(3.8)
    p_nama.paragraph_format.line_spacing = 1.0
    p_nama.paragraph_format.space_before = Pt(0)
    p_nama.paragraph_format.space_after = Pt(2)
    r_nama = p_nama.add_run("Dr. Ir. Restuardy Daud, M.Sc.")
    format_run(r_nama, "Arial", 10.5, bold=False)

    # Tembusan Resmi
    p_temb = doc.add_paragraph()
    p_temb.paragraph_format.line_spacing = 1.0
    p_temb.paragraph_format.space_before = Pt(4)
    p_temb.paragraph_format.space_after = Pt(1)
    r_th = p_temb.add_run("Tembusan:")
    format_run(r_th, "Arial", 9.5, bold=True)

    tembusan_items = [
        "1. Bapak Menteri Dalam Negeri (sebagai laporan);",
        "2. Menteri Perencanaan Pembangunan Nasional/Kepala Bappenas;",
        "3. Direktur Jenderal Bina Pembangunan Daerah (sebagai pertinggal)."
    ]
    for item in tembusan_items:
        p_item = doc.add_paragraph()
        p_item.paragraph_format.left_indent = Pt(12)
        p_item.paragraph_format.line_spacing = 1.0
        p_item.paragraph_format.space_before = Pt(0)
        p_item.paragraph_format.space_after = Pt(1)
        r_item = p_item.add_run(item)
        format_run(r_item, "Arial", 9.0)

    out_file = os.path.join(OUTPUT_DIR, "Surat_Dirjen_ke_Sestama_Bappenas_Paraf_BA_PAK_Dalev_2026.docx")
    doc.save(out_file)
    if os.path.exists(WIN_ONEDRIVE_DIR):
        shutil.copy2(out_file, os.path.join(WIN_ONEDRIVE_DIR, os.path.basename(out_file)))
    print(f"Berhasil dibuat: {out_file}")

if __name__ == "__main__":
    generate_tier_1()
    generate_tier_2()
    generate_tier_3()
    print("Semua naskah dinas kaskade 3-tier berhasil dihasilkan secara presisi!")
