#!/usr/bin/env python3
"""
Script untuk membuat 2 dokumen draft:
1. Draft Nota Dinas Pengantar Substansi PUU ke Sekretaris Ditjen Bina Bangda
2. Draft Surat Sekretaris Ditjen ke Kepala Biro Hukum Kemendagri beserta Lampiran Matriks Masukan

Folder output:
/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/keputusan bersama ruang bersama indonesia/
"""

import os
import shutil
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

BASE_DIR = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026"
TEMPLATE_DIR = os.path.join(BASE_DIR, "master surat")
OUTPUT_DIR = os.path.join(BASE_DIR, "keputusan bersama ruang bersama indonesia")

ND_TEMPLATE = os.path.join(TEMPLATE_DIR, "Nota Dinas Pengantar ke Sekretaris Direktorat Jenderal Bina Pembangunan Daerah.docx")
SURAT_TEMPLATE = os.path.join(TEMPLATE_DIR, "Surat Dinas Sekretaros ke kemeterian atau komponen lain.docx")

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_shading(cell, color_hex):
    shading_xml = f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{color_hex}"/>'
    cell._tc.get_or_add_tcPr().append(parse_xml(shading_xml))

def set_cell_border(cell, **kwargs):
    """
    kwargs: top, bottom, left, right
    values: {"val": "single", "sz": "4", "space": "0", "color": "D3D3D3"}
    """
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement('w:tcBorders')
    for edge, border_args in kwargs.items():
        edge_data = OxmlElement(f'w:{edge}')
        for key, val in border_args.items():
            edge_data.set(qn(f'w:{key}'), str(val))
        tcBorders.append(edge_data)
    tcPr.append(tcBorders)

