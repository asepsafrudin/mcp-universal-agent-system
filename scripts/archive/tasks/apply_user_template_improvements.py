#!/usr/bin/env python3
"""
Memperbarui naskah dinas telaahan PUU berdasarkan template patokan baru yang telah diatur pengguna:
1. Menghapus pola "Frasa: Kalimat" (titik dua pseudo-label) menjadi kalimat birokrasi utuh mengalir.
2. Menghapus tanda kurung "(kata-kata)" yang berlebihan / tidak perlu.
3. Memastikan font Arial 12pt, menghapus bold yang tidak perlu, dan mempertahankan nested indentasi bawaan Word.
4. Menyimpan ke OneDrive dan workspace, serta mengonversi ke PDF via LibreOffice.
"""

import pathlib
import shutil
import subprocess
import docx
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "storage" / "templates" / "naskah_dinas" / "nota_dinas" / "master_nd_telaahan_gold_standard_2026.docx"
OUTPUT_DIR = ROOT / "storage" / "naskah_dinas_output"
OUTPUT_DOCX = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_Kepmendagri_IPPD_2026.docx"
OUTPUT_PDF = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_Kepmendagri_IPPD_2026.pdf"
ONEDRIVE_DIR = pathlib.Path("/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Kepmendagri Indeks Perencanaan Pembangunan Daerah")

