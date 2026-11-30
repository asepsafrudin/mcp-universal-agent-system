#!/usr/bin/env python3
"""
Generator Nota Dinas Telaah PUU ke Sekretaris Ditjen Bina Pembangunan Daerah
Hal: Penyampaian Telaahan Rancangan Keputusan Menteri Dalam Negeri tentang
     Pedoman Peningkatan Peran Pemerintahan Daerah dalam Pengelolaan
     Kawasan Konservasi Daerah (KKD)

Sumber telaah : DOCX 271126 RKepmendagri Pedoman Peningkatan KKD
                SHA-256 fa63400390c13d8cc85d651085f912dd39b760df3142d573633bf1bef23e496b
Basis template: storage/templates/naskah_dinas/nota_dinas/master_nd_pengantar_ke_sesditjen.docx
"""

import pathlib
import shutil
import subprocess

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE_PATH = (
    ROOT / "storage" / "templates" / "naskah_dinas" / "nota_dinas"
    / "master_nd_pengantar_ke_sesditjen.docx"
)
OUTPUT_DIR = ROOT / "storage" / "naskah_dinas_output"
OUTPUT_DOCX = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_RKepmendagri_KKD_2026.docx"
OUTPUT_PDF = OUTPUT_DIR / "Nota_Dinas_PUU_Telaahan_RKepmendagri_KKD_2026.pdf"
ONEDRIVE_DIR = pathlib.Path(
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/Supd II"
    "/kepmendagri kawasan konservasi daerah"
)

TANGGAL = "30 November 2026"
NOMOR = "100.4.3/        /PUU"
HAL = (
    "Penyampaian Telaahan Rancangan Keputusan Menteri Dalam Negeri tentang "
    "Pedoman Peningkatan Peran Pemerintahan Daerah dalam Pengelolaan "
    "Kawasan Konservasi Daerah"
)


def set_run(run, name="Arial", size_pt=12, bold=False, italic=False):
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    rPr = run._r.get_or_add_rPr()
    rPr.append(parse_xml(
        f'<w:rFonts {nsdecls("w")} w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>'
    ))


def para(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=12, bold=False,
         space_after=6, space_before=0, line_spacing=1.15, first_indent=0.85,
         left_indent=0.0, italic=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.left_indent = Cm(left_indent) if left_indent else None
    p.paragraph_format.first_line_indent = Cm(first_indent) if first_indent else None
    if text:
        run = p.add_run(text)
        set_run(run, size_pt=size, bold=bold, italic=italic)
    return p


def hanging_item(doc, label, text, level=1, size=12, space_after=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    p.paragraph_format.left_indent = Cm(0.85 * level)
    p.paragraph_format.first_line_indent = Cm(-0.85)
    r_label = p.add_run(f"{label} ")
    set_run(r_label, size_pt=size)
    r_text = p.add_run(text)
    set_run(r_text, size_pt=size)
    return p


def section_header(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.12
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run(run, size_pt=12, bold=True)
    return p


def set_cell_margins(cell, top=60, bottom=60, left=70, right=70):
    tcPr = cell._element.get_or_add_tcPr()
    for el in tcPr.xpath("w:tcMar"):
        tcPr.remove(el)
    tcPr.append(parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    ))


def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    for el in tcPr.xpath("w:shd"):
        tcPr.remove(el)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_table_borders(table, color="7F7F7F", sz="4", val="single"):
    tblPr = table._element.xpath("w:tblPr")
    if not tblPr:
        return
    for el in tblPr[0].xpath("w:tblBorders"):
        tblPr[0].remove(el)
    tblPr[0].append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    ))


def row_cant_split(row, header=False):
    trPr = row._element.get_or_add_trPr()
    if header:
        trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))


def fill_cell(cell, text, size=8.0, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    for extra in cell.paragraphs[1:]:
        el = extra._element
        el.getparent().remove(el)
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.first_line_indent = Cm(0)
    for r in list(p.runs):
        r.text = ""
    run = p.add_run(text)
    set_run(run, size_pt=size, bold=bold)


def build_table(doc, headers, rows, widths_pt, header_size=8.5, body_size=8.0,
                center_cols=(), bold_cols=()):
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)

    hdr = table.rows[0]
    row_cant_split(hdr, header=True)
    for idx, head in enumerate(headers):
        cell = hdr.cells[idx]
        cell.width = Pt(widths_pt[idx])
        set_cell_background(cell, "E7E6E6")
        set_cell_margins(cell)
        fill_cell(cell, head, size=header_size, bold=True,
                  align=WD_ALIGN_PARAGRAPH.CENTER)

    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        row_cant_split(row)
        for c_idx, value in enumerate(row_data):
            cell = row.cells[c_idx]
            cell.width = Pt(widths_pt[c_idx])
            set_cell_margins(cell)
            align = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            fill_cell(cell, value, size=body_size, bold=(c_idx in bold_cols), align=align)
    return table


OPENING = (
    "Menindaklanjuti Nota Dinas Direktur Sinkronisasi Urusan Pemerintahan Daerah II "
    "Nomor 500.5/235-17/SD.III/SUPD.II/2026 tanggal 25 November 2026 perihal "
    "Penetapan Keputusan Menteri Dalam Negeri tentang Pedoman Peningkatan Peran "
    "Pemerintahan Daerah dalam Pengelolaan Kawasan Konservasi Daerah beserta "
    "disposisi Sekretaris Direktorat Jenderal tanggal 27 November 2026, dengan "
    "hormat kami laporkan hal-hal sebagai berikut:"
)

POINTS = [
    "Substansi Perundang-undangan telah menerima dan memeriksa berkas Rancangan "
    "Keputusan Menteri Dalam Negeri tentang Pedoman Peningkatan Peran Pemerintahan "
    "Daerah dalam Pengelolaan Kawasan Konservasi Daerah, yaitu berkas bertanggal "
    "27 November 2026 dengan sidik digital SHA-256 "
    "fa63400390c13d8cc85d651085f912dd39b760df3142d573633bf1bef23e496b, yang "
    "memuat batang tubuh tujuh Diktum, Lampiran I, Lampiran II, dan tujuh tabel "
    "instrumen perencanaan serta evaluasi.",

    "Hasil perbandingan terkontrol menunjukkan berkas 271126 identik dengan berkas "
    "241126 pada 1.153 dari 1.154 baris, dengan seluruh 19 tabel identik, dan hanya "
    "berbeda pada satu frasa Tujuan Lampiran I, yaitu kata pemantauan menjadi kata "
    "pengendalian. Berkas dimaksud karena itu merupakan salinan penyuntingan, belum "
    "merupakan revisi substantif, dan belum dapat dipakai sebagai bukti bahwa "
    "naskah telah berstatus versi resmi terbaru.",

    "Dari aspek bentuk instrumen dan kewenangan, Lampiran memuat norma prosedural "
    "yang cukup rinci, antara lain tenggat reviu dan penetapan rencana, kewajiban "
    "pelaporan berkala, persyaratan konsultasi pembentukan organisasi, serta standar "
    "sarana dan prasarana. Diperlukan penegasan bahwa Keputusan Menteri ini "
    "berkedudukan sebagai acuan pelaksanaan pembinaan umum dan tidak membentuk norma "
    "umum yang mengikat di luar dasar delegasi yang sah, sekaligus penegasan batas "
    "pembinaan umum Menteri Dalam Negeri dengan pembinaan teknis kementerian yang "
    "menyelenggarakan urusan pemerintahan di bidang kelautan dan perikanan.",

    "Pada aspek kelembagaan, fiskal, dan penugasan kepada pemerintah desa, terdapat "
    "hal yang memerlukan klarifikasi, yaitu penempatan penerapan pola pengelolaan "
    "keuangan Badan Layanan Umum Daerah sejajar dengan cabang dinas dan unit "
    "pelaksana teknis daerah, penggunaan frasa melimpahkan yang belum membedakan "
    "delegasi kewenangan dengan tugas pembantuan, serta permintaan penyusunan "
    "rencana pungutan pajak daerah dan retribusi daerah di dalam dokumen pelaksanaan "
    "anggaran yang berpotensi dibaca sebagai pembentukan kewajiban pungutan baru.",

    "Pada aspek teknik perumusan, masih dijumpai ketidakseragaman nomenklatur "
    "Kawasan Konservasi Daerah dengan Kawasan Konservasi di Daerah, penggunaan "
    "istilah pemantauan, pengendalian, dan evaluasi secara bergantian, tiga jalur "
    "pelaporan dengan periode dan penerima berbeda, rujukan kolom pada keterangan "
    "Tabel 3, Tabel 6, dan Tabel 7 yang belum selaras dengan kepala tabel, alamat "
    "akses Sistem Informasi Pemerintahan Daerah yang belum lengkap, serta sejumlah "
    "kekeliruan ketik. Uraian lengkap dan matriks usulan penyempurnaan termuat dalam "
    "Lampiran yang merupakan bagian tidak terpisahkan dari Nota Dinas ini.",
]

