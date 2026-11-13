#!/usr/bin/env python3
"""
Generator Nota Dinas PUU ke Sekretaris Ditjen Bina Pembangunan Daerah
Hal: Penyampaian Telaahan Rancangan Keputusan Menteri Dalam Negeri tentang
     Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah (IPPD)

Berbasis Master Template Ditjen Bina Pembangunan Daerah Kemendagri:
storage/templates/naskah_dinas/nota_dinas/master_nd_pengantar_ke_sesditjen.docx
"""

import os
import shutil
import subprocess
import pathlib
import docx
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "storage" / "templates" / "naskah_dinas" / "nota_dinas" / "master_nd_pengantar_ke_sesditjen.docx"
OUTPUT_DIR = ROOT / "storage" / "naskah_dinas_output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DOCX = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_Kepmendagri_IPPD_2026.docx"
OUTPUT_PDF = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_Kepmendagri_IPPD_2026.pdf"

ONEDRIVE_DIR = pathlib.Path("/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Kepmendagri Indeks Perencanaan Pembangunan Daerah")

def set_run_font(run, name="Arial", size_pt=11, bold=False, italic=False, color_rgb=(0, 0, 0)):
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(*color_rgb)
    rPr = run._r.get_or_add_rPr()
    rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>')
    rPr.append(rFonts)

def set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, line_spacing=1.15, first_indent=0.85):
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = line_spacing
    if first_indent:
        p.paragraph_format.first_line_indent = Cm(first_indent)