REPLACEMENTS = {
    5: "1. Bagian Perencanaan telah menyusun rancangan Keputusan Menteri Dalam Negeri tentang Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah sebagai instrumen pengukuran ketercapaian sasaran strategis Kementerian Dalam Negeri serta Indikator Kinerja Program Direktorat Jenderal Bina Pembangunan Daerah yang menjadi bagian pembangun Indikator Kinerja Utama Indeks Tata Kelola Pemerintahan Dalam Negeri.",
    7: "3. Berdasarkan hasil pencermatan dan pembahasan bersama sebagaimana dimaksud pada angka 2, naskah rancangan Keputusan Menteri Dalam Negeri dimaksud secara formil dan materiil telah memenuhi kaidah pembentukan peraturan perundang-undangan serta siap untuk diproses lebih lanjut ke tahap penetapan. Uraian rinci hasil penelaahan termuat dalam Lampiran yang merupakan bagian tidak terpisahkan dari Nota Dinas ini.",
    19: "TELAAHAN\nRANCANGAN KEPUTUSAN MENTERI DALAM NEGERI\nTENTANG\nPEDOMAN PELAKSANAAN PENGUKURAN DAN PENILAIAN INDEKS PERENCANAAN PEMBANGUNAN DAERAH",
    23: "Berdasarkan Peraturan Menteri Dalam Negeri Nomor 17 Tahun 2025 tentang Rencana Strategis Kementerian Dalam Negeri Tahun 2025–2029, peningkatan kualitas kebijakan, pembinaan, dan evaluasi pembangunan daerah diwujudkan melalui sasaran program hasil yang terukur dan akuntabel.",
    24: "Indeks Perencanaan Pembangunan Daerah berkedudukan strategis dalam arsitektur kinerja kementerian, meliputi:",
    25: "sebagai instrumen pembinaan dan pengawasan kualitas dokumen perencanaan pembangunan daerah bagi pemerintah provinsi dan kabupaten/kota se-Indonesia;",
    26: "sebagai Indikator Kinerja Program Direktorat Jenderal Bina Pembangunan Daerah untuk mencapai target peningkatan kualitas pembangunan daerah; dan",
    27: "sebagai salah satu indeks komposit pembangun Indikator Kinerja Utama Kementerian Dalam Negeri yaitu Indeks Tata Kelola Pemerintahan Dalam Negeri yang diampu bersama unit kerja eselon I terkait.",
    28: "Penetapan pedoman pelaksanaan melalui Keputusan Menteri Dalam Negeri diperlukan sebagai landasan yuridis operasional yang berkekuatan hukum tetap guna menjamin standardisasi metodologi, transparansi formula penilaian, dan objektivitas verifikasi data.",
    30: "Konsiderans Mengingat pada rancangan Keputusan Menteri Dalam Negeri telah memuat hierarki peraturan perundang-undangan yang tepat, relevan, dan mutakhir, meliputi:",
    31: "Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah sebagaimana telah beberapa kali diubah terakhir dengan Undang-Undang Nomor 6 Tahun 2023 tentang Penetapan Peraturan Pemerintah Pengganti Undang-Undang Nomor 2 Tahun 2022 tentang Cipta Kerja Menjadi Undang-Undang;",
    32: "Peraturan Pemerintah Nomor 12 Tahun 2017 tentang Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Daerah;",
    33: "Peraturan Presiden Nomor 149 Tahun 2024 tentang Kementerian Dalam Negeri;",
    34: "Peraturan Menteri Dalam Negeri Nomor 86 Tahun 2017 tentang Tata Cara Perencanaan, Pengendalian dan Evaluasi Pembangunan Daerah, Tata Cara Evaluasi Rancangan Peraturan Daerah tentang Rencana Pembangunan Jangka Panjang Daerah dan Rencana Pembangunan Jangka Menengah Daerah, serta Tata Cara Perubahan Rencana Pembangunan Jangka Menengah Daerah dan Rencana Kerja Pemerintah Daerah;",
    35: "Peraturan Menteri Dalam Negeri Nomor 17 Tahun 2025 tentang Rencana Strategis Kementerian Dalam Negeri Tahun 2025–2029; dan",
    36: "Peraturan Menteri Dalam Negeri Nomor 9 Tahun 2025 tentang Organisasi dan Tata Kerja Kementerian Dalam Negeri.",
    38: "Batang tubuh rancangan Keputusan Menteri Dalam Negeri diformulasikan secara tertib dan sistematis ke dalam lima Diktum keputusan, dengan rincian sebagai berikut:",
    39: "Diktum KESATU menetapkan pemberlakuan Indeks Perencanaan Pembangunan Daerah yang dilaksanakan berdasarkan pedoman pengukuran dan penilaian sebagaimana tercantum dalam Lampiran yang merupakan bagian tidak terpisahkan dari Keputusan Menteri.",
    40: "Diktum KEDUA menetapkan bahwa Indeks Perencanaan Pembangunan Daerah terdiri atas dimensi dan indikator yang masing-masing memiliki bobot penilaian tertentu.",
    41: "Diktum KETIGA menegaskan tiga fungsi strategis pelaksanaan Indeks Perencanaan Pembangunan Daerah, meliputi:",
    42: "sebagai acuan dalam mengukur tingkat keterpaduan antara dokumen perencanaan pembangunan daerah dengan perencanaan nasional maupun antarlevel pemerintahan;",
    43: "sebagai indeks penyusun Indeks Tata Kelola Pemerintahan Dalam Negeri untuk pencapaian Sasaran Strategis Kementerian Dalam Negeri; dan",
    44: "sebagai Indikator Kinerja Program Direktorat Jenderal Bina Pembangunan Daerah untuk mencapai sasaran program peningkatan kualitas pembangunan daerah.",
    45: "Diktum KEEMPAT menetapkan pembebanan anggaran pelaksanaan pengukuran Indeks Perencanaan Pembangunan Daerah pada Anggaran Pendapatan dan Belanja Negara serta sumber dana lain yang sah dan tidak mengikat sesuai ketentuan peraturan perundang-undangan.",
    46: "Diktum KELIMA menetapkan keberlakuan keputusan pada tanggal ditetapkan dengan ketentuan apabila di kemudian hari terdapat kekeliruan akan dilakukan perbaikan sebagaimana mestinya.",
    47: "Rancangan keputusan dirumuskan untuk ditandatangani oleh Direktur Jenderal Bina Pembangunan Daerah atas nama Menteri Dalam Negeri sesuai mandat pembinaan urusan pemerintahan daerah bidang pembangunan daerah.",
    49: "HASIL PENCERMATAN METODOLOGI DAN INDIKATOR LAMPIRAN",
    50: "Lampiran Keputusan Menteri memuat Pedoman Pelaksanaan dan Manual Indikator Indeks Perencanaan Pembangunan Daerah yang dibangun dengan formula matematis skala 0 sampai dengan 100. Penilaian terbagi ke dalam empat dimensi dengan bobot kumulatif 100 persen, sebagai berikut:",
    51: "Dimensi keselarasan dokumen perencanaan dengan bobot 40 persen menilai keterpaduan hierarkis perencanaan melalui tujuh subdimensi, meliputi:",
    52: "keselarasan tujuan dan sasaran rencana pembangunan jangka menengah daerah dengan rencana kerja pemerintah daerah serta rencana kerja pemerintah daerah perubahan dengan bobot 15 persen;",
    53: "keselarasan program rencana pembangunan jangka menengah daerah dan rencana strategis perangkat daerah dengan rencana kerja pemerintah daerah dan rencana kerja perangkat daerah dengan bobot 15 persen;",
    54: "keselarasan target indikator kinerja utama dan indikator kinerja daerah antara rencana pembangunan jangka menengah daerah dengan rencana kerja pemerintah daerah dengan bobot 15 persen;",
    55: "keselarasan target subkegiatan hasil kesepakatan rapat koordinasi teknis perencanaan pembangunan terhadap rencana kerja pemerintah daerah dengan bobot 20 persen;",
    56: "keselarasan sasaran makro rencana kerja pemerintah nasional dengan rencana kerja pemerintah daerah provinsi dengan bobot 10 persen;",
    57: "keselarasan subkegiatan dan target antara rencana strategis perangkat daerah dan rencana kerja perangkat daerah dengan bobot 10 persen; dan",
    58: "keselarasan nomenklatur dan target indikator kinerja kunci antara rencana strategis perangkat daerah dan rencana kerja perangkat daerah dengan bobot 15 persen.",
    59: "Dimensi kepatuhan penyelenggaraan perencanaan dengan bobot 25 persen menilai ketaatan pemerintah daerah terhadap tahapan dan jadwal penetapan regulasi sesuai amanat Peraturan Menteri Dalam Negeri Nomor 86 Tahun 2017, meliputi:",
    60: "kepatuhan penetapan rencana kerja pemerintah daerah paling lambat tanggal 30 Juni tahun sebelumnya dengan bobot 50 persen; dan",
    61: "kepatuhan penetapan perubahan rencana kerja pemerintah daerah paling lambat minggu ketiga bulan Juli tahun berjalan dengan bobot 50 persen.",
    62: "Dimensi tingkat keterisian data dalam Sistem Informasi Pembangunan Daerah dengan bobot 25 persen menilai implementasi perencanaan berbasis data statistik sektoral daerah melalui penetapan keputusan kepala daerah tentang penyebarluasan data statistik sektoral daerah, dengan ketentuan ketersediaan keputusan bernilai 100 dan ketiadaan keputusan bernilai 0.",
    63: "Dimensi partisipasi masyarakat dengan bobot 10 persen menilai pelibatan publik sesuai amanat Peraturan Pemerintah Nomor 45 Tahun 2017 tentang Partisipasi Masyarakat, meliputi:",
    64: "ketersediaan regulasi peraturan daerah atau peraturan kepala daerah tentang partisipasi masyarakat dalam pembangunan daerah dengan bobot 30 persen; dan",
    65: "persentase usulan aspirasi masyarakat yang terakomodir ke dalam dokumen rencana kerja pemerintah daerah melalui modul Sistem Informasi Pembangunan Daerah dengan bobot 70 persen.",
    66: "KESIMPULAN DAN PERMOHONAN ARAHAN",
    67: "Rancangan Keputusan Menteri Dalam Negeri tentang Pedoman Pelaksanaan Pengukuran dan Penilaian Indeks Perencanaan Pembangunan Daerah telah selaras dengan arah kebijakan pembinaan pembangunan daerah nasional, memiliki landasan hukum yang kokoh, serta didukung metodologi penilaian yang objektif, transparan, dan terukur.",
    68: "Dari aspek materiil dan penguatan kelembagaan, rancangan keputusan ini sangat strategis disempurnakan dengan mengakomodasi penguatan keterisian riil data Sistem Informasi Pemerintahan Daerah serta penegasan tugas dan fungsi utama Direktorat Jenderal Bina Pembangunan Daerah dalam mengawal urusan pemerintahan konkuren di daerah.",
    69: "Sebagai bahan pertimbangan, mohon perkenan petunjuk dan arahan Sekretaris Direktorat Jenderal lebih lanjut, kiranya berkenan menandatangani Nota Dinas pengantar kepada Direktur Jenderal Bina Pembangunan Daerah guna memohon perkenan penandatanganan dan penetapan Keputusan Menteri dimaksud atas nama Menteri Dalam Negeri.",
}