CLOSING_REQUEST = (
    "Berkenaan dengan hal tersebut, hasil telaahan ini belum dapat dijadikan dasar "
    "untuk memproses penetapan sebelum penyempurnaan naskah dan konfirmasi versi "
    "resmi dilakukan. Sebagai bahan pertimbangan, mohon perkenan petunjuk dan arahan "
    "Sekretaris Direktorat Jenderal lebih lanjut, termasuk arahan penyampaian matriks "
    "telaah kepada Direktorat Sinkronisasi Urusan Pemerintahan Daerah II."
)

CLOSING = "Demikian kami laporkan, mohon arahan Sekretaris Ditjen lebih lanjut."

PROVENANCE_HEADERS = [
    "Berkas", "Sidik digital SHA-256", "Metadata Word", "Kedudukan dalam telaah",
]
PROVENANCE_ROWS = [
    (
        "Rancangan awal 231026",
        "9af3fb66511af74bbefea5cec0a3713096c5394e6f840a0e79f7e1214fb28ab6",
        "Dibuat 23 Oktober 2026; 35 paragraf metadata; 1 tabel",
        "Pembanding awal; batang tubuh tanpa Lampiran",
    ),
    (
        "Rancangan 241126",
        "8e7d11413513a1c6ee6a28ba294649a640946ce4f38ae48a46784ca2e02e821f",
        "Dibuat 24 November 2026; 714 paragraf; 19 tabel",
        "Pembanding utama; memuat Lampiran I dan Lampiran II",
    ),
    (
        "Rancangan 271126",
        "fa63400390c13d8cc85d651085f912dd39b760df3142d573633bf1bef23e496b",
        "Dibuat 27 November 2026; revisi 2; 62 halaman; 15.826 kata",
        "Berkas yang ditelaah; identik dengan 241126 kecuali satu frasa",
    ),
]

