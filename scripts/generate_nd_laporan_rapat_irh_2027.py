#!/usr/bin/env python3
"""Generator Nota Dinas Laporan Hasil Rapat IRH Tahun 2027 (Tier 1 PUU -> Sesditjen).

Mengisi master template `master_nd_laporan_rapat_with_placeholders.docx` tanpa
menghapus atau menimpa kop Garuda vektor (`<w:drawing>`), lalu menyusun seksi
Pelaksanaan Kegiatan, Hasil Pembahasan, Tanggapan dan Rekomendasi, paragraf
penutup, blok tanda tangan, dan Lampiran matriks komponen.

Substansi bersumber dari berkas di storage/arsip_korespondensi/irh2027/.
Rujukan halaman dicatat pada komentar tiap blok data.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
TPL = (ROOT / "storage/templates/naskah_dinas/nota_dinas"
       / "master_nd_laporan_rapat_with_placeholders.docx")
OUT_DIR = ROOT / "storage/naskah_dinas_output"
IMG_ZOOM = ROOT / "storage/arsip_korespondensi/irh2027/03-bukti-kehadiran-daring-zoom.png"
OUT = OUT_DIR / "ND_Laporan_Rapat_IRH_2027_20261201.docx"

FONT = "Arial"
TANGGAL = "1 Desember 2026"
NOMOR_MARKER = "000.1.5/               /PUU"

JUDUL_KEGIATAN = (
    "Rapat Persiapan dan Pemenuhan Data Dukung Indeks Reformasi Hukum Tahun 2027 "
    "di Lingkungan Kementerian Dalam Negeri"
)

# Rujukan: Surat 100.4.2/2006/Biro Hukum hlm. 1; Surat 100.4.3/2652/Biro Hukum hlm. 1
PEMBUKA = (
    "Menindaklanjuti Surat Undangan Kepala Biro Hukum Sekretariat Jenderal Kementerian Dalam "
    "Negeri Nomor 100.4.2/2006/Biro Hukum tanggal 30 November 2026 hal Undangan Rapat dan Surat "
    "Kepala Biro Hukum Nomor 100.4.3/2652/Biro Hukum tanggal 24 November 2026 hal Persiapan Data "
    "Dukung Indeks Reformasi Hukum Tahun 2027, yang merupakan tindak lanjut Surat Undangan Badan "
    "Pembinaan Hukum Nasional Nomor PHN-UM.01-1127 tanggal 5 Oktober 2026 hal Undangan Rapat "
    "Sosialisasi Mekanisme Penilaian dan Penyiapan Data Dukung Indeks Reformasi Hukum Tahun 2027 "
    "serta rapat persiapan tanggal 13 Oktober 2026 berdasarkan Surat Nomor "
    "100.4.8/2250/2250/Biro Hukum tanggal 12 Oktober 2026, dengan hormat kami laporkan beberapa "
    "hal sebagai berikut:"
)

# Rujukan: Surat 100.4.2/2006/Biro Hukum hlm. 1-2; tangkapan layar Zoom (15 peserta)
PELAKSANAAN_1 = (
    "Kegiatan " + JUDUL_KEGIATAN + " telah dilaksanakan pada hari Selasa, 1 Desember 2026, pukul "
    "13.00 WIB s.d. selesai, bertempat di Ruang Rapat Biro Hukum Gedung B Lantai 7, Jalan Medan "
    "Merdeka Utara Nomor 7, Jakarta Pusat, serta diikuti secara daring melalui Zoom Meeting."
)
PELAKSANAAN_2 = (
    "Kegiatan dihadiri oleh peserta sebagaimana Daftar Peserta Rapat yang tercantum dalam lampiran "
    "Surat Undangan, yang mengikuti secara luring di Ruang Rapat Biro Hukum Gedung B Lantai 7 dan "
    "secara daring melalui Zoom Meeting sebanyak 15 akun peserta. Daftar peserta dimaksud memuat 20 "
    "jabatan yang terdiri atas Sekretaris Direktorat Jenderal dan pejabat pada unit kerja Eselon I "
    "di lingkungan Kementerian Dalam Negeri. Dokumentasi kehadiran daring disampaikan dalam "
    "Lampiran."
)

# Rujukan: paparan BPHN hlm. 1 (judul materi) dan hlm. 2 (dasar hukum)
PAPARAN_INTRO = (
    "Pembahasan mengacu pada materi Sosialisasi Penilaian Indeks Reformasi Hukum pada "
    "Kementerian/Lembaga Tahun 2027 yang disusun Tim Sekretariat Nasional Indeks Reformasi Hukum "
    "Badan Pembinaan Hukum Nasional, dengan pokok-pokok sebagai berikut:"
)

# (sub-judul, [butir]); jumlah butir per seksi: 2, 3, 4, 4 sesuai slot template.
# Rujukan: paparan BPHN hlm. 4 (predikat), 8-9 (tahapan), 12 (verifikasi), 17-24 (variabel);
#          Surat 100.4.3/2652/Biro Hukum hlm. 1 (tenggat) dan hlm. 3-8 (matriks).
PAPARAN = [
    (
        "Perubahan Variabel dan Indikator Penilaian Indeks Reformasi Hukum Tahun 2027",
        [
            "perubahan variabel dan indikator penilaian Tahun 2027 menjadi dasar dilaksanakannya "
            "rapat persiapan dan pemenuhan data dukung, sebagaimana dinyatakan dalam Surat Nomor "
            "100.4.3/2652/Biro Hukum",
            "pembaruan nilai dan predikat dari tujuh kategori pada Tahun 2026 menjadi lima kategori "
            "pada Tahun 2027, yaitu A dengan rentang 81 sampai dengan 100 berkategori Sangat Baik, B "
            "dengan rentang 61 sampai dengan 80 berkategori Baik, C dengan rentang 41 sampai dengan "
            "60 berkategori Cukup, D dengan rentang 21 sampai dengan 40 berkategori Buruk, dan E "
            "dengan rentang 0 sampai dengan 20 berkategori Sangat Buruk",
        ],
    ),
    (
        "Komponen Penilaian Indeks Reformasi Hukum Tahun 2027",
        [
            "penilaian terdiri atas empat variabel dan dua belas indikator dengan bobot Variabel I "
            "sebesar 25, Variabel II sebesar 25, Variabel III sebesar 30, dan Variabel IV sebesar 20",
            "Variabel I menilai tingkat koordinasi kementerian dan lembaga dengan Kementerian Hukum "
            "melalui tiga indikator, yaitu kesesuaian pelaksanaan harmonisasi dengan program "
            "perencanaan atau izin prakarsa, kehadiran pimpinan tinggi pemrakarsa pada rapat pleno "
            "pengharmonisasian, dan kegiatan partisipasi masyarakat, sedangkan Variabel II menilai "
            "kompetensi Perancang Peraturan Perundang-undangan dan Analis Hukum melalui lima "
            "indikator, yaitu keterlibatan jabatan fungsional tertentu Perancang, pemutakhiran data "
            "Perancang, keikutsertaan Perancang dalam pengembangan kompetensi, keterlibatan Analis "
            "Hukum dalam Manjau Undang-Undang dan/atau Analisis dan Evaluasi Peraturan "
            "Perundang-undangan, serta keikutsertaan Analis Hukum dalam pengembangan kompetensi",
            "Variabel III menilai kualitas re-regulasi atau deregulasi berdasarkan hasil reviu melalui "
            "tiga indikator, sedangkan Variabel IV menilai pengelolaan JDIH terintegrasi yang nilainya "
            "merupakan konversi Penilaian Kinerja Anggota JDIHN, yaitu 20 untuk nilai 81 sampai "
            "dengan 100, 17 untuk nilai 61 sampai dengan 80, 14 untuk nilai 41 sampai dengan 60, 11 "
            "untuk nilai 21 sampai dengan 40, 9 untuk nilai 1 sampai dengan 20, dan nihil apabila "
            "tidak menyampaikan pelaporan JDIH",
        ],
    ),
]

PAPARAN += [
    (
        "Tata Cara Penyiapan dan Pengunggahan Data Dukung",
        [
            "penyiapan data dukung berpedoman pada Peraturan Menteri Hukum Nomor 21 Tahun 2026 tentang "
            "Pembangunan Hukum Nasional yang mulai berlaku pada tanggal 15 Oktober 2026 dan "
            "menggantikan Peraturan Menteri Hukum Nomor 44 Tahun 2025, serta Pedoman Menteri Hukum "
            "Nomor M.HH-9.OT.03.01 Tahun 2026 tentang Penilaian Indeks Reformasi Hukum pada "
            "Kementerian/Lembaga yang ditetapkan berdasarkan Pasal 8 ayat (3) peraturan menteri "
            "tersebut dan dapat diakses melalui laman resmi Badan Pembinaan Hukum Nasional",
            "penyampaian data dukung dari unit kerja kepada Biro Hukum dilakukan melalui tautan "
            "sebagaimana tercantum dalam Surat Nomor 100.4.3/2652/Biro Hukum, sedangkan pengunggahan "
            "ke Aplikasi IRH wajib berupa satu dokumen PDF tunggal untuk setiap indikator tanpa "
            "tautan penyimpanan awan maupun berkas terkompresi",
            "kelengkapan data dukung wajib mencapai seratus persen, dan data dukung yang tidak lengkap "
            "berisiko dinilai dengan catatan verifikator atau tidak dapat dinilai",
            "kementerian dan lembaga menetapkan Tim Kerja dan Tim Asesor Indeks Reformasi Hukum "
            "sebagai prasyarat sebelum pengunggahan data dukung pada aplikasi penilaian",
        ],
    ),
    (
        "Tenggat Waktu dan Jadwal Penilaian",
        [
            "batas waktu penyampaian data dukung di lingkungan Kementerian Dalam Negeri ditetapkan "
            "paling lambat hari Rabu, 30 Desember 2026",
            "jadwal penilaian nasional mencakup pengunggahan data dukung oleh Tim Kerja pada 22 Maret "
            "sampai dengan 16 April 2027, penilaian mandiri oleh Tim Asesor pada 26 April sampai "
            "dengan 9 Mei 2027, masa sanggah pada 24 Mei sampai dengan 4 Juni 2027, dan penetapan "
            "hasil penilaian pada 21 sampai dengan 30 Juni 2027",
            "tahapan penilaian Tahun 2027 meliputi perencanaan pada Januari sampai dengan Februari, "
            "pelaksanaan pada Maret sampai dengan Juni, evaluasi pada Juli, dan tindak lanjut pada "
            "Agustus sampai dengan November",
            "koordinasi dan konsultasi dapat dilakukan melalui narahubung Biro Hukum, Salsabila "
            "Khairunnisa, S.H., nomor 0812-9905-1500, dan melalui tautan pedoman "
            "https://s.bphn.go.id/PedomanIRHKL2027",
        ],
    ),
]

# ------------------------------------------------- seksi tanggapan & rekomendasi
TANGGAPAN_INTRO = (
    "Dengan memperhatikan komponen penilaian Tahun 2027 dan batas waktu penyampaian data dukung, "
    "perwakilan Direktorat Jenderal Bina Pembangunan Daerah menyampaikan tanggapan dan rekomendasi "
    "sebagai berikut:"
)

TANGGAPAN = [
    (
        "Inventarisasi Data Dukung per Komponen Penilaian",
        [
            "setiap direktorat menelusuri dan mendata data dukung yang telah dimiliki untuk dua belas "
            "indikator, dengan berpedoman pada Matriks Data Dukung Indeks Reformasi Hukum Tahun 2027 "
            "sebagaimana tercantum dalam Lampiran Surat Nomor 100.4.3/2652/Biro Hukum",
            "data dukung yang telah tersedia diinventarisasi beserta lokasi penyimpanannya, sedangkan "
            "data dukung yang belum tersedia dicatat sebagai kekurangan yang wajib dipenuhi beserta "
            "unit penyedianya",
            "setiap indikator disiapkan sebagai satu dokumen PDF tunggal agar memenuhi ketentuan "
            "verifikasi, dan data dukung yang bersifat kumulatif dipastikan terpenuhi seluruhnya, "
            "antara lain pada indikator kesesuaian pelaksanaan harmonisasi dan kehadiran pimpinan "
            "tinggi pada rapat pleno pengharmonisasian",
        ],
    ),
    (
        "Penunjukan Penanggung Jawab per Komponen Penilaian",
        [
            "Direktorat Jenderal Bina Pembangunan Daerah menetapkan penanggung jawab pada setiap "
            "komponen penilaian sebagai penghubung dengan Biro Hukum selaku koordinator penyiapan "
            "data dukung di lingkungan Kementerian Dalam Negeri",
            "penanggung jawab pada komponen yang bersifat lintas direktorat dikoordinasikan oleh Tim "
            "Kerja Perundang-undangan, sedangkan komponen yang bersifat kewenangan masing-masing "
            "direktorat diserahkan kepada direktorat terkait",
            "penetapan penanggung jawab dituangkan dalam surat tugas agar dokumen keterlibatan jabatan "
            "fungsional tertentu Perancang Peraturan Perundang-undangan dan Analis Hukum sekaligus "
            "dapat dijadikan data dukung Variabel II",
        ],
    ),
    (
        "Jadwal Internal Sebelum Tenggat 30 Desember 2026",
        [
            "inventarisasi dan rekapitulasi data dukung diselesaikan pada minggu pertama Desember 2026",
            "verifikasi kelengkapan serta penggabungan data dukung menjadi satu dokumen PDF tunggal "
            "per indikator diselesaikan pada minggu kedua Desember 2026",
            "penyerahan data dukung kepada Biro Hukum dilakukan paling lambat tanggal 23 Desember 2026 "
            "agar tersedia waktu perbaikan sebelum batas waktu 30 Desember 2026",
            "seluruh tahapan dikoordinasikan secara berkala dengan Biro Hukum dan dilaporkan kepada "
            "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
        ],
    ),
]

# ------------------------------------------------------------ lampiran matriks
# Rujukan: MATRIKS DATA DUKUNG IRH TAHUN 2027, Surat 100.4.3/2652/Biro Hukum hlm. 3-8
# (komponen penilaian, data dukung yang disiapkan, unit/penanggung jawab)
LAMPIRAN_ROWS = [
    (
        "Variabel I Indikator 1\nTingkat persentase kesesuaian pelaksanaan harmonisasi RUU, RPP, "
        "RPerpres, RPermen/RPerbadan/RPerlembaga/RPerkomisi dengan program perencanaan atau Izin "
        "Prakarsa",
        "Dokumen program penyusunan berupa SK DPR tentang Prolegnas, Keppres tentang Progsun "
        "PP/Perpres, SK tentang Progsun Peraturan Menteri/Badan/Lembaga/Komisi, dan/atau Izin "
        "Prakarsa; serta surat undangan rapat harmonisasi dari Kementerian Hukum disertai konsep "
        "rancangan atau surat selesai harmonisasi. Bersifat kumulatif.",
        "Seluruh K/L pemrakarsa RUU, RPP, RPerpres, dan RPermen",
    ),
    (
        "Variabel I Indikator 2\nTingkat persentase kehadiran pimpinan tinggi K/L pemrakarsa yang "
        "memiliki kewenangan pengambilan keputusan dalam rapat pleno pengharmonisasian",
        "Surat undangan rapat pleno harmonisasi dari Kementerian Hukum; daftar hadir yang "
        "menunjukkan kehadiran pimpinan tinggi; notulensi atau foto kegiatan. Bersifat kumulatif.",
        "Seluruh K/L pemrakarsa RUU, RPP, RPerpres, dan RPermen",
    ),
    (
        "Variabel I Indikator 3\nTingkat persentase kegiatan partisipasi masyarakat secara daring "
        "dan/atau luring dalam pembentukan RUU, RPP, RPerpres, RPermen/RPerbadan/RPerlembaga/"
        "RPerkomisi",
        "Notulensi atau foto kegiatan konsultasi publik; atau tangkapan layar aplikasi partisipasi "
        "masyarakat.",
        "Seluruh K/L pemrakarsa RUU, RPP, RPerpres, dan RPermen",
    ),
    (
        "Variabel II Indikator 1\nTingkat persentase keterlibatan JFT Perancang Peraturan "
        "Perundang-undangan dalam proses pembentukan peraturan perundang-undangan dan penyusunan "
        "instrumen hukum lainnya",
        "SK Tim, surat tugas, atau surat perintah keterlibatan JFT Perancang Peraturan "
        "Perundang-undangan yang ditandatangani minimal pimpinan tinggi pratama.",
        "Seluruh K/L pemrakarsa RUU, RPP, RPerpres, dan RPermen",
    ),
    (
        "Variabel II Indikator 2\nTingkat persentase JFT Perancang Peraturan Perundang-undangan yang "
        "telah memutakhirkan data",
        "Matriks Data Fungsional Perancang Peraturan Perundang-undangan yang memuat nama, NIP, unit "
        "kerja, pendidikan terakhir, mekanisme pengangkatan dan nomor SK jabatan fungsional, SK "
        "kenaikan jenjang, pangkat/golongan, penetapan angka kredit, sasaran kinerja pegawai, "
        "pelatihan fungsional, dan akun e-perancang beserta tangkapan layar aplikasi.",
        "Instansi pembina dan Biro SDM",
    ),
    (
        "Variabel II Indikator 3\nTingkat persentase keikutsertaan JFT Perancang Peraturan "
        "Perundang-undangan dalam kegiatan pengembangan kompetensi",
        "Surat tugas, surat perintah, sertifikat, surat undangan, atau disposisi mengikuti kegiatan "
        "pengembangan kompetensi.",
        "Biro SDM, BPSDM, dan Biro Hukum",
    ),
]

LAMPIRAN_ROWS += [
    (
        "Variabel II Indikator 4\nPersentase keterlibatan JFT Analis Hukum dalam melakukan Manjau UU "
        "dan/atau AE PUU dan instrumen hukum lainnya",
        "SK Tim, surat tugas, atau surat perintah keterlibatan Analis Hukum yang ditandatangani "
        "minimal pimpinan tinggi pratama.",
        "Seluruh K/L pemrakarsa RUU, RPP, RPerpres, dan RPermen",
    ),
    (
        "Variabel II Indikator 5\nPersentase keikutsertaan Analis Hukum dalam kegiatan pengembangan "
        "kompetensi",
        "Surat tugas, surat perintah, sertifikat, surat undangan, atau disposisi mengikuti kegiatan "
        "pengembangan kompetensi; serta rekap data Analis Hukum yang ditandatangani pejabat minimal "
        "setingkat eselon II di bidang yang membawahi urusan SDM/kepegawaian.",
        "Biro SDM, BPSDM, dan Biro Hukum",
    ),
    (
        "Variabel III Indikator 1\nPersentase jumlah peraturan perundang-undangan yang berhasil "
        "dilakukan Manjau UU dan/atau AE PUU sesuai yang direncanakan pada satu tahun sebelum tahun "
        "penilaian",
        "Dokumen rencana kegiatan Manjau UU dan/atau AE PUU; daftar peraturan perundang-undangan yang "
        "berhasil dilakukan Manjau UU dan/atau AE PUU; laporan hasil Manjau UU dan/atau AE PUU yang "
        "sekurang-kurangnya memuat judul, latar belakang, pembahasan atau kajian dampak, dan "
        "kesimpulan yang memuat rekomendasi.",
        "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil",
    ),
    (
        "Variabel III Indikator 2\nPersentase kegiatan partisipasi masyarakat secara daring dan/atau "
        "luring dalam kegiatan Manjau UU dan/atau AE PUU",
        "Notulensi atau foto kegiatan konsultasi publik; atau tangkapan layar aplikasi partisipasi "
        "masyarakat.",
        "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil",
    ),
    (
        "Variabel III Indikator 3\nPersentase rekomendasi hasil Manjau UU dan/atau AE PUU yang "
        "ditindaklanjuti",
        "Tindak lanjut regulatif berupa matriks tindak lanjut hasil Manjau dan/atau AE, dokumen "
        "pengusulan penyusunan legislasi atau peraturan perundang-undangan, serta naskah akademik "
        "atau keterangan; dan/atau tindak lanjut non-regulatif berupa dokumen peningkatan SDM, "
        "dokumen koordinasi antarlembaga, dan dokumen peningkatan sarana dan prasarana.",
        "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil",
    ),
    (
        "Variabel IV\nPengelolaan JDIH terintegrasi sesuai dengan Standar Pengelolaan Dokumen dan "
        "Informasi Hukum",
        "Nilai Variabel IV merupakan konversi Penilaian Kinerja Anggota JDIHN, yaitu 20 untuk nilai "
        "81 sampai dengan 100, 17 untuk nilai 61 sampai dengan 80, 14 untuk nilai 41 sampai dengan "
        "60, 11 untuk nilai 21 sampai dengan 40, 9 untuk nilai 1 sampai dengan 20, dan nihil apabila "
        "tidak menyampaikan pelaporan JDIH.",
        "Biro Hukum",
    ),
]

# ------------------------------------------------------- atribut & tanda tangan
TEMBUSAN = (
    "1. Direktur Jenderal Bina Pembangunan Daerah;\n"
    "2. Para Direktur di lingkungan Direktorat Jenderal Bina Pembangunan Daerah."
)
PENUTUP = "Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut."
TTD_JABATAN = "Penanggung Jawab Tim Kerja\nPerundang-undangan,"
TTD_NAMA = "Lady Diana Handayani, S.St.Pi., MH"
TTD_PANGKAT = "Pembina Tingkat I (IV/b)"
TTD_NIP = "NIP 19830306 200812 2 001"

# ------------------------------------------------------------------- helpers
ALIGN = {
    "JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "CENTER": WD_ALIGN_PARAGRAPH.CENTER,
    "LEFT": WD_ALIGN_PARAGRAPH.LEFT,
    "RIGHT": WD_ALIGN_PARAGRAPH.RIGHT,
}


def style_run(run, size=12, bold=None, underline=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT)
    if bold is not None:
        run.bold = bold
    if underline is not None:
        run.underline = underline


def set_p(par, text, size=12, bold=None, underline=None, align="JUSTIFY", before=0, after=0,
          ls=1.15, first=None, left=None, hanging=None, keep_next=None, no_num=False):
    for r in list(par.runs):
        r._element.getparent().remove(r._element)
    if no_num and par._p.pPr is not None:
        numpr = par._p.pPr.find(qn("w:numPr"))
        if numpr is not None:
            par._p.pPr.remove(numpr)
    run = par.add_run(text)
    style_run(run, size=size, bold=bold, underline=underline)
    pf = par.paragraph_format
    pf.alignment = ALIGN[align]
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = ls
    if left is not None:
        pf.left_indent = Pt(left)
    if hanging is not None:
        pf.first_line_indent = Pt(-hanging)
    elif first is not None:
        pf.first_line_indent = Pt(first)
    if keep_next is not None:
        pf.keep_with_next = keep_next
    return par


def clone_after(ref_par, text, **kw):
    new_el = copy.deepcopy(ref_par._p)
    for child in list(new_el):
        if child.tag == qn("w:r"):
            new_el.remove(child)
    ref_par._p.addnext(new_el)
    return set_p(Paragraph(new_el, ref_par._parent), text, **kw)


def cell_text(cell, text, bold=False, size=12, align="LEFT", ls=1.0):
    cell.text = ""
    for idx, line in enumerate(text.split("\n")):
        par = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        set_p(par, line, size=size, bold=bold, align=align, before=0, after=0, ls=ls)


def count_drawings(document):
    return len(document.element.body.findall(".//" + qn("w:drawing")))


def drop_table(document, table):
    table._tbl.getparent().remove(table._tbl)


def set_tbl_borders(table, top_sz=6, bottom_sz=6, row_sz=4, color="D3D3D3"):
    tbl_pr = table._tbl.tblPr
    existing = tbl_pr.find(qn("w:tblBorders"))
    if existing is not None:
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for edge, sz, col in (("top", top_sz, "000000"), ("bottom", bottom_sz, "000000"),
                          ("left", 0, "auto"), ("right", 0, "auto"),
                          ("insideH", row_sz, color), ("insideV", 0, "auto")):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none" if sz == 0 else "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), col)
        borders.append(el)
    tbl_pr.append(borders)


def shade(cell, hexfill="F2F2F2"):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexfill)
    tc_pr.append(shd)


# ---------------------------------------------------------------------- main
def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = docx.Document(str(TPL))
    kop_sebelum = count_drawings(doc)
    if kop_sebelum < 1:
        raise SystemExit("ABORT: kop Garuda (<w:drawing>) tidak ditemukan pada template")
    if len(doc.tables) != 2:
        raise SystemExit(f"ABORT: jumlah tabel template tak terduga ({len(doc.tables)})")
    if len(PAPARAN) != 4:
        raise SystemExit(f"ABORT: seksi paparan {len(PAPARAN)}, seharusnya 4")
    if len(LAMPIRAN_ROWS) != 12:
        raise SystemExit(f"ABORT: baris lampiran {len(LAMPIRAN_ROWS)}, seharusnya 12")
    if len(TANGGAPAN) != 3:
        raise SystemExit(f"ABORT: seksi tanggapan {len(TANGGAPAN)}, seharusnya 3")

    paras = doc.paragraphs

    t0 = doc.tables[0]
    nilai = {
        0: "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
        1: "Penanggung Jawab Tim Kerja Perundang-undangan",
        2: TEMBUSAN,
        3: NOMOR_MARKER,
        4: TANGGAL,
        5: "Segera",
        6: "1 (satu) berkas",
        7: "Laporan Pelaksanaan " + JUDUL_KEGIATAN,
    }
    for ri, val in nilai.items():
        cell_text(t0.cell(ri, 0), t0.cell(ri, 0).text.strip(), size=12, ls=1.0)
        cell_text(t0.cell(ri, 1), ":", size=12, ls=1.0)
        cell_text(t0.cell(ri, 2), val, size=12, bold=(ri == 7), ls=1.0)

    # seragamkan 12 pt membuat label "Tembusan" tak muat pada lebar asli 2,38 cm
    t0.autofit = False
    lebar0 = [Cm(2.95), Cm(0.5), Cm(13.05)]
    for i, w in enumerate(lebar0):
        t0.columns[i].width = w
    for row in t0.rows:
        for i, w in enumerate(lebar0):
            row.cells[i].width = w

    set_p(paras[7], PEMBUKA, before=8, after=6, first=36)

    set_p(paras[8], "Pelaksanaan Kegiatan", bold=True, before=6, after=3, keep_next=True)
    set_p(paras[9], PELAKSANAAN_1, before=0, after=4, first=36)
    clone_after(paras[9], PELAKSANAAN_2, before=0, after=6, first=36)

    set_p(paras[10], "Hasil Pembahasan dan Pokok Pemaparan", bold=True, before=6, after=3,
          keep_next=True)
    set_p(paras[11], PAPARAN_INTRO, before=0, after=4, first=36)

    sub_slots = [12, 15, 19, 24]
    slot_groups = [[13, 14], [16, 17, 18], [20, 21, 22, 23], [25, 26, 27, 28]]
    for si, (subjudul, butir) in enumerate(PAPARAN):
        if len(butir) != len(slot_groups[si]):
            raise SystemExit(f"ABORT: butir seksi {si + 1} = {len(butir)}, slot "
                             f"{len(slot_groups[si])}")
        set_p(paras[sub_slots[si]], subjudul, bold=True, before=4, after=2, left=21.3,
              keep_next=True, no_num=True)
        for pi, slot in enumerate(slot_groups[si]):
            akhiran = "." if pi == len(butir) - 1 else ";"
            teks = f"{pi + 1}. " + butir[pi][:1].upper() + butir[pi][1:] + akhiran
            set_p(paras[slot], teks, before=0, after=2, left=35.45, hanging=14.17, no_num=True)

    set_p(paras[30], "Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah", bold=True,
          before=6, after=3, keep_next=True)
    set_p(paras[31], TANGGAPAN_INTRO, before=0, after=4, first=36)

    for gi, (subjudul, butir) in enumerate(TANGGAPAN):
        set_p(paras[[32, 36, 38][gi]], f"{'abc'[gi]}. {subjudul}", bold=True, before=6, after=2,
              left=0, keep_next=True, no_num=True)
        if gi == 0:
            for pi, slot in enumerate([33, 34, 35]):
                teks = f"{pi + 1}. " + butir[pi][:1].upper() + butir[pi][1:]
                set_p(paras[slot], teks + ("." if pi == 2 else ";"), before=0, after=2,
                      left=35.45, hanging=14.17, no_num=True)
        elif gi == 1:
            t0_ = f"1. " + butir[0][:1].upper() + butir[0][1:]
            anchor = set_p(paras[37], t0_ + ";", before=0, after=2, left=35.45, hanging=14.17,
                           no_num=True)
            t1_ = f"2. " + butir[1][:1].upper() + butir[1][1:]
            anchor = clone_after(anchor, t1_ + ";", before=0, after=2, left=35.45, hanging=14.17)
            t2_ = f"3. " + butir[2][:1].upper() + butir[2][1:]
            clone_after(anchor, t2_ + ".", before=0, after=2, left=35.45, hanging=14.17)
        else:
            for pi, slot in enumerate([39, 40, 41, 42]):
                teks = f"{pi + 1}. " + butir[pi][:1].upper() + butir[pi][1:]
                set_p(paras[slot], teks + ("." if pi == len(butir) - 1 else ";"), before=0,
                      after=2, left=35.45, hanging=14.17, no_num=True)

    drop_table(doc, doc.tables[1])

    set_p(paras[43], PENUTUP, before=8, after=16, first=36)
    set_p(paras[45], TTD_JABATAN, align="LEFT", before=0, after=0, left=226.7, first=0)
    set_p(paras[49], TTD_NAMA, align="LEFT", underline=True, left=226.7, first=0)
    set_p(paras[50], TTD_PANGKAT, align="LEFT", left=226.7, first=0)
    set_p(paras[51], TTD_NIP, align="LEFT", left=226.7, first=0)

    # invarian anti-tanda-tangan-yatim: penutup & blok tanda tangan tidak boleh terpisah
    for idx in (43, 44, 45, 46, 47, 48, 49, 50):
        pf = paras[idx].paragraph_format
        pf.keep_with_next = True
        pf.keep_together = True
    paras[51].paragraph_format.keep_together = True

    build_lampiran(doc)

    doc.save(str(OUT))
    kop_sesudah = count_drawings(docx.Document(str(OUT)))
    print(f"OK  simpan: {OUT}")
    print(f"    kop <w:drawing>: sebelum={kop_sebelum} sesudah={kop_sesudah}")
    return 0


def build_lampiran(doc) -> None:
    """Lampiran matriks komponen (hlm. baru) dan dokumentasi kehadiran daring."""
    brk = doc.add_paragraph()
    set_p(brk, "", after=0)
    brk.runs[0].add_break(WD_BREAK.PAGE)

    for label, isi in (("Lampiran", ""), ("Nomor", " : " + NOMOR_MARKER),
                       ("Tanggal", " : " + TANGGAL)):
        p = doc.add_paragraph()
        set_p(p, (label + isi) if isi else label, align="RIGHT", before=0, after=0, ls=1.0)

    judul = doc.add_paragraph()
    set_p(judul,
          "MATRIKS KOMPONEN PENILAIAN INDEKS REFORMASI HUKUM TAHUN 2027, DATA DUKUNG YANG "
          "DISIAPKAN, DAN UNIT PENANGGUNG JAWAB",
          bold=True, align="CENTER", before=10, after=8)

    tabel = doc.add_table(rows=1, cols=4)
    tabel.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabel.autofit = False
    lebar = [Cm(0.9), Cm(5.6), Cm(6.3), Cm(3.7)]
    for i, w in enumerate(lebar):
        tabel.columns[i].width = w

    header = ["No", "Komponen Penilaian", "Data Dukung yang Disiapkan", "Unit/Penanggung Jawab"]
    for i, teks in enumerate(header):
        c = tabel.rows[0].cells[i]
        c.width = lebar[i]
        cell_text(c, teks, bold=True, size=10, align="CENTER")
        shade(c)
    # ulangi baris header pada setiap halaman tabel
    tr_pr = tabel.rows[0]._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))

    for idx, (komponen, dukung, unit) in enumerate(LAMPIRAN_ROWS, start=1):
        row = tabel.add_row()
        for i, teks in enumerate((str(idx), komponen, dukung, unit)):
            c = row.cells[i]
            c.width = lebar[i]
            cell_text(c, teks, size=10, align="CENTER" if i == 0 else "JUSTIFY")

    set_tbl_borders(tabel)

    catatan = doc.add_paragraph()
    set_p(catatan,
          "Catatan: unit dan penanggung jawab mengacu pada kolom Penanggung Jawab dalam Matriks "
          "Data Dukung Indeks Reformasi Hukum Tahun 2027 pada Surat Nomor 100.4.3/2652/Biro Hukum "
          "tanggal 24 November 2026. Penyampaian data dukung kepada Biro Hukum dilakukan melalui "
          "folder Variabel 1, Variabel 2, dan Variabel 3 pada tautan yang tercantum dalam surat "
          "tersebut. Variabel 4 tidak memerlukan folder tersendiri karena nilainya merupakan "
          "konversi Penilaian Kinerja Anggota JDIHN melalui integrasi Aplikasi IRH dengan Aplikasi "
          "e-Report. Penetapan penanggung jawab internal Direktorat Jenderal Bina Pembangunan "
          "Daerah dilakukan melalui surat tugas tersendiri.",
          size=10, before=6, after=0)

    brk2 = doc.add_paragraph()
    set_p(brk2, "", after=0)
    brk2.runs[0].add_break(WD_BREAK.PAGE)

    judul2 = doc.add_paragraph()
    set_p(judul2, "DOKUMENTASI KEHADIRAN DARING", bold=True, align="CENTER", before=0, after=10)

    if IMG_ZOOM.exists():
        from PIL import Image

        with Image.open(IMG_ZOOM) as im:
            w, h = im.size
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(0)
        p_img.paragraph_format.space_after = Pt(6)
        p_img.add_run().add_picture(str(IMG_ZOOM), width=Cm(10.5))

        ket = doc.add_paragraph()
        set_p(ket,
              "Tangkapan layar daftar peserta Zoom Meeting pada Rapat Persiapan dan Pemenuhan Data "
              "Dukung Indeks Reformasi Hukum Tahun 2027, 1 Desember 2026, pukul 13.00 WIB, dengan "
              f"15 peserta (berkas asal {w}x{h} piksel).",
              size=10, align="CENTER", before=0, after=0)


if __name__ == "__main__":
    sys.exit(main())