def set_run_font(run, name="Arial", size_pt=12, bold=False):
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.bold = bold
    rPr = run._r.get_or_add_rPr()
    rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>')
    rPr.append(rFonts)

def main():
    print(f"Loading user template: {TEMPLATE_PATH}")
    doc = docx.Document(str(TEMPLATE_PATH))

    # Apply text replacements while preserving paragraph formatting and multilevel lists
    for idx, new_text in REPLACEMENTS.items():
        if idx < len(doc.paragraphs):
            p = doc.paragraphs[idx]
            p.text = new_text

    # Set font to Arial 12pt uniformly across the document (body, autentikasi, and lampiran)
    for i, p in enumerate(doc.paragraphs):
        target_size = 12.0
        is_bold_para = (i in [3, 17, 19, 21, 29, 37, 49, 66, 75]) # titles and signature name
        for r in p.runs:
            set_run_font(r, name="Arial", size_pt=target_size, bold=(r.bold and is_bold_para))

    # Apply Skenario B formatting to Body Nota Dinas (P04 s.d. P09):
    # Line spacing 1.15, Space Before 6 pt, Space After 2 pt
    for i in [4, 5, 6, 7, 8, 9]:
        p = doc.paragraphs[i]
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)

    # Aturan Khusus: Body surat butir numbering 1 digit (angka di bawah 10):
    # Indentation hanging 0.59 cm (left_indent = 0.59 cm, first_line_indent = -0.59 cm)
    for i in [5, 6, 7]:
        p = doc.paragraphs[i]
        p.paragraph_format.left_indent = Cm(0.59)
        p.paragraph_format.first_line_indent = -Cm(0.59)

    # Tanda tangan tumpah ke halaman berikutnya:
    # Wajib menyertakan minimal Paragraf Penutup / Permohonan di Halaman 2 mendampingi tanda tangan (Anti Tanda Tangan Yatim)
    doc.paragraphs[8].paragraph_format.page_break_before = True

    # Blok Tanda Tangan Page 2
    doc.paragraphs[10].paragraph_format.space_before = Pt(14)
    doc.paragraphs[10].paragraph_format.space_after = Pt(45)

    # Aturan Khusus Tabel Metadata/Atribut Nota Dinas (Table 0):
    # Pertahankan jarak baris 1 (single), tanpa spasi before/after paragraph (0 pt), font Arial 12pt
    for row in doc.tables[0].rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    set_run_font(r, name="Arial", size_pt=12.0, bold=r.bold)

    print(f"Saving updated DOCX to: {OUTPUT_DOCX}")
    doc.save(str(OUTPUT_DOCX))

    # Also update master template
    doc.save(str(TEMPLATE_PATH))

    # Copy to OneDrive
    if ONEDRIVE_DIR.is_dir():
        onedrive_target = ONEDRIVE_DIR / OUTPUT_DOCX.name
        print(f"Copying DOCX to OneDrive: {onedrive_target}")
        shutil.copy2(str(OUTPUT_DOCX), str(onedrive_target))

    # Convert to PDF via LibreOffice
    print("Converting to PDF via LibreOffice...")
    cmd = [
        "libreoffice",
        "--headless",
        "--convert-to", "pdf",
        "--outdir", str(OUTPUT_DIR),
        str(OUTPUT_DOCX)
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode == 0:
        print(f"PDF generated: {OUTPUT_PDF}")
        if ONEDRIVE_DIR.is_dir():
            onedrive_pdf = ONEDRIVE_DIR / OUTPUT_PDF.name
            shutil.copy2(str(OUTPUT_PDF), str(onedrive_pdf))
            print(f"Copying PDF to OneDrive: {onedrive_pdf}")
    else:
        print(f"PDF conversion warning: {res.stderr}")

if __name__ == "__main__":
    main()