MATRIX_HEADERS = [
    "No", "Bagian atau Diktum", "Temuan dan dasar pemeriksaan",
    "Usulan penyempurnaan", "Status",
]
MATRIX_ROWS = [
    (
        "1", "Status dan provenans berkas",
        "Berkas 271126 bermetadata 27 November 2026 dengan revisi kedua, tanpa revisi "
        "terlacak dan tanpa komentar; berkas identik dengan 241126 kecuali satu frasa "
        "pada Tujuan Lampiran I. Dasar: metadata dan sidik digital tiga berkas.",
        "Mintakan konfirmasi tertulis dan pencatatan register versi sebelum naskah "
        "diproses ke tahap penetapan.",
        "Verifikasi",
    ),
    (
        "2", "Judul dan Diktum Menetapkan",
        "Judul memakai Kawasan Konservasi Daerah, sedangkan Diktum Menetapkan memakai "
        "Kawasan Konservasi di Daerah; definisi KKD pada Lampiran I muncul setelah "
        "singkatan dipakai dan dibatasi pada kawasan di wilayah perairan. Dasar: "
        "batang tubuh dan Lampiran I.",
        "Seragamkan nomenklatur pada judul, diktum, dan Lampiran; definisikan cakupan "
        "kategori kawasan setelah pemrakarsa mengonfirmasi objek yang diatur.",
        "Perbaikan",
    ),
    (
        "3", "Menimbang huruf a",
        "Kutipan Pasal 27 Undang-Undang Nomor 23 Tahun 2014 dipakai untuk menyimpulkan "
        "kewenangan mengelola kawasan konservasi, padahal ayat (3) membatasi sampai 12 "
        "mil laut dan kewenangan penetapan kawasan mengikuti rezim sektoral. Dasar: "
        "Pasal 27 UU 23/2014; UU 27/2007; PP 60/2007.",
        "Rumuskan kutipan secara terbatas dan presisi, pisahkan kewenangan penetapan, "
        "pengelolaan, dan dukungan daerah, lalu cocokkan dengan naskah konsolidasi.",
        "Verifikasi",
    ),
    (
        "4", "Diktum KETIGA dan KELIMA",
        "Pembinaan dan pengawasan umum oleh Menteri Dalam Negeri melalui Direktur "
        "Jenderal dinyatakan sebagai instrumen terhadap gubernur dan bupati/wali kota, "
        "tanpa memisahkan pembinaan umum dan pembinaan teknis sebagaimana Pasal 373 dan "
        "Pasal 374 UU 23/2014. Dasar: Pasal 373 sampai Pasal 374 UU 23/2014; PP 12/2017.",
        "Tegaskan objek pembinaan umum, mekanisme koordinasi dengan kementerian teknis, "
        "dan penegasan bahwa pembinaan teknis kelautan dan perikanan tidak dialihkan.",
        "Klarifikasi",
    ),
    (
        "5", "Diktum KESATU dan KEENAM",
        "Diktum KESATU merujuk Lampiran secara tunggal, padahal naskah memuat Lampiran I "
        "dan Lampiran II; Diktum KEENAM menyebut sumber pendanaan tanpa klausul pembatas "
        "alokasi. Dasar: batang tubuh.",
        "Sebut Lampiran I dan Lampiran II secara eksplisit serta tegaskan Keputusan "
        "Menteri tidak menetapkan alokasi atau menambah kewajiban belanja daerah.",
        "Perbaikan",
    ),
    (
        "6", "Bentuk instrumen dan daya ikat",
        "Lampiran menetapkan tenggat, kewajiban laporan berkala, persyaratan konsultasi, "
        "dan standar sarana prasarana yang dapat dibaca sebagai norma pengikat bagi pihak "
        "di luar lingkungan pembentuk. Dasar: Pasal 7 dan Pasal 8 UU 12/2011 jo. UU "
        "13/2022; Permendagri 3/2025.",
        "Nyatakan secara tegas kedudukan pedoman sebagai acuan pembinaan umum, atau pilih "
        "bentuk instrumen lain apabila materi dimaksudkan mengikat secara umum.",
        "Klarifikasi",
    ),
    (
        "7", "Lampiran I bagian Kelembagaan",
        "Penerapan pola pengelolaan keuangan Badan Layanan Umum Daerah ditempatkan "
        "sejajar dengan cabang dinas dan unit pelaksana teknis daerah sebagai pilihan "
        "bentuk organisasi. Dasar: PP 18/2016 jo. PP 72/2019; Permendagri 12/2017; "
        "Permendagri 79/2018.",
        "Pisahkan norma struktur organisasi dari pola pengelolaan keuangan, lalu tegaskan "
        "pilihan organisasi sebagai keputusan daerah sesuai kebutuhan dan ketentuan.",
        "Klarifikasi",
    ),
    (
        "8", "Lampiran I klasifikasi organisasi",
        "Ambang 5.000 kilometer persegi luas wilayah laut dan 15.000 jam kerja efektif per "
        "tahun, syarat lokasi bukan ibukota provinsi, serta rangkaian syarat kabupaten/kota "
        "yang berujung pada kata dan, belum dicocokkan dengan peraturan pembentukan "
        "perangkat daerah. Dasar: Permendagri 12/2017; PP 18/2016.",
        "Cocokkan ambang dan syarat dengan peraturan pembentukan perangkat daerah serta "
        "perbaiki rangkaian syarat yang ambigu.",
        "Verifikasi",
    ),
    (
        "9", "Lampiran I jalur konsultasi",
        "Cabang dinas dikonsultasikan melalui Direktur Jenderal Otonomi Daerah, sedangkan "
        "unit pelaksana teknis daerah dikonsultasikan kepada Menteri Dalam Negeri, "
        "sementara pembinaan pedoman dijalankan Direktur Jenderal Bina Pembangunan Daerah. "
        "Dasar: Diktum KELIMA; Permendagri 12/2017; Permendagri 9/2025.",
        "Seragamkan jalur konsultasi, pejabat penerima, dan kelengkapan dokumen kajian pada "
        "seluruh pilihan organisasi.",
        "Klarifikasi",
    ),
    (
        "10", "Lampiran I sumber daya manusia dan sarana prasarana",
        "Penempatan paling singkat tiga tahun dan evaluasi kompetensi tiga tahun sekali "
        "menyentuh manajemen aparatur; standar paling sedikit satu kendaraan dinas dan satu "
        "kapal bermesin pada setiap kawasan berimplikasi biaya. Dasar: UU 20/2023 tentang "
        "ASN; PP 12/2019.",
        "Nyatakan ketentuan sebagai acuan perencanaan kebutuhan yang tidak membatasi "
        "kewenangan pejabat pembina kepegawaian dan mempertimbangkan kapasitas fiskal.",
        "Klarifikasi",
    ),
    (
        "11", "Lampiran I perencanaan dan penganggaran",
        "Reviu aparat pengawas intern pemerintah paling lama dua minggu dan penetapan "
        "rencana paling lambat satu bulan setelah Peraturan Daerah tentang RPJMD "
        "berpotensi bertabrakan dengan tahapan perencanaan daerah; pembahasan sampai "
        "dokumen pelaksanaan anggaran menyentuh kewenangan tim anggaran dan dewan. Dasar: "
        "Permendagri 86/2017; PP 12/2019.",
        "Selaraskan tenggat dengan siklus resmi perencanaan dan keuangan daerah serta "
        "rumuskan peran tim anggaran dan dewan sebagai pelaksanaan kewenangan yang berlaku.",
        "Verifikasi",
    ),
    (
        "12", "Lampiran I penatausahaan",
        "Dokumen pelaksanaan anggaran diminta memuat rencana pungutan pajak daerah dan "
        "retribusi daerah dari pengelolaan kawasan konservasi. Dasar: UU 1/2022; PP "
        "35/2023; PP 12/2019.",
        "Tegaskan Keputusan Menteri tidak membentuk jenis, objek, atau tarif pungutan baru; "
        "pungutan hanya berdasarkan undang-undang dan peraturan daerah.",
        "Klarifikasi",
    ),
    (
        "13", "Lampiran I pembinaan dan pengawasan",
        "Gubernur melimpahkan pelaksanaan kewenangan pengawasan kepada pemerintah desa "
        "sebagai tugas pembantuan dengan pendanaan anggaran daerah provinsi, tanpa bentuk "
        "hukum, lingkup urusan, dan mekanisme pertanggungjawaban yang jelas. Dasar: UU "
        "23/2014; UU 6/2014 beserta perubahannya; PP 12/2017.",
        "Rumuskan sebagai penugasan tugas pembantuan yang memuat dasar, lingkup, pendanaan, "
        "pelaporan, dan pembinaan atas pelaksanaannya.",
        "Klarifikasi",
    ),
    (
        "14", "Lampiran I pengendalian, evaluasi, dan pelaporan",
        "Terdapat tiga jalur pelaporan dengan periode dan penerima berbeda, yaitu laporan "
        "tahunan paling lambat dua bulan setelah tahun anggaran berakhir, laporan setiap "
        "semester, dan laporan tim koordinasi paling lambat minggu pertama Juli; penomoran "
        "subbagian 6.1.1 sampai 6.3 tidak berinduk. Dasar: Lampiran I.",
        "Susun satu tabel siklus pelaporan yang memuat keluaran, periode, penanggung jawab, "
        "penerima, dan dasar, serta seragamkan penomoran subbagian.",
        "Perbaikan",
    ),
    (
        "15", "Lampiran II Tabel 3 dan Tabel 6",
        "Keterangan Tabel 3 merujuk kolom 15 untuk target kinerja sekaligus pagu, sedangkan "
        "kepala tabel menempatkan target sampai kolom 14 dan rupiah pada kolom 15; Tabel 6 "
        "memuat penomoran sampai kolom 25 dengan rumus kolom 21 sampai 24 yang belum "
        "dijelaskan lengkap. Dasar: Lampiran II.",
        "Koreksi rujukan kolom dan lengkapi definisi pembilang, penyebut, satuan, serta "
        "periode agregasi tanpa mengubah data sumber.",
        "Perbaikan",
    ),
    (
        "16", "Lampiran II Tabel 7",
        "Keterangan kolom 6 menyebut target rencana tahunan tahun ke-2, sedangkan kepala "
        "tabel menyebut tahun n-2; rumus pada kolom 8 sampai 11 belum menjelaskan perlakuan "
        "sel kosong. Dasar: Lampiran II.",
        "Selaraskan keterangan dengan kepala tabel serta jelaskan perlakuan data kosong dan "
        "pembulatan.",
        "Perbaikan",
    ),
    (
        "17", "Lampiran I data dan informasi serta aspek editorial",
        "Alamat akses Sistem Informasi Pemerintahan Daerah berakhir pada kata melalui tanpa "
        "tautan; dijumpai pengulangan singkatan KKD, fragmen gubernur n., penulisan diatas, "
        "kewenanganya, peisisir, penahapan pelaksaaan, belum terrcapai, adau, pencapain, "
        "tahun berjalanm, dan pemisah Diktum yang tidak seragam. Dasar: Lampiran I dan "
        "batang tubuh.",
        "Lengkapi tautan, lakukan penyuntingan menyeluruh, dan seragamkan pemisah diktum "
        "serta penulisan nama lampiran.",
        "Perbaikan",
    ),
    (
        "18", "Tujuan Lampiran I dan Diktum KEDUA",
        "Frasa memperkuat sistem pemantauan diubah menjadi memperkuat sistem pengendalian, "
        "tetapi Diktum KEDUA tetap menyebut pemantauan dan evaluasi, dan Lampiran memakai "
        "pengendalian, pemantauan, serta supervisi secara bergantian. Dasar: perbandingan "
        "berkas 241126 dan 271126.",
        "Tetapkan taksonomi tahapan beserta definisi dan penanggung jawab, lalu selaraskan "
        "Diktum KEDUA, Tujuan, dan seluruh Lampiran.",
        "Klarifikasi",
    ),
]


def add_page_number_footer(doc):
    """Menambahkan nomor halaman kanan bawah: Halaman X dari Y."""
    footer = doc.sections[0].footer
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    def add_field(paragraph, instruction):
        run = paragraph.add_run()
        set_run(run, size_pt=10)
        run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
        instr = parse_xml(
            f'<w:instrText {nsdecls("w")} xml:space="preserve"> {instruction} </w:instrText>'
        )
        run._r.append(instr)
        run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
        run._r.append(parse_xml(f'<w:t {nsdecls("w")}>1</w:t>'))
        run._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))

    label = p.add_run("Halaman ")
    set_run(label, size_pt=10)
    add_field(p, "PAGE")
    mid = p.add_run(" dari ")
    set_run(mid, size_pt=10)
    add_field(p, "NUMPAGES")