def build_nota_dinas():
    print(f"Loading template: {TEMPLATE_PATH}")
    doc = docx.Document(str(TEMPLATE_PATH))

    # Set explicit A4 on section
    for s in doc.sections:
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.top_margin = Cm(2.2)
        s.bottom_margin = Cm(0.8)
        s.left_margin = Cm(2.5)
        s.right_margin = Cm(2.0)

    # 1. Update Table 0 (Atribut Nota Dinas)
    t0 = doc.tables[0]
    t0_data = [
        ("Yth.", ":", "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah"),
        ("Dari", ":", "Analis Hukum Ahli Madya"),
        ("Tembusan", ":", "-"),
        ("Tanggal", ":", "13 November 2026"),
        ("Nomor", ":", "100.4.3/        /PUU"),
        ("Sifat", ":", "Segera"),
        ("Lampiran", ":", "Satu berkas"),
        ("Hal", ":", "Penyampaian Telaahan Rancangan Keputusan Menteri Dalam Negeri tentang Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah"),
    ]

    for row_idx, (col0, col1, col2) in enumerate(t0_data):
        row = t0.rows[row_idx]
        for col_idx, text_val in enumerate([col0, col1, col2]):
            cell = row.cells[col_idx]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0.5)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.first_line_indent = Cm(0)
            run = p.add_run(text_val)
            # Bold for labels and hal
            is_bold = (col_idx == 0) or (row_idx == 7 and col_idx == 2)
            set_run_font(run, name="Arial", size_pt=10.5 if row_idx == 7 else 11, bold=is_bold)

    # 2. Inspect and clear body elements from element 8 to the end
    body = doc.element.body
    children = list(body)

    t0_elem = t0._element
    t0_idx = children.index(t0_elem)
    
    for child in children[t0_idx + 1:]:
        body.remove(child)

    # 3. Add Paragraf Pembuka
    p_open = doc.add_paragraph()
    set_para_format(p_open, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2.0, line_spacing=1.02, first_indent=0.85)
    r_open = p_open.add_run(
        "Menindaklanjuti disposisi Sekretaris Direktorat Jenderal tanggal 6 November 2026 "
        "(Nomor Agenda: 1029/Set.Bangda/2026) atas Nota Dinas Kepala Bagian Perencanaan Nomor "
        "100.4.3/769/Prc tanggal 6 November 2026 perihal Permohonan Pengajuan Pedoman Pelaksanaan "
        "Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah, dengan hormat dilaporkan "
        "hal-hal sebagai berikut:"
    )
    set_run_font(r_open, name="Arial", size_pt=10.5)

    # 4. Add Butir 1, 2, 3
    points = [
        "Bagian Perencanaan telah menyusun rancangan Keputusan Menteri Dalam Negeri tentang "
        "Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah (IPPD) "
        "sebagai instrumen pengukuran ketercapaian sasaran strategis Kementerian Dalam Negeri "
        "serta Indikator Kinerja Program (IKP) Direktorat Jenderal Bina Pembangunan Daerah yang "
        "menjadi bagian pembangun Indikator Kinerja Utama (IKU) Indeks Tata Kelola Pemerintahan "
        "Dalam Negeri (ITKPDN).",

        "Bagian Perundang-undangan telah melakukan koordinasi dan pembahasan bersama Bagian "
        "Perencanaan guna mencermati keselarasan substansi, harmonisasi dasar hukum pembentukan, "
        "serta ketepatan rumusan batang tubuh dan manual indikator penilaian agar memenuhi "
        "kaidah pembentukan produk hukum yang tertib dan terukur.",

        "Berdasarkan hasil pencermatan dan pembahasan bersama sebagaimana dimaksud pada angka 2 "
        "(dua), naskah rancangan Keputusan Menteri Dalam Negeri dimaksud secara formil dan "
        "materiil telah memenuhi kaidah pembentukan peraturan perundang-undangan serta siap "
        "untuk diproses lebih lanjut ke tahap penetapan. Uraian rinci hasil penelaahan termuat "
        "dalam Lampiran yang merupakan bagian tidak terpisahkan dari Nota Dinas ini."
    ]

    for idx, text in enumerate(points, 1):
        p_pt = doc.add_paragraph()
        p_pt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_pt.paragraph_format.space_after = Pt(2.0)
        p_pt.paragraph_format.space_before = Pt(0)
        p_pt.paragraph_format.line_spacing = 1.02
        p_pt.paragraph_format.left_indent = Cm(0.85)
        p_pt.paragraph_format.first_line_indent = Cm(-0.85)

        r_num = p_pt.add_run(f"{idx}. ")
        set_run_font(r_num, name="Arial", size_pt=10.5)
        r_txt = p_pt.add_run(text)
        set_run_font(r_txt, name="Arial", size_pt=10.5)

    # 5. Add Paragraf Permohonan
    p_req = doc.add_paragraph()
    set_para_format(p_req, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=2.0, line_spacing=1.02, first_indent=0.85)
    r_req = p_req.add_run(
        "Berkenaan dengan hal tersebut, bersama ini disampaikan konsep Nota Dinas Sekretaris "
        "Direktorat Jenderal kepada Direktur Jenderal Bina Pembangunan Daerah perihal permohonan "
        "penetapan Keputusan Menteri Dalam Negeri dimaksud untuk mohon perkenan tanda tangan "
        "Sekretaris Direktorat Jenderal."
    )
    set_run_font(r_req, name="Arial", size_pt=10.5)

    # 6. Add Paragraf Penutup
    p_close = doc.add_paragraph()
    set_para_format(p_close, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4.0, line_spacing=1.02, first_indent=0.85)
    r_close = p_close.add_run("Demikian dilaporkan, mohon petunjuk dan arahan lebih lanjut.")
    set_run_font(r_close, name="Arial", size_pt=10.5)

    # 7. Add Blok Tanda Tangan
    sig_p1 = doc.add_paragraph()
    sig_p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    sig_p1.paragraph_format.left_indent = Inches(3.6)
    sig_p1.paragraph_format.space_after = Pt(18) # spasi tanda tangan
    sig_p1.paragraph_format.space_before = Pt(0)
    sig_p1.paragraph_format.line_spacing = 1.02
    r_sig_jab = sig_p1.add_run("Analis Hukum Ahli Madya,")
    set_run_font(r_sig_jab, name="Arial", size_pt=10.5)

    sig_p2 = doc.add_paragraph()
    sig_p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
    sig_p2.paragraph_format.left_indent = Inches(3.6)
    sig_p2.paragraph_format.space_after = Pt(2)
    sig_p2.paragraph_format.space_before = Pt(0)
    sig_p2.paragraph_format.line_spacing = 1.15
    r_sig_name = sig_p2.add_run("Lady Diana Handayani, MH")
    set_run_font(r_sig_name, name="Arial", size_pt=11, bold=True)

    sig_p3 = doc.add_paragraph()
    sig_p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
    sig_p3.paragraph_format.left_indent = Inches(3.6)
    sig_p3.paragraph_format.space_after = Pt(2)
    sig_p3.paragraph_format.space_before = Pt(0)
    sig_p3.paragraph_format.line_spacing = 1.15
    r_sig_pangkat = sig_p3.add_run("Pembina Tingkat I (IV/b)")
    set_run_font(r_sig_pangkat, name="Arial", size_pt=11)

    sig_p4 = doc.add_paragraph()
    sig_p4.alignment = WD_ALIGN_PARAGRAPH.LEFT
    sig_p4.paragraph_format.left_indent = Inches(3.6)
    sig_p4.paragraph_format.space_after = Pt(0)
    sig_p4.paragraph_format.space_before = Pt(0)
    sig_p4.paragraph_format.line_spacing = 1.15
    r_sig_nip = sig_p4.add_run("NIP. 19830306 200812 2 001")
    set_run_font(r_sig_nip, name="Arial", size_pt=11)

    # =========================================================================
    # 8. PAGE BREAK UNTUK LAMPIRAN TELAAHAN
    # =========================================================================
    doc.add_page_break()

    # Header Lampiran
    p_lamp_hdr = doc.add_paragraph()
    p_lamp_hdr.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_lamp_hdr.paragraph_format.left_indent = Inches(3.6)
    p_lamp_hdr.paragraph_format.space_after = Pt(2)
    p_lamp_hdr.paragraph_format.space_before = Pt(0)
    p_lamp_hdr.paragraph_format.line_spacing = 1.1
    r_lh1 = p_lamp_hdr.add_run("LAMPIRAN NOTA DINAS\n")
    set_run_font(r_lh1, name="Arial", size_pt=10, bold=True)
    r_lh2 = p_lamp_hdr.add_run("NOMOR   : 100.4.3/        /PUU\nTANGGAL : 13 November 2026")
    set_run_font(r_lh2, name="Arial", size_pt=10)

    # Divider line
    p_div = doc.add_paragraph()
    p_div.paragraph_format.space_after = Pt(14)
    p_div.paragraph_format.space_before = Pt(4)
    r_div = p_div.add_run("=" * 65)
    set_run_font(r_div, name="Arial", size_pt=9, color_rgb=(100, 100, 100))

    # Judul Lampiran
    p_lamp_title = doc.add_paragraph()
    p_lamp_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lamp_title.paragraph_format.space_after = Pt(16)
    p_lamp_title.paragraph_format.space_before = Pt(0)
    p_lamp_title.paragraph_format.line_spacing = 1.15
    
    r_lt1 = p_lamp_title.add_run("TELAAHAN\n")
    set_run_font(r_lt1, name="Arial", size_pt=12, bold=True)
    r_lt2 = p_lamp_title.add_run("RANCANGAN KEPUTUSAN MENTERI DALAM NEGERI\n")
    set_run_font(r_lt2, name="Arial", size_pt=12, bold=True)
    r_lt3 = p_lamp_title.add_run("TENTANG\n")
    set_run_font(r_lt3, name="Arial", size_pt=11, bold=True)
    r_lt4 = p_lamp_title.add_run("PEDOMAN PELAKSANAAN PENGUKURAN DAN PENILAIAN INDEKS PERENCANAAN PEMBANGUNAN DAERAH (IPPD)")
    set_run_font(r_lt4, name="Arial", size_pt=12, bold=True)

    # Sections of Telaahan
    def add_section_header(title_text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(title_text)
        set_run_font(r, name="Arial", size_pt=11, bold=True)

    def add_bullet_item(num_str, text_str, sub_items=None, level=1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        
        indent = 0.85 * level
        p.paragraph_format.left_indent = Cm(indent)
        p.paragraph_format.first_line_indent = Cm(-0.85)

        r_num = p.add_run(f"{num_str} ")
        set_run_font(r_num, name="Arial", size_pt=11)
        r_txt = p.add_run(text_str)
        set_run_font(r_txt, name="Arial", size_pt=11)

        if sub_items:
            for s_num, s_txt in sub_items:
                add_bullet_item(s_num, s_txt, level=level+1)

    # I. UMUM DAN URGENSI REGULASI
    add_section_header("I. UMUM DAN URGENSI REGULASI")
    add_bullet_item("1.", "Direktorat Jenderal Bina Pembangunan Daerah memiliki tugas dan fungsi menyelenggarakan pembinaan dan pengawasan terhadap pelaksanaan urusan pemerintahan daerah di bidang pembangunan daerah, yang merupakan bagian integral dari pencapaian prioritas pembangunan nasional.")
    add_bullet_item("2.", "Berdasarkan Peraturan Menteri Dalam Negeri Nomor 17 Tahun 2025 tentang Rencana Strategis Kementerian Dalam Negeri Tahun 2025–2029, peningkatan kualitas kebijakan, pembinaan, dan evaluasi pembangunan daerah diwujudkan melalui sasaran program (outcome) yang terukur dan akuntabel.")
    add_bullet_item("3.", "Indeks Perencanaan Pembangunan Daerah (IPPD) berkedudukan strategis dalam arsitektur kinerja kementerian:", [
        ("a.", "Sebagai instrumen pembinaan dan pengawasan (Binwas) kualitas dokumen perencanaan pembangunan daerah bagi pemerintah provinsi dan kabupaten/kota se-Indonesia;"),
        ("b.", "Sebagai Indikator Kinerja Program (IKP) Direktorat Jenderal Bina Pembangunan Daerah untuk mencapai target outcome peningkatan kualitas pembangunan daerah; dan"),
        ("c.", "Sebagai salah satu indeks komposit pembangun Indikator Kinerja Utama (IKU) Kementerian Dalam Negeri, yaitu Indeks Tata Kelola Pemerintahan Dalam Negeri (ITKPDN) yang diampu lintas unit kerja eselon I (Ditjen Bina Bangda, Ditjen Otda, Ditjen Bina Keuda, Inspektorat Jenderal, dan BSKDN).")
    ])
    add_bullet_item("4.", "Penetapan pedoman pelaksanaan melalui Keputusan Menteri Dalam Negeri diperlukan sebagai landasan yuridis operasional yang berkekuatan hukum tetap, guna menjamin standarisasi metodologi, transparansi formula penilaian, dan objektivitas verifikasi data.")

    # II. LANDASAN HUKUM PEMBENTUKAN
    add_section_header("II. LANDASAN HUKUM PEMBENTUKAN")
    p_lh_desc = doc.add_paragraph()
    set_para_format(p_lh_desc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4, line_spacing=1.15, first_indent=0.85)
    r_lh_d = p_lh_desc.add_run("Konsiderans Mengingat pada rancangan Keputusan Menteri Dalam Negeri telah memuat hierarki perundang-undangan yang tepat, relevan, dan mutakhir, meliputi:")
    set_run_font(r_lh_d, name="Arial", size_pt=11)

    dasar_hukum = [
        ("1.", "Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah (Lembaran Negara Republik Indonesia Tahun 2014 Nomor 244, Tambahan Lembaran Negara Republik Indonesia Nomor 5587), sebagaimana telah beberapa kali diubah terakhir dengan Undang-Undang Nomor 6 Tahun 2023;"),
        ("2.", "Peraturan Pemerintah Nomor 12 Tahun 2017 tentang Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Daerah (Lembaran Negara Republik Indonesia Tahun 2017 Nomor 73, Tambahan Lembaran Negara Republik Indonesia Nomor 6041);"),
        ("3.", "Peraturan Presiden Nomor 149 Tahun 2024 tentang Kementerian Dalam Negeri (Lembaran Negara Republik Indonesia Tahun 2024 Nomor 345);"),
        ("4.", "Peraturan Menteri Dalam Negeri Nomor 86 Tahun 2017 tentang Tata Cara Perencanaan, Pengendalian dan Evaluasi Pembangunan Daerah, Tata Cara Evaluasi Rancangan Peraturan Daerah tentang Rencana Pembangunan Jangka Panjang Daerah dan Rencana Pembangunan Jangka Menengah Daerah, serta Tata Cara Perubahan Rencana Pembangunan Jangka Menengah Daerah dan Rencana Kerja Pemerintah Daerah (Berita Negara Republik Indonesia Tahun 2017 Nomor 1312);"),
        ("5.", "Peraturan Menteri Dalam Negeri Nomor 17 Tahun 2025 tentang Rencana Strategis Kementerian Dalam Negeri Tahun 2025–2029; dan"),
        ("6.", "Peraturan Menteri Dalam Negeri Nomor 9 Tahun 2025 tentang Organisasi dan Tata Kerja Kementerian Dalam Negeri (Berita Negara Republik Indonesia Tahun 2025 Nomor 333).")
    ]
    for d_num, d_txt in dasar_hukum:
        add_bullet_item(d_num, d_txt)

    # III. HASIL PENCERMATAN ANATOMI BATANG TUBUH
    add_section_header("III. HASIL PENCERMATAN ANATOMI BATANG TUBUH")
    p_bt_desc = doc.add_paragraph()
    set_para_format(p_bt_desc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4, line_spacing=1.15, first_indent=0.85)
    r_bt_d = p_bt_desc.add_run("Batang tubuh rancangan Keputusan Menteri Dalam Negeri diformulasikan secara tertib dan sistematis ke dalam 5 (lima) Diktum keputusan:")
    set_run_font(r_bt_d, name="Arial", size_pt=11)

    diktums = [
        ("1.", "Diktum KESATU: Menetapkan pemberlakuan Indeks Perencanaan Pembangunan Daerah (IPPD) yang dilaksanakan berdasarkan pedoman pengukuran dan penilaian sebagaimana tercantum dalam Lampiran yang merupakan bagian tidak terpisahkan dari Keputusan Menteri."),
        ("2.", "Diktum KEDUA: Menetapkan bahwa IPPD terdiri atas dimensi dan indikator yang masing-masing memiliki bobot penilaian tertentu."),
        ("3.", "Diktum KETIGA: Menegaskan 3 (tiga) fungsi strategis pelaksanaan IPPD:", [
            ("a.", "Sebagai acuan dalam mengukur tingkat keterpaduan antara dokumen perencanaan pembangunan daerah dengan perencanaan nasional maupun antar-level pemerintahan;"),
            ("b.", "Sebagai indeks penyusun Indeks Tata Kelola Pemerintahan Dalam Negeri (ITKPDN) untuk pencapaian Sasaran Strategis Kementerian Dalam Negeri; dan"),
            ("c.", "Sebagai Indikator Kinerja Program (IKP) Direktorat Jenderal Bina Pembangunan Daerah untuk mencapai sasaran program peningkatan kualitas pembangunan daerah.")
        ]),
        ("4.", "Diktum KEEMPAT: Menetapkan klausul pembebanan anggaran pelaksanaan pengukuran IPPD pada Anggaran Pendapatan dan Belanja Negara (APBN) serta sumber dana lain yang sah dan tidak mengikat sesuai peraturan perundang-undangan."),
        ("5.", "Diktum KELIMA: Menetapkan keberlakuan keputusan pada tanggal ditetapkan serta klausul perbaikan hukum apabila di kemudian hari terdapat kekeliruan."),
        ("6.", "Pendelegasian Kewenangan: Rancangan keputusan dirumuskan untuk ditandatangani oleh Direktur Jenderal Bina Pembangunan Daerah atas nama Menteri Dalam Negeri (a.n. Menteri Dalam Negeri), yang telah bersesuaian dengan mandat atribusi pembinaan urusan pembangunan daerah.")
    ]
    for b_num, b_txt, *rest in diktums:
        subs = rest[0] if rest else None
        add_bullet_item(b_num, b_txt, sub_items=subs)

    # IV. HASIL PENCERMATAN METODOLOGI DAN INDIKATOR (LAMPIRAN)
    add_section_header("IV. HASIL PENCERMATAN METODOLOGI DAN INDIKATOR (LAMPIRAN)")
    p_met_desc = doc.add_paragraph()
    set_para_format(p_met_desc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=4, line_spacing=1.15, first_indent=0.85)
    r_met_d = p_met_desc.add_run(
        "Lampiran Keputusan Menteri memuat Pedoman Pelaksanaan dan Manual Indikator IPPD "
        "yang dibangun dengan formula matematis skala 0 sampai dengan 100. Penilaian terbagi "
        "ke dalam 4 (empat) dimensi dengan bobot kumulatif 100%, sebagai berikut:"
    )
    set_run_font(r_met_d, name="Arial", size_pt=11)

    dimensis = [
        ("1.", "Dimensi Keselarasan Dokumen Perencanaan (Bobot 40%): Menilai keterpaduan hierarkis perencanaan melalui 7 (tujuh) subdimensi:", [
            ("a.", "Keselarasan Tujuan dan Sasaran RPJMD dengan RKPD/RKPD Perubahan (bobot sub 15%);"),
            ("b.", "Keselarasan Program RPJMD/Renstra PD dengan RKPD/Renja PD (bobot sub 15%);"),
            ("c.", "Keselarasan target IKU dan IKD antara RPJMD dengan RKPD (bobot sub 15%);"),
            ("d.", "Keselarasan target subkegiatan hasil kesepakatan Rakortekrenbang terhadap RKPD (bobot sub 20%);"),
            ("e.", "Keselarasan Sasaran Makro RKP Nasional dengan RKPD Provinsi (bobot sub 10%);"),
            ("f.", "Keselarasan subkegiatan dan target antara Renstra PD dan Renja PD (bobot sub 10%); dan"),
            ("g.", "Keselarasan nomenklatur dan target IKK antara Renstra PD dan Renja PD (bobot sub 15%).")
        ]),
        ("2.", "Dimensi Kepatuhan Penyelenggaraan Perencanaan (Bobot 25%): Menilai ketaatan pemerintah daerah terhadap tahapan dan jadwal penetapan regulasi sesuai amanat Permendagri Nomor 86 Tahun 2017:", [
            ("a.", "Kepatuhan batas waktu penetapan RKPD (paling lambat 30 Juni tahun n-1) dengan bobot sub 50%; dan"),
            ("b.", "Kepatuhan batas waktu penetapan RKPD Perubahan (paling lambat minggu ke-3 Juli tahun n) dengan bobot sub 50%.")
        ]),
        ("3.", "Dimensi Tingkat Keterisian Data dalam SIPD (Bobot 25%): Menilai implementasi perencanaan berbasis data statistik sektoral yang terkelola dalam SIPD melalui penerbitan Surat Keputusan (SK) Kepala Daerah tentang Penyebarluasan Data Statistik Sektoral Daerah (DSSD) (ada SK bernilai 100, tidak ada bernilai 0)."),
        ("4.", "Dimensi Partisipasi Masyarakat (Bobot 10%): Menilai pelibatan publik sesuai amanat Peraturan Pemerintah Nomor 45 Tahun 2017 tentang Partisipasi Masyarakat:", [
            ("a.", "Ketersediaan regulasi Perda/Perkada tentang partisipasi masyarakat dalam pembangunan daerah (bobot sub 30%); dan"),
            ("b.", "Persentase usulan aspirasi masyarakat yang terakomodir ke dalam dokumen RKPD melalui modul SIPD (bobot sub 70%).")
        ])
    ]
    for dm_num, dm_txt, *rest in dimensis:
        subs = rest[0] if rest else None
        add_bullet_item(dm_num, dm_txt, sub_items=subs)

    # V. SIMPULAN DAN REKOMENDASI
    add_section_header("V. SIMPULAN DAN REKOMENDASI")
    add_bullet_item("1.", "Rancangan Keputusan Menteri Dalam Negeri tentang Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah telah selaras dengan arah kebijakan pembinaan pembangunan daerah nasional, memiliki landasan hukum yang kokoh, serta didukung metodologi penilaian yang objektif, transparan, dan terukur.")
    add_bullet_item("2.", "Berdasarkan pemenuhan aspek formil dan materiil sesuai Undang-Undang Nomor 12 Tahun 2011 jo. Undang-Undang Nomor 13 Tahun 2022 serta Permendagri Nomor 1 Tahun 2023, naskah rancangan Keputusan Menteri Dalam Negeri dimaksud dinyatakan layak untuk diproses penetapannya.")
    add_bullet_item("3.", "Direkomendasikan kepada Sekretaris Direktorat Jenderal untuk menandatangani Nota Dinas pengantar kepada Direktur Jenderal Bina Pembangunan Daerah guna memohon perkenan penandatanganan dan penetapan Keputusan Menteri dimaksud atas nama Menteri Dalam Negeri.")

    # Penutup tanda tangan di akhir lampiran
    p_lamp_space = doc.add_paragraph()
    p_lamp_space.paragraph_format.space_before = Pt(12)
    p_lamp_space.paragraph_format.space_after = Pt(0)

    lsig_p1 = doc.add_paragraph()
    lsig_p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lsig_p1.paragraph_format.left_indent = Inches(3.6)
    lsig_p1.paragraph_format.space_after = Pt(45)
    lsig_p1.paragraph_format.space_before = Pt(0)
    lsig_p1.paragraph_format.line_spacing = 1.15
    r_lsig_jab = lsig_p1.add_run("Analis Hukum Ahli Madya,")
    set_run_font(r_lsig_jab, name="Arial", size_pt=11)

    lsig_p2 = doc.add_paragraph()
    lsig_p2.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lsig_p2.paragraph_format.left_indent = Inches(3.6)
    lsig_p2.paragraph_format.space_after = Pt(2)
    lsig_p2.paragraph_format.space_before = Pt(0)
    lsig_p2.paragraph_format.line_spacing = 1.15
    r_lsig_name = lsig_p2.add_run("Lady Diana Handayani, MH")
    set_run_font(r_lsig_name, name="Arial", size_pt=11, bold=True)

    lsig_p3 = doc.add_paragraph()
    lsig_p3.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lsig_p3.paragraph_format.left_indent = Inches(3.6)
    lsig_p3.paragraph_format.space_after = Pt(2)
    lsig_p3.paragraph_format.space_before = Pt(0)
    lsig_p3.paragraph_format.line_spacing = 1.15
    r_lsig_pangkat = lsig_p3.add_run("Pembina Tingkat I (IV/b)")
    set_run_font(r_lsig_pangkat, name="Arial", size_pt=11)

    lsig_p4 = doc.add_paragraph()
    lsig_p4.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lsig_p4.paragraph_format.left_indent = Inches(3.6)
    lsig_p4.paragraph_format.space_after = Pt(0)
    lsig_p4.paragraph_format.space_before = Pt(0)
    lsig_p4.paragraph_format.line_spacing = 1.15
    r_lsig_nip = lsig_p4.add_run("NIP. 19830306 200812 2 001")
    set_run_font(r_lsig_nip, name="Arial", size_pt=11)

    print(f"Saving DOCX to: {OUTPUT_DOCX}")
    doc.save(str(OUTPUT_DOCX))

    # Also copy to Windows OneDrive folder if available
    if ONEDRIVE_DIR.is_dir():
        onedrive_target = ONEDRIVE_DIR / OUTPUT_DOCX.name
        print(f"Copying DOCX to OneDrive: {onedrive_target}")
        shutil.copy2(str(OUTPUT_DOCX), str(onedrive_target))

    # Convert to PDF using LibreOffice
    print(f"Converting DOCX to PDF via LibreOffice...")
    cmd = [
        "libreoffice",
        "--headless",
        "--convert-to", "pdf",
        "--outdir", str(OUTPUT_DIR),
        str(OUTPUT_DOCX)
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode == 0:
        print(f"PDF generated successfully: {OUTPUT_PDF}")
        if ONEDRIVE_DIR.is_dir():
            onedrive_pdf = ONEDRIVE_DIR / OUTPUT_PDF.name
            shutil.copy2(str(OUTPUT_PDF), str(onedrive_pdf))
            print(f"Copying PDF to OneDrive: {onedrive_pdf}")
    else:
        print(f"PDF conversion warning: {res.stderr}")

if __name__ == "__main__":
    build_nota_dinas()