def create_nota_dinas():
    print("Membuat Draft Nota Dinas Pengantar Substansi PUU ke Sekretaris...")
    out_path = os.path.join(OUTPUT_DIR, "Draft Nota Dinas Pengantar PUU ke Sekretaris - SKB Ruang Bersama Indonesia.docx")
    shutil.copy2(ND_TEMPLATE, out_path)
    
    doc = docx.Document(out_path)
    
    # 1. Update Table 0 (Atribut Nota Dinas)
    table0 = doc.tables[0]
    # R0: Yth.
    # R1: Dari
    # R2: Tembusan
    # R3: Tanggal
    # R4: Nomor
    # R5: Sifat
    # R6: Lampiran
    # R7: Hal
    
    # Check rows
    for r in table0.rows:
        label = r.cells[0].text.strip()
        if "Tanggal" in label:
            r.cells[2].text = "4 September 2026"
            for p in r.cells[2].paragraphs:
                p.style.font.name = "Arial"
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(11)
        elif "Nomor" in label:
            r.cells[2].text = "100.4.4.1/        /PUU"
            for p in r.cells[2].paragraphs:
                p.style.font.name = "Arial"
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(11)
        elif "Hal" in label:
            r.cells[2].text = "Penyampaian Masukan Terhadap Rancangan Keputusan Bersama tentang Ruang Bersama Indonesia untuk Pemberdayaan Perempuan dan Perlindungan Anak"
            for p in r.cells[2].paragraphs:
                p.style.font.name = "Arial"
                for run in p.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(11)
                    run.bold = True

    # Check if there is Table 1 (ND Ses ke Dirjen di template lama) - remove if present
    if len(doc.tables) > 1:
        tbl1 = doc.tables[1]
        p_elem = tbl1._element.getparent()
        p_elem.remove(tbl1._element)

    # Let's inspect paragraphs to find where the content starts and ends
    # We want to keep Kop Surat (p0-p4) and "NOTA DINAS" (p5) and separator line (p6)
    # Then replace text body paragraphs before signature
    
    start_body_idx = None
    sig_start_idx = None
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if "Menindaklanjuti disposisi" in t:
            start_body_idx = i
            break
            
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if "Analis Hukum Ahli Madya" in t:
            sig_start_idx = i
            break
            
    print(f"Index body: {start_body_idx} s.d. {sig_start_idx}")
    
    # Body texts to insert
    body_paragraphs = [
        "Menindaklanjuti disposisi Bapak Sekretaris Ditjen atas Nota Dinas Direktur Sinkronisasi Urusan Pemerintahan Daerah IV Nomor 400.2/5410/Dit-SUPD IV tanggal 2 September 2026 Hal Penyampaian Masukan Rancangan Keputusan Bersama Ruang Bersama Indonesia, terkait Surat Kepala Biro Hukum Kementerian Dalam Negeri Nomor 100.4.3/1794/Biro Hukum tanggal 28 Agustus 2026 Hal Permohonan Persetujuan/Masukan Tertulis Rancangan Keputusan Bersama, bersama ini kami laporkan beberapa hal sebagai berikut:",
        
        "1. Kementerian Pemberdayaan Perempuan dan Perlindungan Anak melalui Surat Plt. Sekretaris Kementerian Nomor B-131/Setmen.Birohk/KL.01/08/2026 tanggal 7 Agustus 2026 Hal Permohonan Persetujuan Rancangan SKB RBI, menyampaikan bahwa telah disepakati naskah Draft Keputusan Bersama antara Menteri PPPA, Mendagri, dan Mendes PDT tentang Ruang Bersama Indonesia (RBI) untuk Pemberdayaan Perempuan dan Perlindungan Anak, serta memohon persetujuan resmi (paraf/persetujuan administratif) atas Naskah Rancangan Keputusan Bersama dimaksud guna penyiapan penandatanganan definitif oleh para Menteri.",
        
        "2. Kepala Biro Hukum Kementerian Dalam Negeri melalui Surat Nomor 100.4.3/1794/Biro Hukum tanggal 28 Agustus 2026 Hal Permohonan Persetujuan/Masukan Tertulis Rancangan Keputusan Bersama, meminta pertimbangan dan masukan tertulis dari Ditjen Bina Pembangunan Daerah terhadap muatan rancangan SKB dimaksud.",
        
        "3. Direktorat Sinkronisasi Urusan Pemerintahan Daerah IV melalui Nota Dinas Nomor 400.2/5410/Dit-SUPD IV tanggal 2 September 2026 telah menyiapkan telaahan dan masukan teknis substantif, yang selanjutnya melalui lembar disposisi Bapak Sekretaris Ditjen tanggal 3 September 2026 diarahkan kepada Koordinator pada Bagian Perundang-Undangan untuk diproses lebih lanjut.",
        
        "4. Bagian Perundang-Undangan Ditjen Bina Pembangunan Daerah telah melakukan pencermatan regulasi dan penyelarasan tata draft peraturan perundang-undangan (legal drafting) bersama Dit. SUPD IV terhadap substansi naskah Rancangan Keputusan Bersama tersebut, dengan pokok-pokok masukan penyempurnaan sebagai berikut:\n"
        "   a. Diktum KETIGA (Peran Menteri PPPA): Menyelaraskan rumusan peran pada huruf a dan b menjadi kata kerja aktif ('menyusun dan menetapkan kebijakan RBI' serta 'menyusun dan menyebarluaskan materi komunikasi, informasi, dan edukasi terkait RBI') sesuai kaidah legal drafting baku;\n"
        "   b. Diktum KEEMPAT (Peran Menteri Dalam Negeri): Menghapus frasa 'berdasarkan kemampuan fiskal daerah' pada huruf a, sehingga peran Kemendagri mendorong pemerintah daerah provinsi, kabupaten/kota, dan desa dalam penyelenggaraan RBI terlaksana melalui kebijakan dan program daerah secara utuh dan berkelanjutan;\n"
        "   c. Diktum KELIMA (Peran Mendes PDT): Pada huruf e, mengusulkan perubahan indikator 'Indeks Pembangunan Manusia (IPM)' menjadi 'Indeks Modal Manusia (IMM)' dalam penyesuaian pendekatan afirmasi pemberdayaan perempuan di daerah tertinggal sesuai indikator pembangunan desa terkini;\n"
        "   d. Diktum KEENAM (Tujuan RBI): Pada huruf a, menambahkan nomenklatur 'hak perempuan', sehingga berbunyi 'mengintegrasikan perspektif gender dan pendekatan berbasis hak perempuan dan hak anak dalam kebijakan, perencanaan, penganggaran, serta pelaksanaan pembangunan desa dan kelurahan...';\n"
        "   e. Diktum KESEPULUH (Pendanaan): Memastikan ketegasan dasar pendanaan pelaksanaan keputusan bersama bersumber dari APBN, APBD, APBDesa, serta sumber lain yang sah dan tidak mengikat sesuai peraturan perundang-undangan.",
        
        "5. Berkenaan dengan hal tersebut di atas, bersama ini kami sampaikan konsep Surat Bapak Sekretaris Ditjen Bina Pembangunan Daerah yang ditujukan kepada Kepala Biro Hukum Kementerian Dalam Negeri beserta Lampiran Matriks Masukan untuk mohon perkenan tanda tangan Bapak Sekretaris Ditjen.",
        
        "Demikian kami laporkan, mohon arahan dan perkenan Bapak Sekretaris Ditjen lebih lanjut."
    ]
    
    # Replace paragraphs between start_body_idx and sig_start_idx
    if start_body_idx is not None and sig_start_idx is not None:
        # We will reuse the first paragraph, update others, and remove surplus paragraphs
        p_slice = doc.paragraphs[start_body_idx:sig_start_idx]
        
        # Modify first paragraph
        p_slice[0].text = body_paragraphs[0]
        p_slice[0].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_slice[0].paragraph_format.first_line_indent = Pt(36.0)
        p_slice[0].paragraph_format.line_spacing = 1.15
        p_slice[0].paragraph_format.space_after = Pt(6)
        for r in p_slice[0].runs:
            r.font.name = "Arial"
            r.font.size = Pt(11)
            
        # Insert remaining paragraphs after p_slice[0]
        curr_p = p_slice[0]
        for b_text in body_paragraphs[1:]:
            new_p = curr_p.insert_paragraph_before() # we will swap or insert properly
            new_p.text = b_text
            new_p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            new_p.paragraph_format.first_line_indent = Pt(36.0) if not b_text.startswith("Demikian") else Pt(36.0)
            new_p.paragraph_format.line_spacing = 1.15
            new_p.paragraph_format.space_after = Pt(6)
            for r in new_p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        
        # Now remove original surplus paragraphs (from index 1 to len(p_slice)-1)
        for p_to_del in p_slice[1:]:
            p_elem = p_to_del._element
            p_elem.getparent().remove(p_elem)
            
        # Clean any extra paragraphs after signature (e.g. leftover from template's 2nd memo)
        # Find signature block
        sig_idx_new = None
        for i, p in enumerate(doc.paragraphs):
            if "Lady Diana Handayani" in p.text:
                sig_idx_new = i
                break
        if sig_idx_new is not None:
            # Delete any paragraphs after NIP (sig_idx_new + 2)
            to_delete = doc.paragraphs[sig_idx_new + 3:]
            for p in to_delete:
                p._element.getparent().remove(p._element)

    doc.save(out_path)
    print(f"Berhasil menyimpan: {out_path}")