def build_nota_dinas():
    print(f"Memuat templat: {TEMPLATE_PATH}")
    doc = docx.Document(str(TEMPLATE_PATH))

    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.2)
        sec.bottom_margin = Cm(1.5)
        sec.left_margin = Cm(2.5)
        sec.right_margin = Cm(2.0)

    # 1. Tabel atribut Nota Dinas
    t0 = doc.tables[0]
    t0_data = [
        ("Yth.", "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah"),
        ("Dari", "Analis Hukum Ahli Madya"),
        ("Tembusan", "-"),
        ("Tanggal", TANGGAL),
        ("Nomor", NOMOR),
        ("Sifat", "Segera"),
        ("Lampiran", "Satu berkas"),
        ("Hal", HAL),
    ]
    for row_idx, (label, value) in enumerate(t0_data):
        row = t0.rows[row_idx]
        fill_cell(row.cells[0], label, size=12, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT)
        fill_cell(row.cells[1], ":", size=12, align=WD_ALIGN_PARAGRAPH.LEFT)
        fill_cell(row.cells[2], value, size=12, bold=(row_idx == 7),
                  align=WD_ALIGN_PARAGRAPH.LEFT)
        set_cell_margins(row.cells[0], top=30, bottom=30, left=0, right=40)
        set_cell_margins(row.cells[1], top=30, bottom=30, left=40, right=40)
        set_cell_margins(row.cells[2], top=30, bottom=30, left=40, right=0)

    # 2. Bersihkan badan templat setelah tabel
    body = doc.element.body
    children = list(body)
    t0_idx = children.index(t0._element)
    for child in children[t0_idx + 1:]:
        if child.tag.endswith("sectPr"):
            continue
        body.remove(child)

    # 3. Pembuka
    para(doc, OPENING, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=12,
         space_after=2, line_spacing=1.05, first_indent=1.0,
         space_before=0).paragraph_format.space_before = Pt(10)

    # 4. Butir 1 sampai 5
    for idx, text in enumerate(POINTS, start=1):
        hanging_item(doc, f"{idx}.", text, level=1, size=12, space_after=2)

    # 5. Permohonan dan penutup
    para(doc, CLOSING_REQUEST, size=12, space_after=2, space_before=6,
         line_spacing=1.05, first_indent=1.0)
    para(doc, CLOSING, size=12, space_after=4, space_before=2,
         line_spacing=1.05, first_indent=1.0)

    # 6. Blok tanda tangan
    sig_lines = [
        ("Analis Hukum Ahli Madya,", False, 20),
        ("Lady Diana Handayani, MH", True, 2),
        ("Pembina Tingkat I (IV/b)", False, 2),
        ("NIP. 19830306 200812 2 001", False, 0),
    ]
    for text, bold, gap_after in sig_lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(3.55)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(gap_after)
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.keep_with_next = gap_after > 0
        run = p.add_run(text)
        set_run(run, size_pt=12, bold=bold)

    return doc


def build_lampiran(doc):
    doc.add_page_break()

    # Header lampiran
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(3.4)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.05
    r1 = p.add_run("LAMPIRAN NOTA DINAS\n")
    set_run(r1, size_pt=12, bold=True)
    r2 = p.add_run(f"NOMOR\t: {NOMOR}\nTANGGAL\t: {TANGGAL}")
    set_run(r2, size_pt=12)

    # Garis pemisah
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run("_" * 88)
    set_run(r, size_pt=12)

    # Judul lampiran
    for text, size, gap in [
        ("TELAAHAN", 12, 0),
        ("RANCANGAN KEPUTUSAN MENTERI DALAM NEGERI", 12, 0),
        ("TENTANG", 12, 0),
        ("PEDOMAN PENINGKATAN PERAN PEMERINTAHAN DAERAH", 12, 0),
        ("DALAM PENGELOLAAN KAWASAN KONSERVASI DAERAH", 12, 14),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(gap)
        p.paragraph_format.line_spacing = 1.1
        run = p.add_run(text)
        set_run(run, size_pt=size, bold=True)

    # I. UMUM DAN URGENSI REGULASI
    section_header(doc, "I. UMUM DAN URGENSI REGULASI")
    hanging_item(doc, "1.",
        "Direktorat Jenderal Bina Pembangunan Daerah melaksanakan tugas pembinaan umum "
        "dan pengawasan umum penyelenggaraan pemerintahan daerah, termasuk urusan "
        "pemerintahan bidang kelautan dan perikanan yang pelaksanaannya menuntut "
        "keselarasan kebijakan pusat dan daerah.")
    hanging_item(doc, "2.",
        "Inisiatif penyusunan Pedoman berasal dari Direktorat Sinkronisasi Urusan "
        "Pemerintahan Daerah II sebagaimana Nota Dinas Nomor "
        "500.5/235-17/SD.III/SUPD.II/2026 tanggal 25 November 2026, dengan pertimbangan "
        "bahwa pengelolaan kawasan konservasi daerah belum terintegrasi dalam dokumen "
        "perencanaan dan penganggaran daerah serta terkendala kapasitas kelembagaan, "
        "pendanaan, dan koordinasi lintas sektor.")
    hanging_item(doc, "3.",
        "Penetapan pedoman dipandang perlu sebagai acuan operasional bagi pemerintah "
        "daerah provinsi dalam mengintegrasikan perlindungan, pelestarian, dan "
        "pemanfaatan kawasan konservasi daerah ke dalam kelembagaan, perencanaan, "
        "penganggaran, pengendalian, evaluasi, dan pelaporan penyelenggaraan "
        "pemerintahan daerah.")
    hanging_item(doc, "4.",
        "Urgensi pengaturan tidak dipersoalkan dalam telaahan ini. Yang ditelaah adalah "
        "ketepatan bentuk instrumen, ketepatan dasar kewenangan, konsistensi rumusan, "
        "serta kelayakan pelaksanaan dan pembiayaannya.")

    # II. IDENTITAS, PROVENANS, DAN STATUS BERKAS
    section_header(doc, "II. IDENTITAS, PROVENANS, DAN STATUS BERKAS")
    hanging_item(doc, "1.",
        "Naskah yang ditelaah terdiri atas batang tubuh yang memuat bagian Menimbang, "
        "bagian Mengingat, dan tujuh Diktum; Lampiran I yang memuat Pedoman dengan "
        "bagian Pendahuluan, Asas dan Prinsip, Ruang Lingkup, Kelembagaan, Perencanaan, "
        "Penganggaran, dan Penatausahaan, Pengendalian, Evaluasi, dan Pelaporan, "
        "Pembinaan dan Pengawasan, serta Penutup; dan Lampiran II yang memuat Tabel 1 "
        "sampai dengan Tabel 7 sebagai instrumen perencanaan dan evaluasi.")
    hanging_item(doc, "2.",
        "Telaah dilakukan terhadap tiga berkas yang keseluruhannya diperiksa "
        "integritasnya melalui sidik digital, dengan kedudukan sebagai berikut.")
    build_table(
        doc,
        PROVENANCE_HEADERS,
        PROVENANCE_ROWS,
        widths_pt=[88, 168, 118, 90],
        header_size=8.5,
        body_size=7.5,
    )
    para(doc, "", space_after=4)
    hanging_item(doc, "3.",
        "Perbandingan terkontrol antara berkas 241126 dan berkas 271126 pada lapis teks "
        "paragraf, isi sel setiap tabel, dan badan hasil ekstraksi menunjukkan badan "
        "kedua berkas identik pada 1.153 dari 1.154 baris, seluruh 19 tabel identik, "
        "dan satu-satunya perbedaan teks adalah frasa pada Tujuan Lampiran I, yaitu "
        "memperkuat sistem pemantauan menjadi memperkuat sistem pengendalian.")
    hanging_item(doc, "4.",
        "Kenaikan ukuran berkas dari 4,3 megabita menjadi 6,6 megabita berasal dari "
        "sembilan font subset yang tertanam dan penulisan ulang berkas Extensible Markup "
        "Language oleh aplikasi pengolah kata, bukan dari penambahan materi pengaturan. "
        "Kedua berkas juga tidak memuat revisi terlacak dan tidak memuat komentar, "
        "sehingga riwayat penyuntingan tidak dapat dibaca dari dokumen.")
    hanging_item(doc, "5.",
        "Batas telaah: hasil perbandingan tidak membaca tata letak cetak, penempatan "
        "objek mengambang, maupun properti halaman, sehingga tidak membuktikan tidak "
        "adanya perubahan visual. Inspeksi visual halaman dan sel gabungan pada tabel "
        "tetap diperlukan sebelum naskah ditetapkan.")

    # III. KERANGKA HUKUM DAN KETEPATAN BENTUK INSTRUMEN
    section_header(doc, "III. KERANGKA HUKUM DAN KETEPATAN BENTUK INSTRUMEN")
    hanging_item(doc, "1.",
        "Pasal 7 Undang-Undang Nomor 12 Tahun 2011 tentang Pembentukan Peraturan "
        "Perundang-undangan memuat jenis dan hierarki peraturan perundang-undangan, "
        "sedangkan Pasal 8 mengakui peraturan yang ditetapkan oleh menteri di luar daftar "
        "tersebut sepanjang diperintahkan oleh peraturan yang lebih tinggi atau dibentuk "
        "berdasarkan kewenangan. Ketentuan tersebut berbicara tentang peraturan, sehingga "
        "tidak dengan sendirinya menempatkan Keputusan Menteri sebagai jenis peraturan "
        "perundang-undangan.")
    hanging_item(doc, "2.",
        "Materi Lampiran I pada dasarnya bersifat prosedural dan teknis, antara lain "
        "klasifikasi organisasi, tenggat reviu dan penetapan rencana, kewajiban pelaporan "
        "berkala, persyaratan konsultasi, serta standar sarana dan prasarana. Materi "
        "semacam itu lazim dituangkan sebagai acuan pembinaan. Namun, apabila dibaca "
        "sebagai kewajiban yang mengikat pemerintah daerah dan pihak lain, diperlukan "
        "dasar delegasi yang tegas dan bentuk instrumen yang sesuai.")
    hanging_item(doc, "3.",
        "Peraturan Menteri Dalam Negeri Nomor 3 Tahun 2025 tentang Pembentukan Produk "
        "Hukum di Kementerian Dalam Negeri dan Peraturan Menteri Dalam Negeri Nomor 9 "
        "Tahun 2025 tentang Organisasi dan Tata Kerja Kementerian Dalam Negeri merupakan "
        "dasar prosedural pembentukan dan dasar organisasi internal. Keduanya tidak "
        "menjadi sumber kewenangan materiil di bidang konservasi kawasan.")
    hanging_item(doc, "4.",
        "Konsiderans Mengingat memuat sepuluh produk hukum. Dua catatan yang perlu "
        "diselesaikan, yaitu Lampiran I merujuk Peraturan Menteri Kelautan dan Perikanan "
        "Nomor 31 Tahun 2020 tentang Pengelolaan Kawasan Konservasi yang tidak tercantum "
        "dalam konsiderans Mengingat, dan rantai perubahan Undang-Undang Nomor 23 Tahun "
        "2014 perlu dipastikan pada naskah konsolidasi karena halaman resmi metadata yang "
        "diperiksa tidak mencantumkan Undang-Undang Nomor 6 Tahun 2023.")
    hanging_item(doc, "5.",
        "Konsiderans Mengingat belum memuat pasal yang secara tegas mendelegasikan "
        "penyusunan pedoman ini. Dasar yang dipakai masih bersifat kewenangan umum "
        "pembinaan. Untuk menyelaraskan konsiderans dengan Diktum KETIGA, disarankan "
        "menambahkan rujukan Pasal 373 Undang-Undang Nomor 23 Tahun 2014 dan ketentuan "
        "Peraturan Pemerintah Nomor 12 Tahun 2017 yang mengatur pembinaan dan pengawasan "
        "umum.")

    # IV. PENCERMATAN BATANG TUBUH
    section_header(doc, "IV. PENCERMATAN BATANG TUBUH")
    hanging_item(doc, "1.",
        "Judul menggunakan Kawasan Konservasi Daerah, sedangkan Diktum Menetapkan "
        "menggunakan Kawasan Konservasi di Daerah. Perbedaan ini bukan pilihan gaya, "
        "tetapi menyangkut objek pengaturan, sehingga perlu diseragamkan dan disertai "
        "definisi yang tegas.")
    hanging_item(doc, "2.",
        "Menimbang huruf a menyimpulkan kewenangan mengelola kawasan konservasi dari Pasal "
        "27 Undang-Undang Nomor 23 Tahun 2014. Ayat (1) dan ayat (2) huruf a memang memuat "
        "kewenangan provinsi mengelola sumber daya alam di laut, termasuk konservasi, "
        "tetapi ayat (3) membatasi jaraknya paling jauh 12 mil laut dan kewenangan "
        "penetapan kawasan tetap mengikuti rezim sektoral. Rumusan tersebut perlu "
        "dipersempit dan tidak digeneralisasi.")
    hanging_item(doc, "3.",
        "Menimbang huruf c merujuk Pasal 373 Undang-Undang Nomor 23 Tahun 2014 dan "
        "Peraturan Pemerintah Nomor 12 Tahun 2017 secara tepat sebagai dasar pembinaan "
        "umum dan pengawasan umum. Arah ini perlu dipertahankan dan dipertegas pada "
        "Diktum KETIGA serta Diktum KELIMA.")
    hanging_item(doc, "4.",
        "Diktum KESATU menyatakan Pedoman tercantum dalam Lampiran yang merupakan bagian "
        "tidak terpisahkan, padahal naskah memuat Lampiran I dan Lampiran II. Kedua "
        "lampiran perlu disebut secara eksplisit agar tidak menimbulkan keraguan mengenai "
        "status Lampiran II.")
    hanging_item(doc, "5.",
        "Diktum KEDUA menyebut ruang lingkup yang meliputi pemantauan dan evaluasi, "
        "sedangkan Tujuan Lampiran I setelah perubahan berkas 271126 menggunakan istilah "
        "pengendalian. Kedua rumusan perlu diselaraskan dengan taksonomi tahapan yang "
        "dipilih, termasuk penggunaan istilah supervisi pada Lampiran.")
    hanging_item(doc, "6.",
        "Diktum KETIGA menyatakan Pedoman digunakan sebagai instrumen pembinaan dan "
        "pengawasan oleh Menteri Dalam Negeri terhadap gubernur dan bupati/wali kota. "
        "Rumusan ini perlu dipresisikan dengan memperhatikan peran gubernur sebagai wakil "
        "Pemerintah Pusat, kedudukan bupati/wali kota yang tidak memiliki kewenangan "
        "pengelolaan laut, serta batas pembinaan teknis kementerian yang menyelenggarakan "
        "urusan kelautan dan perikanan.")
    hanging_item(doc, "7.",
        "Diktum KEEMPAT meminta gubernur dan bupati/wali kota menyelaraskan pelaksanaan "
        "pengelolaan kawasan konservasi daerah dengan mengacu pada Pedoman. Kata "
        "menyelaraskan berpotensi dibaca sebagai kewajiban tanpa batas, sehingga perlu "
        "ditambahkan klausul sesuai kewenangan masing-masing dan ketentuan peraturan "
        "perundang-undangan.")
    hanging_item(doc, "8.",
        "Diktum KELIMA menempatkan pembinaan umum dan pengawasan umum pada Direktur "
        "Jenderal Bina Pembangunan Daerah dengan koordinasi kementerian teknis. Rumusan ini "
        "tepat, tetapi perlu disertai penegasan bahwa pembinaan teknis tetap menjadi "
        "kewenangan kementerian teknis, sekaligus diselaraskan dengan jalur konsultasi "
        "pembentukan organisasi pada Lampiran I yang menggunakan Direktur Jenderal Otonomi "
        "Daerah untuk cabang dinas.")
    hanging_item(doc, "9.",
        "Diktum KEENAM menyebut pendanaan bersumber dari Anggaran Pendapatan dan Belanja "
        "Negara, Anggaran Pendapatan dan Belanja Daerah, dan sumber lain yang sah. Klausul "
        "ini perlu dilengkapi penegasan bahwa Keputusan Menteri tidak menetapkan alokasi "
        "dan tidak menambah kewajiban belanja daerah.")
    hanging_item(doc, "10.",
        "Diktum KETUJUH menyatakan Keputusan Menteri mulai berlaku pada tanggal "
        "ditetapkan. Karena Lampiran mengubah tata cara perencanaan dan pelaporan yang "
        "sedang berjalan, perlu dipertimbangkan ketentuan peralihan. Selain itu, pemisah "
        "diktum belum seragam: Diktum KESATU sampai KELIMA memakai tab, Diktum KEENAM "
        "memakai titik dua dan spasi, dan Diktum KETUJUH memakai titik dua dan tiga spasi.")

    # V. PENCERMATAN LAMPIRAN I DAN LAMPIRAN II
    section_header(doc, "V. PENCERMATAN LAMPIRAN I DAN LAMPIRAN II")
    hanging_item(doc, "1.", "Bagian Kelembagaan Lampiran I memuat tiga hal yang perlu dicermati.")
    hanging_item(doc, "a.",
        "Gubernur dapat membentuk cabang dinas kelautan dan perikanan, unit pelaksana "
        "teknis daerah pengelola kawasan konservasi daerah, dan menerapkan pola "
        "pengelolaan keuangan Badan Layanan Umum Daerah. Penempatan ketiga pilihan secara "
        "sejajar mencampur norma struktur organisasi dengan pola pengelolaan keuangan, "
        "karena Badan Layanan Umum Daerah adalah pola pengelolaan keuangan pada unit "
        "pelaksana teknis daerah, bukan bentuk organisasi tersendiri. Pencampuran ini "
        "dapat menimbulkan tafsir bahwa penerapan pola tersebut merupakan alternatif "
        "pembentukan organisasi.", level=2, size=12)
    hanging_item(doc, "b.",
        "Klasifikasi cabang dinas memakai ambang 5.000 kilometer persegi luas wilayah "
        "laut dan klasifikasi unit pelaksana teknis daerah memakai 15.000 jam kerja "
        "efektif per tahun, disertai syarat lokasi bukan ibukota provinsi serta syarat "
        "kabupaten/kota berciri kepulauan, perbatasan, terluar, tanpa akses transportasi "
        "darat, dan berjarak lebih dari 100 kilometer untuk Jawa, Bali, dan Nusa Tenggara "
        "atau lebih dari 150 kilometer di luar wilayah tersebut. Rangkaian syarat tersebut "
        "memakai kata dan/atau pada butir awal dan berakhir dengan kata dan, sehingga "
        "tidak jelas apakah syarat bersifat alternatif atau kumulatif. Seluruh ambang juga "
        "perlu dicocokkan dengan Peraturan Menteri Dalam Negeri Nomor 12 Tahun 2017.",
        level=2, size=12)
    hanging_item(doc, "c.",
        "Pembentukan cabang dinas dikonsultasikan secara tertulis kepada Menteri Dalam "
        "Negeri melalui Direktur Jenderal Otonomi Daerah, sedangkan pembentukan unit "
        "pelaksana teknis daerah dikonsultasikan kepada Menteri Dalam Negeri tanpa "
        "penyebutan unit. Di sisi lain, pembinaan pelaksanaan Pedoman berada pada Direktur "
        "Jenderal Bina Pembangunan Daerah. Jalur konsultasi, pejabat penerima, dan "
        "kelengkapan dokumen perlu diseragamkan agar tidak terjadi perbedaan praktik.",
        level=2, size=12)
    hanging_item(doc, "2.", "Bagian Sumber Daya Manusia serta Sarana dan Prasarana memuat dua catatan.")
    hanging_item(doc, "a.",
        "Penempatan pegawai yang telah memperoleh sertifikat kompetensi paling singkat "
        "tiga tahun dan evaluasi kinerja paling sedikit tiga tahun sekali menyentuh "
        "manajemen aparatur sipil negara. Ketentuan ini perlu dirumuskan sebagai acuan "
        "perencanaan kebutuhan dan pengembangan kompetensi, tanpa mengurangi kewenangan "
        "pejabat yang berwenang di bidang kepegawaian sesuai Undang-Undang Nomor 20 Tahun "
        "2023 tentang Aparatur Sipil Negara.", level=2, size=12)
    hanging_item(doc, "b.",
        "Ketentuan paling sedikit satu kendaraan dinas dan satu kapal bermesin pada setiap "
        "kawasan konservasi daerah berimplikasi langsung pada belanja daerah dan "
        "perhitungan indeks standar satuan harga. Norma semacam ini perlu disertai "
        "pertimbangan kapasitas fiskal, karakteristik kawasan, dan siklus penganggaran "
        "daerah. Pada paragraf yang sama juga terdapat fragmen kalimat gubernur n. yang "
        "menunjukkan naskah belum selesai disunting.", level=2, size=12)
    hanging_item(doc, "3.",
        "Bagian Data dan Informasi mewajibkan integrasi data kawasan konservasi dengan "
        "Sistem Informasi Pemerintahan Daerah. Alamat akses pada naskah berakhir pada kata "
        "melalui tanpa tautan, sehingga petunjuk tidak dapat dilaksanakan. Daftar isi data "
        "juga memuat frasa sebagaimana tersebut diatas yang tidak baku.")
    hanging_item(doc, "4.", "Bagian Perencanaan dan Penganggaran serta Penatausahaan memuat empat catatan.")
    hanging_item(doc, "a.",
        "Reviu oleh aparat pengawas intern pemerintah ditetapkan paling lama dua minggu "
        "dan penetapan Rencana Pengelolaan Kawasan Konservasi ditetapkan bersamaan dengan "
        "penetapan Rencana Strategis Perangkat Daerah paling lambat satu bulan setelah "
        "Peraturan Daerah tentang Rencana Pembangunan Jangka Menengah Daerah ditetapkan. "
        "Tenggat ini perlu dicocokkan dengan tahapan pada Peraturan Menteri Dalam Negeri "
        "Nomor 86 Tahun 2017, karena berpotensi bertabrakan dengan jadwal reviu dan "
        "penetapan dokumen perencanaan daerah.", level=2, size=12)
    hanging_item(doc, "b.",
        "Pembahasan Kebijakan Umum Anggaran dan Prioritas dan Plafon Anggaran Sementara "
        "diarahkan pada komisi dewan yang membidangi urusan kelautan dan perikanan. "
        "Ketentuan ini menyentuh tata tertib dan kewenangan dewan, sehingga sebaiknya "
        "dirumuskan sebagai pelaksanaan kewenangan yang berlaku, bukan sebagai pengaturan "
        "baru atas mekanisme anggaran daerah.", level=2, size=12)
    hanging_item(doc, "c.",
        "Dokumen Pelaksanaan Anggaran diminta memuat rencana pungutan pajak daerah "
        "dan/atau retribusi daerah setiap bulan dari pengelolaan kawasan konservasi, "
        "beserta data wajib pajak atau wajib retribusi dan data potensi serta tarif. "
        "Rumusan ini berpotensi dibaca sebagai pembentukan kewajiban pungutan baru, "
        "padahal jenis, objek, dan tarif pungutan hanya dapat ditetapkan melalui "
        "undang-undang dan peraturan daerah sesuai Undang-Undang Nomor 1 Tahun 2022 serta "
        "Peraturan Pemerintah Nomor 35 Tahun 2023. Keputusan Menteri tidak dapat menjadi "
        "dasar pungutan maupun menggantikan proses anggaran daerah.", level=2, size=12)
    hanging_item(doc, "d.",
        "Bagian Penatausahaan memuat evaluasi setiap triwulan yang dipimpin kepala "
        "perangkat daerah dan hasilnya disampaikan kepada kepala daerah melalui kepala "
        "Badan Perencanaan Pembangunan Daerah, sementara bagian pengendalian dan evaluasi "
        "juga mengatur evaluasi triwulanan oleh kepala perangkat daerah. Dua ketentuan ini "
        "perlu disatukan agar tidak terjadi duplikasi kewajiban dan pelaporan. Judul "
        "bagian yang memuat tanda kurung tidak berpasangan juga perlu diperbaiki.",
        level=2, size=12)
    hanging_item(doc, "5.", "Bagian Pengendalian, Evaluasi, dan Pelaporan memuat empat catatan.")
    hanging_item(doc, "a.",
        "Terdapat tiga jalur pelaporan dengan periode dan penerima berbeda, yaitu laporan "
        "hasil evaluasi tahunan gubernur kepada Menteri Dalam Negeri melalui Direktur "
        "Jenderal Bina Pembangunan Daerah dan kepada menteri yang menyelenggarakan urusan "
        "kelautan dan perikanan paling lambat dua bulan setelah tahun anggaran berakhir, "
        "laporan hasil evaluasi kepada Menteri Dalam Negeri setiap semester, dan laporan "
        "hasil evaluasi tim koordinasi paling lambat minggu pertama Juli. Perbedaan "
        "keluaran, periode, dan penerima perlu dikonsolidasikan dalam satu tabel siklus "
        "pelaporan beserta penanggung jawab dan dasar pengaturannya.", level=2, size=12)
    hanging_item(doc, "b.",
        "Penomoran subbagian memakai angka 6.1.1, 6.2, dan 6.3, tetapi bagian sebelumnya "
        "tidak bernomor dan angka 6.1 tidak pernah muncul sebagai judul. Penomoran perlu "
        "disesuaikan dengan struktur bagian pada Lampiran I.", level=2, size=12)
    hanging_item(doc, "c.",
        "Tabel 6 memuat baris rata-rata capaian kinerja dan predikat kinerja, tetapi "
        "ambang dan kategori predikat tidak dijelaskan pada bagian mana pun. Kriteria "
        "predikat perlu ditetapkan agar penilaian tidak dilakukan secara bebas.",
        level=2, size=12)
    hanging_item(doc, "d.",
        "Kewajiban pemerintah daerah melaksanakan pengendalian dan evaluasi dirumuskan "
        "dengan kata wajib. Apabila Pedoman hendak dipertahankan sebagai acuan pembinaan, "
        "kata wajib sebaiknya diganti dengan rumusan pelaksanaan sesuai kewenangan atau "
        "ditegaskan dasar kewajibannya.", level=2, size=12)
    hanging_item(doc, "6.", "Bagian Pembinaan dan Pengawasan memuat empat catatan.")
    hanging_item(doc, "a.",
        "Lingkup pembinaan dan pengawasan oleh Menteri Dalam Negeri melalui Direktur "
        "Jenderal Bina Pembangunan Daerah dibatasi pada perencanaan, pengendalian, dan "
        "evaluasi. Lingkup tersebut belum mencakup kelembagaan, sumber daya manusia, dan "
        "pelaksanaan, padahal bagian lain Lampiran mengatur materi tersebut secara rinci.",
        level=2, size=12)
    hanging_item(doc, "b.",
        "Gubernur melimpahkan pelaksanaan kewenangan pengawasan yang ditugaskan kepada "
        "pemerintah desa sebagai tugas pembantuan dengan pendanaan yang bersumber dari "
        "Anggaran Pendapatan dan Belanja Daerah provinsi. Penggunaan kata melimpahkan "
        "bersamaan dengan tugas pembantuan mencampur dua bentuk penyerahan kewenangan yang "
        "berbeda. Ketentuan ini perlu dirumuskan ulang dengan menyebut bentuk hukum "
        "penugasan, urusan yang ditugaskan, penerima tugas, pendanaan, pelaporan, "
        "pembinaan, dan pertanggungjawaban, serta dicocokkan dengan Undang-Undang Nomor 6 "
        "Tahun 2014 tentang Desa beserta peraturan pelaksanaannya.", level=2, size=12)
    hanging_item(doc, "c.",
        "Menteri Dalam Negeri dan gubernur menetapkan tim koordinasi peningkatan peran "
        "pemerintahan daerah dalam pengelolaan kawasan konservasi daerah, dengan evaluasi "
        "paling sedikit satu kali dalam satu tahun. Pembentukan tim perlu disertai dasar "
        "pembentukan, susunan keanggotaan, pembebanan biaya, dan penegasan hubungannya "
        "dengan tim koordinasi yang telah ada, serta perbaikan frasa Kementerian/Lembaga "
        "Non-Kementerian yang tidak lazim.", level=2, size=12)
    hanging_item(doc, "d.",
        "Laporan hasil evaluasi dinyatakan sebagai bagian tidak terpisahkan dari Laporan "
        "Penyelenggaraan Pemerintahan Daerah pada urusan kelautan dan perikanan. Ketentuan "
        "ini perlu diselaraskan dengan tata cara penyusunan laporan penyelenggaraan "
        "pemerintahan daerah dan dengan tiga jalur pelaporan yang telah diuraikan pada "
        "angka 5 huruf a.", level=2, size=12)
    hanging_item(doc, "7.", "Lampiran II memuat lima catatan teknis.")
    hanging_item(doc, "a.",
        "Tabel 1, Tabel 2, Tabel 4, dan Tabel 5 pada dasarnya telah mengikuti siklus "
        "perencanaan jangka menengah dan tahunan daerah. Keempat tabel tersebut dapat "
        "dipertahankan sepanjang penomoran kolom dan penamaan tahun konsisten.",
        level=2, size=12)
    hanging_item(doc, "b.",
        "Keterangan Tabel 3 menyatakan kolom 6, kolom 8, kolom 10, kolom 12, dan kolom 15 "
        "diisi target kinerja, sekaligus menyatakan kolom 7, kolom 9, kolom 11, kolom 13, "
        "dan kolom 15 diisi besaran anggaran. Kolom 15 dengan demikian dirujuk dua kali. "
        "Kepala tabel menunjukkan pasangan target dan rupiah untuk lima tahun, sehingga "
        "target berakhir pada kolom 14 dan kolom 15 diperuntukkan bagi rupiah. Rujukan "
        "kolom perlu dikoreksi tanpa mengubah data sumber.", level=2, size=12)
    hanging_item(doc, "c.",
        "Tabel 6 memuat penomoran sampai kolom 25 dengan rumus pada kolom 21 sampai kolom "
        "24, sedangkan baris nomor pertama hanya mencantumkan sampai kolom 20. Keterangan "
        "kolom 21 sampai kolom 24 belum diuraikan lengkap, dan istilah tahun n-1 serta "
        "tahun n-2 belum dijelaskan. Akibatnya formula tidak dapat diuji secara "
        "independen.", level=2, size=12)
    hanging_item(doc, "d.",
        "Keterangan Tabel 7 pada kolom 6 menyebut target rencana tahunan tahun ke-2, "
        "sedangkan kepala tabel menyebut target rencana tahunan tahun n-2. Rumus pada "
        "kolom 8 sampai kolom 11 juga belum menjelaskan perlakuan sel kosong dan "
        "pembulatan.", level=2, size=12)
    hanging_item(doc, "e.",
        "Blok pengesahan antartabel tidak seragam. Tabel 3 memuat Disahkan oleh Gubernur "
        "dan Disusun oleh Kepala Dinas, Tabel 6 memuat Disetujui oleh Gubernur, Diketahui "
        "oleh Kepala Bappeda, dan Disusun oleh Kepala Dinas, sedangkan Tabel 7 hanya "
        "memuat Disusun oleh Kepala Dinas. Peran gubernur, kepala Badan Perencanaan "
        "Pembangunan Daerah, dan kepala dinas perlu diseragamkan sesuai kewenangan pada "
        "setiap tahapan.", level=2, size=12)
    hanging_item(doc, "8.",
        "Pada aspek editorial dijumpai kekeliruan ketik dan ketidakseragaman penulisan, "
        "antara lain penahapan pelaksaaan, belum terrcapai, adau, pencapain, peisisir, "
        "kewenanganya, diatas, tahun berjalanm, programdan, penulisan 2 (dua bulan) yang "
        "tanda kurungnya tidak berpasangan, penulisan kata kawasan konservasi daerah "
        "dengan singkatan KKD dalam tanda kurung secara berulang, serta penggunaan huruf "
        "kapital yang tidak konsisten pada kata lampiran. Penggunaan istilah Pemerintahan "
        "Daerah dan Pemerintah Daerah juga belum konsisten dengan subjek yang diberi peran. "
        "Seluruh temuan editorial ini tidak mengubah norma, tetapi menurunkan mutu naskah "
        "dinas dan perlu diselesaikan sebelum paraf koordinasi.")

    # VI. MATRIKS TELAAH
    section_header(doc, "VI. MATRIKS TELAAH DAN USULAN PENYEMPURNAAN")
    hanging_item(doc, "1.",
        "Matriks berikut merangkum temuan pada angka I sampai dengan V beserta usulan "
        "penyempurnaannya. Kolom dasar pemeriksaan memuat bagian naskah yang ditelaah dan "
        "peraturan yang dijadikan pembanding.")
    hanging_item(doc, "2.",
        "Keterangan status: Klarifikasi berarti memerlukan penjelasan atau konfirmasi "
        "pemrakarsa; Verifikasi berarti memerlukan pencocokan dengan naskah resmi atau "
        "dokumen pendukung; Perbaikan berarti dapat diselesaikan melalui penyuntingan "
        "naskah.")
    para(doc, "", space_after=4)
    build_table(
        doc,
        MATRIX_HEADERS,
        MATRIX_ROWS,
        widths_pt=[20, 78, 188, 128, 46],
        header_size=8.0,
        body_size=7.5,
        center_cols=(0, 4),
    )
    para(doc, "", space_after=8)

    # VII. SIMPULAN DAN REKOMENDASI
    section_header(doc, "VII. SIMPULAN DAN REKOMENDASI")
    hanging_item(doc, "1.",
        "Arah pengaturan Pedoman Peningkatan Peran Pemerintahan Daerah dalam Pengelolaan "
        "Kawasan Konservasi Daerah selaras dengan tugas pembinaan umum dan pengawasan umum "
        "Direktorat Jenderal Bina Pembangunan Daerah. Kebutuhan pengaturan juga "
        "terjustifikasi oleh kondisi pengelolaan kawasan yang belum terintegrasi dalam "
        "perencanaan dan penganggaran daerah.")
    hanging_item(doc, "2.",
        "Rancangan belum dapat direkomendasikan untuk diproses ke tahap penetapan. "
        "Penundaan bukan disebabkan oleh ketiadaan Lampiran, melainkan oleh tiga isu "
        "pokok, yaitu ketepatan bentuk instrumen dan daya ikatnya, ketepatan dasar "
        "kewenangan pembinaan serta penugasan kepada pemerintah desa, dan konsistensi "
        "rumusan beserta kelengkapan teknis naskah.")
    hanging_item(doc, "3.",
        "Delapan belas butir temuan pada matriks angka VI perlu diselesaikan terlebih "
        "dahulu. Temuan yang bersifat editorial dan teknis dapat diselesaikan melalui "
        "penyuntingan, sedangkan temuan yang bersifat klarifikasi dan verifikasi "
        "memerlukan penjelasan Direktorat Sinkronisasi Urusan Pemerintahan Daerah II "
        "selaku pemrakarsa.")
    hanging_item(doc, "4.",
        "Status berkas perlu dikonfirmasi secara tertulis dan dicatat dalam register versi, "
        "mengingat berkas 271126 bukan revisi substantif atas berkas 241126. Konfirmasi "
        "diperlukan agar telaah akhir dilakukan terhadap naskah yang benar.")
    hanging_item(doc, "5.",
        "Setelah penyempurnaan dan konfirmasi versi dilakukan, telaah akhir dapat "
        "dilaksanakan untuk memastikan seluruh temuan telah tertangani dan naskah siap "
        "diproses sesuai ketentuan pembentukan produk hukum di lingkungan Kementerian "
        "Dalam Negeri.")
    hanging_item(doc, "6.",
        "Nomor dan tanggal Nota Dinas ini diisi sesuai register korespondensi resmi pada "
        "saat penandatanganan. Seluruh temuan dalam telaahan ini merupakan hasil "
        "pemeriksaan dokumen dan pencocokan metadata peraturan, bukan verifikasi pasal "
        "pada naskah konsolidasi.")

    # VIII. BAHAN YANG DIPERIKSA
    section_header(doc, "VIII. BAHAN YANG DIPERIKSA")
    bahan = [
        "Berkas 271126 RKepmendagri Pedoman Peningkatan KKD, sidik digital SHA-256 "
        "fa63400390c13d8cc85d651085f912dd39b760df3142d573633bf1bef23e496b, ukuran "
        "6.634.354 bita, metadata 27 November 2026.",
        "Berkas 241126 RKepmendagri Pedoman Peningkatan KKD, sidik digital SHA-256 "
        "8e7d11413513a1c6ee6a28ba294649a640946ce4f38ae48a46784ca2e02e821f.",
        "Rancangan awal 231026, sidik digital SHA-256 "
        "9af3fb66511af74bbefea5cec0a3713096c5394e6f840a0e79f7e1214fb28ab6.",
        "Nota Dinas Direktur Sinkronisasi Urusan Pemerintahan Daerah II Nomor "
        "500.5/235-17/SD.III/SUPD.II/2026 tanggal 25 November 2026 beserta lembar "
        "disposisi Sekretaris Direktorat Jenderal tanggal 27 November 2026.",
        "Hasil ekstraksi berkas 271126 dan berkas 241126 beserta indeks ekstraksi pada "
        "folder storage/reports/kawasan_konservasi_extracted.",
        "Laporan telaah awal Kepmendagri Kawasan Konservasi pada storage/reports, yang "
        "memuat perbandingan tiga versi dan batas validasi.",
        "Halaman metadata resmi pada portal Peraturan.go.id untuk Undang-Undang Nomor 23 "
        "Tahun 2014, Peraturan Pemerintah Nomor 12 Tahun 2017, Undang-Undang Nomor 6 Tahun "
        "2014, Peraturan Pemerintah Nomor 18 Tahun 2016, Peraturan Pemerintah Nomor 72 "
        "Tahun 2019, Peraturan Menteri Dalam Negeri Nomor 12 Tahun 2017, Peraturan Menteri "
        "Dalam Negeri Nomor 79 Tahun 2018, Peraturan Pemerintah Nomor 12 Tahun 2019, dan "
        "Peraturan Pemerintah Nomor 35 Tahun 2023. Pemeriksaan terbatas pada judul, status, "
        "tanggal, dan relasi antarperaturan.",
        "Catatan batas: tidak ada hasil pencarian basis data pengetahuan yang dipakai "
        "sebagai sumber hukum; kutipan pasal dalam telaahan ini berstatus pemeriksaan awal "
        "dan wajib dicocokkan dengan naskah konsolidasi sebelum dipakai dalam naskah final.",
    ]
    for idx, text in enumerate(bahan, start=1):
        hanging_item(doc, f"{idx}.", text, size=12, space_after=3)

    para(doc, "", space_after=2)
    for text, bold, gap in [
        ("Analis Hukum Ahli Madya,", False, 16),
        ("Lady Diana Handayani, MH", True, 2),
        ("Pembina Tingkat I (IV/b)", False, 2),
        ("NIP. 19830306 200812 2 001", False, 0),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Inches(3.55)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(gap)
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.keep_with_next = bold or gap != 0
        run = p.add_run(text)
        set_run(run, size_pt=12, bold=bold)
    return doc


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = build_nota_dinas()
    build_lampiran(doc)
    add_page_number_footer(doc)
    doc.save(str(OUTPUT_DOCX))
    print(f"DOCX tersimpan: {OUTPUT_DOCX}")

    if ONEDRIVE_DIR.is_dir():
        target = ONEDRIVE_DIR / OUTPUT_DOCX.name
        shutil.copy2(str(OUTPUT_DOCX), str(target))
        print(f"DOCX disalin ke OneDrive: {target}")

    proc = subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "pdf",
         "--outdir", str(OUTPUT_DIR), str(OUTPUT_DOCX)],
        capture_output=True, text=True, timeout=180,
    )
    if proc.returncode == 0 and OUTPUT_PDF.is_file():
        print(f"PDF tersimpan: {OUTPUT_PDF}")
        if ONEDRIVE_DIR.is_dir():
            shutil.copy2(str(OUTPUT_PDF), str(ONEDRIVE_DIR / OUTPUT_PDF.name))
            print(f"PDF disalin ke OneDrive: {ONEDRIVE_DIR / OUTPUT_PDF.name}")
    else:
        print(f"Konversi PDF gagal: {proc.stderr.strip() or proc.stdout.strip()}")


if __name__ == "__main__":
    main()