def create_surat_sekretaris():
    print("Membuat Draft Surat Sekretaris ke Kepala Biro Hukum beserta Lampiran Matriks...")
    out_path = os.path.join(OUTPUT_DIR, "Draft Surat Sekretaris ke Kepala Biro Hukum - Masukan SKB RBI.docx")
    shutil.copy2(SURAT_TEMPLATE, out_path)
    
    doc = docx.Document(out_path)
    
    # Let's inspect paragraphs of Surat template
    # P4: Agustus 2026 -> 4 September 2026
    # P7: Nomor : -> Nomor : 100.4.3/7337/Bangda (atau 100.4.3/        /Bangda)
    # P8: Sifat : Segera
    # P9: Lampiran : Satu Berkas
    # P10: Hal : Penyampaian Masukan Rancangan Keputusan Bersama tentang Ruang Bersama Indonesia untuk Pemberdayaan Perempuan dan Perlindungan Anak
    # P13: Yth. Kepala Biro Hukum Kementerian Dalam Negeri \n di \n Jakarta
    # P16: Isi alinea 1
    # P17: Isi alinea 2
    # P18: Demikian disampaikan...
    # P20: Sekretaris Ditjen Bina Pembangunan Daerah
    # P24: Drs. Maddaremmeng, M. Si
    # P25: Pembina Utama Madya (IV/d)
    # P26: NIP 197009201991011001
    
    for p in doc.paragraphs:
        t = p.text.strip()
        if "Agustus 2026" in t or "September 2026" in t:
            p.text = "        September 2026"
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif t.startswith("Nomor"):
            p.text = "Nomor       :   100.4.3/        /Bangda"
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif t.startswith("Sifat"):
            p.text = "Sifat       :   Segera"
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif t.startswith("Lampiran"):
            p.text = "Lampiran    :   Satu Berkas"
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif t.startswith("Hal"):
            p.text = "Hal         :   Penyampaian Masukan Rancangan Keputusan Bersama tentang Ruang Bersama Indonesia untuk Pemberdayaan Perempuan dan Perlindungan Anak"
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
                r.bold = True
        elif "Kepala Badan PPSDMP" in t or "Kepala Biro Hukum" in t or t.startswith("Yth."):
            p.text = "Yth.  Kepala Biro Hukum Kementerian Dalam Negeri\n          di -\n              Jakarta"
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif "Menindaklanjuti Surat" in t:
            p.text = "        Menindaklanjuti Surat Kepala Biro Hukum Kementerian Dalam Negeri Nomor 100.4.3/1794/Biro Hukum tanggal 28 Agustus 2026 Hal Permohonan Persetujuan/Masukan Tertulis Rancangan Keputusan Bersama, bersama ini disampaikan masukan Direktorat Jenderal Bina Pembangunan Daerah terhadap Rancangan Keputusan Bersama Menteri Pemberdayaan Perempuan dan Perlindungan Anak, Menteri Dalam Negeri, dan Menteri Desa dan Pembangunan Daerah Tertinggal tentang Ruang Bersama Indonesia untuk Pemberdayaan Perempuan dan Perlindungan Anak, sebagaimana matriks terlampir."
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Pt(36.0)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(6)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif "Terhadap Rancangan Surat Edaran" in t or "Demikian disampaikan" in t:
            if "Terhadap Rancangan" in t:
                # We can replace this paragraph with Demikian disampaikan
                p.text = "        Demikian disampaikan, untuk dapat ditindaklanjuti sebagaimana mestinya."
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.first_line_indent = Pt(36.0)
                p.paragraph_format.line_spacing = 1.15
                p.paragraph_format.space_after = Pt(12)
                for r in p.runs:
                    r.font.name = "Arial"
                    r.font.size = Pt(11)
            elif "Demikian disampaikan" in t:
                # Remove duplicate closing paragraph
                p.text = ""
        elif "Sekretaris Ditjen Bina Pembangunan Daerah" in t:
            p.paragraph_format.left_indent = Pt(252.0)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif "Drs. Maddaremmeng" in t:
            p.text = "Drs. Maddaremmeng, M.Si"
            p.paragraph_format.left_indent = Pt(252.0)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
                r.bold = True
                r.underline = True
        elif "Pembina Utama Madya" in t:
            p.paragraph_format.left_indent = Pt(252.0)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)
        elif "NIP 19700920" in t:
            p.text = "NIP 19700920 199101 1 001"
            p.paragraph_format.left_indent = Pt(252.0)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(11)

    # Tambahkan Tembusan di bawah tanda tangan jika belum ada
    tembusan_p = doc.add_paragraph()
    tembusan_p.paragraph_format.space_before = Pt(12)
    tembusan_p.paragraph_format.line_spacing = 1.15
    r_tmb = tembusan_p.add_run("Tembusan:\nDirektur Jenderal Bina Pembangunan Daerah Kementerian Dalam Negeri.")
    r_tmb.font.name = "Arial"
    r_tmb.font.size = Pt(10)

    # --- TAMBAHKAN PAGE BREAK UNTUK LAMPIRAN MATRIKS ---
    doc.add_page_break()

    # Heading Lampiran
    p_lamp_title = doc.add_paragraph()
    p_lamp_title.paragraph_format.space_after = Pt(12)
    p_lamp_title.paragraph_format.line_spacing = 1.15
    
    r1 = p_lamp_title.add_run("LAMPIRAN SURAT SEKRETARIS DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH\n")
    r1.bold = True
    r1.font.name = "Arial"
    r1.font.size = Pt(10)
    
    r2 = p_lamp_title.add_run("NOMOR     : 100.4.3/        /Bangda\n")
    r2.font.name = "Arial"
    r2.font.size = Pt(10)
    
    r3 = p_lamp_title.add_run("TANGGAL  :         September 2026\n\n")
    r3.font.name = "Arial"
    r3.font.size = Pt(10)
    
    r4 = p_lamp_title.add_run("MASUKAN TERHADAP RANCANGAN KEPUTUSAN BERSAMA MENTERI PEMBERDAYAAN PEREMPUAN DAN PERLINDUNGAN ANAK, MENTERI DALAM NEGERI, DAN MENTERI DESA DAN PEMBANGUNAN DAERAH TERTINGGAL TENTANG RUANG BERSAMA INDONESIA UNTUK PEMBERDAYAAN PEREMPUAN DAN PERLINDUNGAN ANAK")
    r4.bold = True
    r4.font.name = "Arial"
    r4.font.size = Pt(10)
    p_lamp_title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # TABEL MATRIKS MASUKAN (4 Kolom: No, Semula, Menjadi, Keterangan)
    # Lebar kolom: No (0.5 in), Semula (2.5 in), Menjadi (2.5 in), Keterangan (1.5 in)
    matriks_data = [
        (
            "1.",
            "Diktum KETIGA\nMenteri Pemberdayaan Perempuan dan Perlindungan Anak sebagaimana dimaksud dalam Diktum KEDUA huruf a memiliki peran sebagai berikut:\na. penyusunan dan penetapan kebijakan RBI;\nb. penyusunan dan penyebarluasan materi komunikasi, informasi, dan edukasi terkait RBI;",
            "Diktum KETIGA\nMenteri Pemberdayaan Perempuan dan Perlindungan Anak sebagaimana dimaksud dalam Diktum KEDUA huruf a memiliki peran sebagai berikut:\na. menyusun dan menetapkan kebijakan RBI;\nb. menyusun dan menyebarluaskan materi komunikasi, informasi, dan edukasi terkait RBI;",
            "Diktum KETIGA huruf a dan b disesuaikan menggunakan kata kerja aktif sesuai kaidah tata bahasa perundang-undangan."
        ),
        (
            "2.",
            "Diktum KEEMPAT\nMenteri Dalam Negeri sebagaimana dimaksud dalam Diktum KEDUA huruf b memiliki peran sebagai berikut:\na. mendorong pemerintah daerah provinsi, pemerintah daerah kabupaten/kota, dan pemerintah desa untuk mendukung penyelenggaraan RBI melalui kebijakan dan program daerah berdasarkan kemampuan fiskal daerah;",
            "Diktum KEEMPAT\nMenteri Dalam Negeri sebagaimana dimaksud dalam Diktum KEDUA huruf b memiliki peran sebagai berikut:\na. mendorong pemerintah daerah provinsi, pemerintah daerah kabupaten/kota, dan pemerintah desa untuk mendukung penyelenggaraan RBI melalui kebijakan dan program daerah;",
            "Diktum KEEMPAT huruf a: Dihapus nomenklatur 'berdasarkan kemampuan fiskal daerah' agar dukungan kebijakan dan program daerah dapat dilaksanakan secara optimal tanpa pembatasan yang melemahkan peran daerah."
        ),
        (
            "3.",
            "Diktum KELIMA\nMenteri Desa dan Pembangunan Daerah Tertinggal sebagaimana dimaksud dalam Diktum KEDUA huruf c memiliki peran sebagai berikut:\n...\ne. pemberian afirmasi dalam penyelenggaraan RBI di Daerah Tertinggal melalui penyesuaian pendekatan dan standar pemberdayaan perempuan, dengan mempertimbangkan kondisi objektif capaian Dimensi Sumber Daya Manusia berdasarkan Indeks Pembangunan Manusia (IPM), Persentase Penduduk Miskin (PPM), dan Indeks Desa (ID).",
            "Diktum KELIMA\nMenteri Desa dan Pembangunan Daerah Tertinggal sebagaimana dimaksud dalam Diktum KEDUA huruf c memiliki peran sebagai berikut:\n...\ne. pemberian afirmasi dalam penyelenggaraan RBI di Daerah Tertinggal melalui penyesuaian pendekatan dan standar pemberdayaan perempuan, dengan mempertimbangkan kondisi objektif capaian Dimensi Sumber Daya Manusia berdasarkan Indeks Modal Manusia (IMM), Persentase Penduduk Miskin (PPM), dan Indeks Desa (ID).",
            "Diktum KELIMA huruf e: Indikator 'Indeks Pembangunan Manusia (IPM)' diubah menjadi 'Indeks Modal Manusia (IMM)' untuk menyelaraskan dengan indikator pengukuran kualitas SDM pada kementerian teknis terkini."
        ),
        (
            "4.",
            "Diktum KEENAM\nRBI sebagaimana dimaksud dalam Diktum KESATU bertujuan:\na. mengintegrasikan perspektif gender dan pendekatan berbasis hak anak dalam kebijakan, perencanaan, penganggaran, serta pelaksanaan pembangunan desa dan kelurahan dalam rangka pemberdayaan dan perlindungan hak perempuan serta pemenuhan hak anak dan perlindungan khusus anak;",
            "Diktum KEENAM\nRBI sebagaimana dimaksud dalam Diktum KESATU bertujuan:\na. mengintegrasikan perspektif gender dan pendekatan berbasis hak perempuan dan hak anak dalam kebijakan, perencanaan, penganggaran, serta pelaksanaan pembangunan desa dan kelurahan dalam rangka pemberdayaan dan perlindungan hak perempuan serta pemenuhan hak anak dan perlindungan khusus anak;",
            "Diktum KEENAM huruf a: Ditambahkan nomenklatur 'hak perempuan' agar komprehensif mencakup perlindungan dan pemenuhan hak bagi perempuan maupun anak."
        ),
        (
            "5.",
            "Diktum KESEPULUH\nPendanaan pelaksanaan Keputusan Bersama ini bersumber dari:\na. anggaran pendapatan dan belanja negara;\nb. anggaran pendapatan dan belanja daerah;\nc. anggaran pendapatan dan belanja desa; dan\nd. sumber lain yang sah dan tidak mengikat sesuai dengan ketentuan peraturan perundang-undangan.",
            "Diktum KESEPULUH\nPendanaan pelaksanaan Keputusan Bersama ini bersumber dari:\na. anggaran pendapatan dan belanja negara;\nb. anggaran pendapatan dan belanja daerah;\nc. anggaran pendapatan dan belanja desa; dan\nd. sumber lain yang sah dan tidak mengikat sesuai dengan ketentuan peraturan perundang-undangan.",
            "Tetap dipertahankan dengan penegasan komitmen pendanaan bersama antar tingkatan pemerintahan sesuai peraturan perundang-undangan."
        )
    ]

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    col_widths = [Inches(0.5), Inches(2.3), Inches(2.3), Inches(1.8)]
    headers = ["No.", "Semula", "Menjadi", "Keterangan"]

    # Header Row
    hdr_cells = table.rows[0].cells
    for i, title in enumerate(headers):
        hdr_cells[i].text = title
        hdr_cells[i].width = col_widths[i]
        set_cell_shading(hdr_cells[i], "F2F2F2")
        set_cell_margins(hdr_cells[i], top=120, bottom=120, left=120, right=120)
        set_cell_border(hdr_cells[i], 
                        top={"val": "single", "sz": "6", "space": "0", "color": "000000"},
                        bottom={"val": "single", "sz": "6", "space": "0", "color": "000000"},
                        left={"val": "none"}, right={"val": "none"})
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.font.name = "Arial"
            r.font.size = Pt(10)
            r.bold = True

    # Data Rows
    for item in matriks_data:
        row_cells = table.add_row().cells
        for col_idx in range(4):
            row_cells[col_idx].text = item[col_idx]
            row_cells[col_idx].width = col_widths[col_idx]
            set_cell_margins(row_cells[col_idx], top=100, bottom=100, left=120, right=120)
            set_cell_border(row_cells[col_idx],
                            top={"val": "single", "sz": "4", "space": "0", "color": "D3D3D3"},
                            bottom={"val": "single", "sz": "4", "space": "0", "color": "D3D3D3"},
                            left={"val": "none"}, right={"val": "none"})
            p = row_cells[col_idx].paragraphs[0]
            p.paragraph_format.line_spacing = 1.15
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if col_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(9.5)

    # Signature Block di akhir lampiran
    p_space = doc.add_paragraph()
    p_space.paragraph_format.space_before = Pt(18)
    
    p_sig = doc.add_paragraph()
    p_sig.paragraph_format.left_indent = Pt(252.0)
    p_sig.paragraph_format.line_spacing = 1.15
    
    r_s1 = p_sig.add_run("Sekretaris Direktorat Jenderal\nBina Pembangunan Daerah,\n\n\n\n\n")
    r_s1.font.name = "Arial"
    r_s1.font.size = Pt(11)
    
    r_s2 = p_sig.add_run("Drs. Maddaremmeng, M.Si\n")
    r_s2.font.name = "Arial"
    r_s2.font.size = Pt(11)
    r_s2.bold = True
    r_s2.underline = True
    
    r_s3 = p_sig.add_run("Pembina Utama Madya (IV/d)\nNIP 19700920 199101 1 001")
    r_s3.font.name = "Arial"
    r_s3.font.size = Pt(11)

    doc.save(out_path)
    print(f"Berhasil menyimpan: {out_path}")

if __name__ == "__main__":
    create_nota_dinas()
    create_surat_sekretaris()
    print("Semua proses selesai!")
