#!/usr/bin/env python3
"""Generator bundel naskah IRH Tahun 2027 dari satu sumber fakta.

Menghasilkan dua artefak yang tidak boleh saling menyimpang:
  1. Nota Dinas ringkas 2 halaman (DOCX + PDF nanti) untuk Sekretaris Ditjen.
  2. Laporan hasil rapat detail berupa HTML satu berkas untuk Penanggung Jawab
     Tim Kerja Perundang-undangan (papan kerja, termasuk daftar periksa).

Seluruh teks berasal dari FACTS di bawah; `build_docx()` dan `build_html()`
hanya memformat, tidak menambah substansi.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
TPL = (ROOT / "storage/templates/naskah_dinas/nota_dinas"
       / "master_nd_laporan_rapat_with_placeholders.docx")
OUT_DIR = ROOT / "storage/naskah_dinas_output"
OUT_DOCX = OUT_DIR / "ND_Laporan_Rapat_IRH_2027_20261201.docx"
OUT_HTML = OUT_DIR / "Laporan_Rapat_IRH_2027_detail.html"

FONT = "Arial"
TANGGAL = "1 Desember 2026"
NOMOR_MARKER = "000.1.5/               /PUU"
JUDUL = ("Rapat Persiapan dan Pemenuhan Data Dukung Indeks Reformasi Hukum Tahun 2027 "
         "di Lingkungan Kementerian Dalam Negeri")

FACTS = {
    "judul": JUDUL,
    "tanggal": TANGGAL,
    "nomor_marker": NOMOR_MARKER,
    "yth": "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
    "dari": "Analis Hukum Ahli Madya",
    "tembusan": ("1. Direktur Jenderal Bina Pembangunan Daerah;\n"
                 "2. Para Direktur di lingkungan Direktorat Jenderal Bina Pembangunan Daerah."),
    "sifat": "Segera",
    "lampiran": "-",
    "penandatangan": {
        "jabatan": "Analis Hukum Ahli Madya,",
        "nama": "Lady Diana Handayani, MH",
        "pangkat": "Pembina Tingkat I (IV/b)",
        "nip": "NIP 19830306 200812 2 001",
    },
    "pembuka": (
        "Menindaklanjuti Surat Undangan Kepala Biro Hukum Nomor 100.4.2/2006/Biro Hukum tanggal "
        "30 November 2026 dan Surat Nomor 100.4.3/2652/Biro Hukum tanggal 24 November 2026, yang "
        "menindaklanjuti Surat Badan Pembinaan Hukum Nasional Nomor PHN-UM.01-1127 tanggal "
        "5 Oktober 2026 serta rapat persiapan tanggal 13 Oktober 2026 berdasarkan Surat Nomor "
        "100.4.8/2250/2250/Biro Hukum tanggal 12 Oktober 2026, dengan hormat kami laporkan hal-hal "
        "sebagai berikut:"
    ),
    "pelaksanaan": (
        "Kegiatan " + JUDUL + " telah dilaksanakan pada hari Selasa, 1 Desember 2026, pukul 13.00 "
        "WIB s.d. selesai, secara luring di Ruang Rapat Biro Hukum Gedung B Lantai 7 Jakarta Pusat "
        "dan secara daring melalui Zoom Meeting, dihadiri peserta sebagaimana Daftar Peserta Rapat "
        "pada lampiran Surat Undangan dan 15 akun peserta daring."
    ),
    "paparan_intro": (
        "Pembahasan mengacu pada materi Sosialisasi Penilaian Indeks Reformasi Hukum pada "
        "Kementerian/Lembaga Tahun 2027 yang disusun Tim Sekretariat Nasional Indeks Reformasi "
        "Hukum dengan pokok-pokok sebagai berikut:"
    ),
    "paparan": [
        "perubahan variabel dan indikator penilaian Tahun 2027, termasuk pembaruan nilai dari tujuh "
        "predikat menjadi lima predikat, yaitu A dengan rentang 81 sampai dengan 100, B dengan "
        "rentang 61 sampai dengan 80, C dengan rentang 41 sampai dengan 60, D dengan rentang 21 "
        "sampai dengan 40, dan E dengan rentang 0 sampai dengan 20",
        "komponen penilaian terdiri atas empat variabel dan dua belas indikator dengan bobot "
        "Variabel I sebesar 25, Variabel II sebesar 25, Variabel III sebesar 30, dan Variabel IV "
        "sebesar 20",
        "Variabel IV tidak memerlukan unggahan data dukung karena nilainya merupakan konversi "
        "Penilaian Kinerja Anggota JDIHN melalui integrasi Aplikasi IRH dengan Aplikasi e-Report",
        "penyiapan data dukung berpedoman pada Peraturan Menteri Hukum Nomor 21 Tahun 2026 tentang "
        "Pembangunan Hukum Nasional yang mulai berlaku pada tanggal 15 Oktober 2026 dan menggantikan "
        "Peraturan Menteri Hukum Nomor 44 Tahun 2025, serta Pedoman Menteri Hukum Nomor "
        "M.HH-9.OT.03.01 Tahun 2026 yang ditetapkan berdasarkan Pasal 8 ayat (3) peraturan menteri "
        "tersebut",
        "data dukung disampaikan kepada Biro Hukum melalui folder Variabel 1 sampai dengan Variabel 3 "
        "pada tautan yang tercantum dalam surat, untuk selanjutnya diunggah ke Aplikasi IRH sebagai "
        "satu dokumen PDF tunggal per indikator tanpa tautan penyimpanan awan, paling lambat hari "
        "Rabu, 30 Desember 2026",
    ],
}

FACTS.update({
    "tanggapan_intro": (
        "Dengan memperhatikan komponen penilaian dan batas waktu penyampaian, perwakilan Direktorat "
        "Jenderal Bina Pembangunan Daerah menyampaikan tanggapan dan rekomendasi sebagai berikut:"
    ),
    "tanggapan": [
        ("a", "Inventarisasi Data Dukung per Komponen Penilaian",
         "Setiap direktorat menginventarisasi data dukung untuk dua belas indikator dengan berpedoman "
         "pada Matriks Data Dukung pada lampiran Surat Nomor 100.4.3/2652/Biro Hukum, serta mencatat "
         "kekurangan yang belum tersedia beserta unit penyedianya."),
        ("b", "Penunjukan Penanggung Jawab per Komponen Penilaian",
         "Direktorat Jenderal Bina Pembangunan Daerah menetapkan penanggung jawab pada setiap komponen "
         "melalui surat tugas sebagai penghubung Biro Hukum, sekaligus menjadi data dukung Variabel II."),
        ("c", "Jadwal Internal Sebelum Tenggat 30 Desember 2026",
         "Inventarisasi diselesaikan pada minggu pertama Desember 2026, verifikasi dan penggabungan "
         "menjadi satu dokumen per indikator pada minggu kedua, serta penyerahan kepada Biro Hukum "
         "paling lambat 23 Desember 2026 agar tersedia waktu perbaikan sebelum tenggat."),
    ],
    "penutup": "Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut.",
    "kartu": [
        ("4", "Variabel penilaian"),
        ("12", "Indikator"),
        ("100", "Total bobot"),
        ("30 Des 2026", "Tenggat data dukung"),
    ],
    "variabel": [
        ("I", "Tingkat Koordinasi Kementerian/Lembaga dengan Kementerian Hukum untuk Melakukan "
              "Harmonisasi Peraturan Perundang-undangan", 25),
        ("II", "Kompetensi Perancang Peraturan Perundang-undangan dan Analis Hukum yang Berkualitas", 25),
        ("III", "Kualitas Re-Regulasi atau Deregulasi Berbagai Peraturan Perundang-undangan "
                "Berdasarkan Hasil Reviu", 30),
        ("IV", "Penataan Basis Data Peraturan Perundang-undangan", 20),
    ],
})

FACTS["indikator"] = [
    ("I", "Tingkat persentase kesesuaian pelaksanaan harmonisasi RUU, RPP, RPerpres, RPermen/"
          "RPerbadan/RPerlembaga/RPerkomisi dengan program perencanaan atau Izin Prakarsa", 10,
     "Dokumen program penyusunan berupa SK DPR tentang Prolegnas, Keppres tentang Progsun PP/Perpres, "
     "SK tentang Progsun Peraturan Menteri/Badan/Lembaga/Komisi, dan/atau Izin Prakarsa; serta surat "
     "undangan rapat harmonisasi disertai konsep rancangan atau surat selesai harmonisasi. Bersifat "
     "kumulatif.", "Seluruh K/L pemrakarsa"),
    ("I", "Tingkat persentase kehadiran pimpinan tinggi K/L pemrakarsa yang memiliki kewenangan "
          "pengambilan keputusan dalam rapat pleno pengharmonisasian", 8,
     "Surat undangan rapat pleno harmonisasi, daftar hadir pimpinan tinggi, serta notulensi atau foto "
     "kegiatan. Bersifat kumulatif.", "Seluruh K/L pemrakarsa"),
    ("I", "Tingkat persentase kegiatan partisipasi masyarakat secara daring dan/atau luring dalam "
          "pembentukan RUU, RPP, RPerpres, RPermen", 7,
     "Notulensi atau foto kegiatan konsultasi publik; atau tangkapan layar aplikasi partisipasi "
     "masyarakat.", "Seluruh K/L pemrakarsa"),
    ("II", "Tingkat persentase keterlibatan JFT Perancang Peraturan Perundang-undangan dalam proses "
           "pembentukan PUU dan penyusunan instrumen hukum lainnya", 5,
     "SK Tim, surat tugas, atau surat perintah keterlibatan JFT Perancang PUU yang ditandatangani "
     "minimal pimpinan tinggi pratama.", "Seluruh K/L pemrakarsa"),
    ("II", "Tingkat persentase JFT Perancang PUU yang telah memutakhirkan data", 5,
     "Matriks Data Fungsional Perancang PUU yang memuat nama, NIP, unit kerja, pendidikan, SK jabatan "
     "fungsional, SK kenaikan jenjang, pangkat/golongan, angka kredit, sasaran kinerja pegawai, "
     "pelatihan fungsional, dan akun e-perancang beserta tangkapan layar aplikasi.",
     "Instansi pembina dan Biro SDM"),
    ("II", "Tingkat persentase keikutsertaan JFT Perancang PUU dalam kegiatan pengembangan kompetensi", 5,
     "Surat tugas, surat perintah, sertifikat, surat undangan, atau disposisi mengikuti kegiatan "
     "pengembangan kompetensi.", "Biro SDM, BPSDM, dan Biro Hukum"),
]

FACTS["indikator"] += [
    ("II", "Persentase keterlibatan JFT Analis Hukum dalam melakukan Manjau UU dan/atau AE PUU dan "
           "instrumen hukum lainnya", 5,
     "SK Tim, surat tugas, atau surat perintah keterlibatan Analis Hukum yang ditandatangani minimal "
     "pimpinan tinggi pratama.", "Seluruh K/L pemrakarsa"),
    ("II", "Persentase keikutsertaan Analis Hukum dalam kegiatan pengembangan kompetensi", 5,
     "Surat tugas, surat perintah, sertifikat, surat undangan, atau disposisi; serta rekap data Analis "
     "Hukum yang ditandatangani pejabat minimal eselon II bidang SDM/kepegawaian.",
     "Biro SDM, BPSDM, dan Biro Hukum"),
    ("III", "Persentase jumlah peraturan perundang-undangan yang berhasil dilakukan Manjau UU dan/atau "
            "AE PUU sesuai yang direncanakan pada satu tahun sebelum tahun penilaian", 10,
     "Dokumen rencana kegiatan Manjau UU dan/atau AE PUU; daftar PUU yang berhasil dilakukan Manjau; "
     "laporan hasil Manjau UU dan/atau AE PUU yang memuat judul, latar belakang, pembahasan atau kajian "
     "dampak, dan kesimpulan yang memuat rekomendasi.",
     "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil"),
    ("III", "Persentase kegiatan partisipasi masyarakat secara daring dan/atau luring dalam kegiatan "
            "Manjau UU dan/atau AE PUU", 10,
     "Notulensi atau foto kegiatan konsultasi publik; atau tangkapan layar aplikasi partisipasi "
     "masyarakat.", "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil"),
    ("III", "Persentase rekomendasi hasil Manjau UU dan/atau AE PUU yang ditindaklanjuti", 10,
     "Tindak lanjut regulatif berupa matriks tindak lanjut, dokumen pengusulan legislasi, dan naskah "
     "akademik atau keterangan; tindak lanjut non-regulatif berupa dokumen peningkatan SDM, koordinasi "
     "antarlembaga, serta sarana dan prasarana.",
     "Biro Hukum serta Ditjen Otda, Keuda, Dukcapil, dan Adwil"),
    ("IV", "Pengelolaan JDIH terintegrasi sesuai dengan Standar Pengelolaan Dokumen dan Informasi Hukum",
     20,
     "Nilai merupakan konversi Penilaian Kinerja Anggota JDIHN melalui integrasi Aplikasi IRH dengan "
     "Aplikasi e-Report, yaitu 81-100 = 20; 61-80 = 17; 41-60 = 14; 21-40 = 11; 1-20 = 9; dan nihil "
     "bila tidak menyampaikan pelaporan JDIH.", "Biro Hukum"),
]

FACTS["jadwal"] = [
    ("Minggu I Desember 2026", "Inventarisasi dan rekapitulasi data dukung per direktorat", "internal"),
    ("Minggu II Desember 2026", "Verifikasi kelengkapan dan penggabungan menjadi satu PDF per indikator",
     "internal"),
    ("23 Desember 2026", "Penyerahan data dukung kepada Biro Hukum", "internal"),
    ("30 Desember 2026", "Batas waktu penyampaian data dukung di lingkungan Kemendagri", "kritis"),
    ("22 Mar - 16 Apr 2027", "Pengunggahan data dukung oleh Tim Kerja pada Aplikasi IRH", "nasional"),
    ("26 Apr - 9 Mei 2027", "Penilaian mandiri oleh Tim Asesor", "nasional"),
    ("24 Mei - 4 Jun 2027", "Masa sanggah", "nasional"),
    ("21 - 30 Juni 2027", "Penetapan hasil penilaian", "nasional"),
]

FACTS["catatan_hukum"] = [
    ("Peraturan Menteri Hukum Nomor 21 Tahun 2026 tentang Pembangunan Hukum Nasional",
     "Berlaku sejak 15 Oktober 2026 (BN 2026 Nomor 696). BAB III Pasal 6-9 mengatur tujuan, tahapan, "
     "dan pelaksana Penilaian IRH; Pasal 8 ayat (3) menegaskan penilaian dilaksanakan sesuai pedoman "
     "yang ditetapkan Menteri."),
    ("Pasal 39 angka 3 Permenkum 21/2026",
     "Mencabut Peraturan Menteri Hukum Nomor 44 Tahun 2025 tentang Pengukuran Indeks Pembangunan Hukum "
     "dan Penilaian Indeks Reformasi Hukum, bersama Permenkumham 8/2019 dan Permenkum 36/2025."),
    ("Pedoman Menteri Hukum Nomor M.HH-9.OT.03.01 Tahun 2026",
     "Ditandatangani 21 September 2026, sehingga dasar hukum internalnya masih menyebut Permenkum "
     "44/2025. Pedoman tetap berlaku sebagai instrumen pelaksana Pasal 8 ayat (3) dan menjadi sumber "
     "variabel, indikator, serta bobot."),
    ("Buku Kedua Permenkum 21/2026",
     "Mengatur Pengelolaan Dokumen dan Informasi Hukum sebagai dasar baru Variabel IV, menggantikan "
     "Permenkumham 8/2019."),
]

FACTS["tautan_unggah"] = (
    "https://drive.google.com/drive/folders/1Y_0YrwPj5iytim4YdccPXSO_xuMJ0RjR"
)


# ------------------------------------------------------------------- helpers
ALIGN = {"JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY, "CENTER": WD_ALIGN_PARAGRAPH.CENTER,
         "LEFT": WD_ALIGN_PARAGRAPH.LEFT, "RIGHT": WD_ALIGN_PARAGRAPH.RIGHT}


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
          ls=1.15, first=None, left=None, hanging=None, keep_next=None, keep_together=None,
          no_num=False):
    for r in list(par.runs):
        r._element.getparent().remove(r._element)
    if no_num and par._p.pPr is not None:
        numpr = par._p.pPr.find(qn("w:numPr"))
        if numpr is not None:
            par._p.pPr.remove(numpr)
    lines = text.split("\n")
    run = par.add_run(lines[0])
    for extra in lines[1:]:
        run.add_break()
        run.add_text(extra)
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
    if keep_together is not None:
        pf.keep_together = keep_together
    return par


def cell_text(cell, text, bold=False, size=12, align="LEFT", ls=1.0):
    cell.text = ""
    for idx, line in enumerate(text.split("\n")):
        par = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        set_p(par, line, size=size, bold=bold, align=align, before=0, after=0, ls=ls)


def count_drawings(document):
    return len(document.element.body.findall(".//" + qn("w:drawing")))


def drop(par):
    par._p.getparent().remove(par._p)


def drop_table(document, table):
    table._tbl.getparent().remove(table._tbl)


# --------------------------------------------------------------- numbering
ABS_TMPL = (
    '<w:abstractNum {ns} w:abstractNumId="{aid}">'
    '<w:multiLevelType w:val="multilevel"/>'
    '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
    '<w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
    '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl>'
    "</w:abstractNum>"
)
NUM_TMPL = '<w:num {ns} w:numId="{nid}"><w:abstractNumId w:val="{aid}"/>{ovr}</w:num>'
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def add_numbering(document):
    """Sisipkan definisi penomoran kanonik: butir, sub-butir, dan judul seksi."""
    part = document.part.numbering_part.element
    abs_ids = [int(e.get(qn("w:abstractNumId"))) for e in part.findall(qn("w:abstractNum"))]
    num_ids = [int(e.get(qn("w:numId"))) for e in part.findall(qn("w:num"))]
    abs_next = max(abs_ids) + 1 if abs_ids else 1
    num_next = max(num_ids) + 1 if num_ids else 1

    abs_butir = abs_next
    abs_judul = abs_next + 1
    num_butir = num_next
    num_sub = num_next + 1
    num_judul = num_next + 2

    from docx.oxml import parse_xml
    tempat = list(part).index(part.find(qn("w:num"))) if part.find(qn("w:num")) is not None else len(part)
    part.insert(tempat, parse_xml(ABS_TMPL.format(ns=NS, aid=abs_butir, fmt="decimal")))
    part.insert(tempat + 1, parse_xml(ABS_TMPL.format(ns=NS, aid=abs_judul, fmt="upperRoman")))
    part.append(parse_xml(NUM_TMPL.format(ns=NS, nid=num_butir, aid=abs_butir, ovr="")))
    part.append(parse_xml(NUM_TMPL.format(
        ns=NS, nid=num_sub, aid=abs_butir,
        ovr='<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>')))
    part.append(parse_xml(NUM_TMPL.format(ns=NS, nid=num_judul, aid=abs_judul, ovr="")))
    return {"butir": num_butir, "sub": num_sub, "judul": num_judul}


def set_number(par, num_id):
    pPr = par._p.get_or_add_pPr()
    numPr = pPr.get_or_add_numPr()
    numPr.get_or_add_ilvl().val = 0
    numPr.get_or_add_numId().val = num_id


# ------------------------------------------------------------------ DOCX
def build_docx() -> None:
    doc = docx.Document(str(TPL))
    kop = count_drawings(doc)
    if kop < 1:
        raise SystemExit("ABORT: kop Garuda tidak ditemukan pada template")
    if len(doc.tables) != 2:
        raise SystemExit(f"ABORT: jumlah tabel template tak terduga ({len(doc.tables)})")

    paras = doc.paragraphs
    t0 = doc.tables[0]
    nilai = {0: FACTS["yth"], 1: FACTS["dari"], 2: FACTS["tembusan"], 3: NOMOR_MARKER,
             4: TANGGAL, 5: FACTS["sifat"], 6: FACTS["lampiran"],
             7: "Laporan Pelaksanaan " + JUDUL}
    for ri, val in nilai.items():
        cell_text(t0.cell(ri, 0), t0.cell(ri, 0).text.strip(), size=12, ls=1.0)
        cell_text(t0.cell(ri, 1), ":", size=12, ls=1.0)
        cell_text(t0.cell(ri, 2), val, size=12, bold=False, ls=1.0)
    t0.autofit = False
    for i, w in enumerate([Cm(2.95), Cm(0.5), Cm(13.05)]):
        t0.columns[i].width = w
        for row in t0.rows:
            row.cells[i].width = w

    set_p(paras[5], "NOTA DINAS", size=12, bold=False, align="CENTER", before=6, after=6)
    set_p(paras[7], FACTS["pembuka"], before=8, after=6, first=36)

    nomor = add_numbering(doc)

    judul_seksi = (
        (paras[8], "Pelaksanaan Kegiatan", paras[9], FACTS["pelaksanaan"], 6),
        (paras[10], "Hasil Pembahasan dan Pokok Pemaparan", paras[11], FACTS["paparan_intro"], 4),
        (paras[30], "Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah", paras[31],
         FACTS["tanggapan_intro"], 4),
    )
    for judul, teks_judul, isi, teks_isi, after_isi in judul_seksi:
        set_p(judul, teks_judul, bold=False, before=6, after=3, left=18, keep_next=True)
        set_number(judul, nomor["judul"])
        set_p(isi, teks_isi, before=0, after=after_isi, first=36, left=18)

    for i, butir in enumerate(FACTS["paparan"]):
        teks = butir[0].upper() + butir[1:] + ("." if i == len(FACTS["paparan"]) - 1 else ";")
        set_p(paras[12 + i], teks, before=0, after=2, left=36, no_num=True)
        set_number(paras[12 + i], nomor["butir"])
    for slot in range(12 + len(FACTS["paparan"]), 30):
        drop(paras[slot])

    for gi, (huruf, judul, isi) in enumerate(FACTS["tanggapan"]):
        set_p(paras[32 + gi * 2], judul, bold=False, before=4, after=2, left=36,
              keep_next=True, no_num=True)
        set_number(paras[32 + gi * 2], nomor["sub"])
        set_p(paras[33 + gi * 2], isi, before=0, after=2, left=36, first=0, no_num=True)
    for slot in range(38, 43):
        drop(paras[slot])

    set_p(paras[43], FACTS["penutup"], before=8, after=16, first=36)
    ttd = FACTS["penandatangan"]
    set_p(paras[45], ttd["jabatan"], align="LEFT", before=0, after=0, left=306, first=0)
    set_p(paras[49], ttd["nama"], align="LEFT", underline=False, left=306, first=0)
    set_p(paras[50], ttd["pangkat"], align="LEFT", left=306, first=0)
    set_p(paras[51], ttd["nip"], align="LEFT", left=306, first=0)
    for idx in (46, 47, 48):
        paras[idx].paragraph_format.left_indent = Pt(306)
    for idx in (43, 44, 45, 46, 47, 48, 49, 50):
        paras[idx].paragraph_format.keep_with_next = True
        paras[idx].paragraph_format.keep_together = True
    paras[51].paragraph_format.keep_together = True

    drop_table(doc, doc.tables[1])

    doc.save(str(OUT_DOCX))
    print(f"OK  DOCX: {OUT_DOCX}")
    print(f"    kop <w:drawing>: {kop} -> {count_drawings(docx.Document(str(OUT_DOCX)))}")


# ------------------------------------------------------------------ HTML
CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1b2733;--muted:#5b6b7b;--line:#dde3ea;
--brand:#0b4a6f;--brand2:#1379a8;--ok:#1c7c54;--warn:#9a6a00;--danger:#a32020}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.6 "Segoe UI",Roboto,Arial,sans-serif}
header{background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff;
padding:22px 20px}
header h1{margin:0 0 6px;font-size:20px;line-height:1.35}
header .sub{font-size:13px;opacity:.92}
.wrap{max-width:1180px;margin:0 auto;padding:18px 16px 60px}
.kartu{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;
margin:0 0 18px}
.kartu div{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:12px 14px}
.kartu b{display:block;font-size:22px;color:var(--brand)}
.kartu span{font-size:12px;color:var(--muted)}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 16px}
nav button{border:1px solid var(--line);background:var(--card);color:var(--ink);
padding:9px 14px;border-radius:8px;cursor:pointer;font-size:13.5px}
nav button[aria-selected="true"]{background:var(--brand);border-color:var(--brand);color:#fff}
section.tab{display:none;background:var(--card);border:1px solid var(--line);
border-radius:10px;padding:18px}
section.tab.on{display:block}
h2{font-size:16px;margin:0 0 10px;color:var(--brand)}
h3{font-size:14px;margin:18px 0 8px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:9px 8px;vertical-align:top;text-align:left}
th{background:#eef3f7;font-weight:600;position:sticky;top:0;z-index:2}
tbody tr:hover{background:#fafcfe}
td.c{text-align:center;white-space:nowrap}
.bobot{font-weight:700;color:var(--brand)}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;
background:#eef3f7;color:var(--muted);margin-right:6px}
.pill.var{background:#e6f2f8;color:var(--brand)}
.progress{height:10px;background:#e8edf2;border-radius:20px;overflow:hidden;margin:8px 0 4px}
.progress i{display:block;height:100%;width:0;background:var(--ok);transition:width .25s}
input[type=search]{width:100%;max-width:340px;padding:9px 12px;border:1px solid var(--line);
border-radius:8px;font-size:13.5px;margin:0 0 12px}
input[type=checkbox]{width:17px;height:17px;cursor:pointer}
.jadwal{list-style:none;padding:0;margin:0}
.jadwal li{border-left:3px solid var(--line);padding:8px 0 8px 14px;margin-bottom:4px}
.jadwal li.kritis{border-color:var(--danger)}
.jadwal li.internal{border-color:var(--ok)}
.jadwal li.nasional{border-color:var(--brand2)}
.jadwal b{display:block;font-size:13.5px}
.jadwal span{font-size:12px;color:var(--muted)}
.catatan{border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin-bottom:10px}
.catatan b{display:block;margin-bottom:4px}
footer{max-width:1180px;margin:0 auto;padding:0 16px 40px;font-size:12px;color:var(--muted)}
.aksi{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 0}
.aksi button{padding:9px 14px;border-radius:8px;border:1px solid var(--brand);
background:var(--brand);color:#fff;cursor:pointer;font-size:13px}
.aksi button.ghost{background:#fff;color:var(--brand)}
@media print{
 body{background:#fff}header{background:#fff;color:#000;border-bottom:2px solid #000}
 nav,.aksi,input[type=search]{display:none!important}
 section.tab{display:block!important;border:none;padding:0;page-break-inside:avoid}
 .kartu div,.catatan{border:1px solid #999}
 th{background:#eee!important}
 @page{size:A4;margin:14mm}
}
"""

JS = """
const kunci='irh2027-cek';
const simpan=JSON.parse(localStorage.getItem(kunci)||'{}');
function hitung(){
  const boxes=[...document.querySelectorAll('.cek')];
  const done=boxes.filter(b=>b.checked).length;
  const total=boxes.length;
  const pct=total?Math.round(done/total*100):0;
  document.getElementById('bar').style.width=pct+'%';
  document.getElementById('prog').textContent=done+' dari '+total+' indikator siap ('+pct+'%)';
}
document.querySelectorAll('.cek').forEach(b=>{
  b.checked=!!simpan[b.dataset.id];
  b.addEventListener('change',()=>{
    simpan[b.dataset.id]=b.checked;
    localStorage.setItem(kunci,JSON.stringify(simpan));
    hitung();
  });
});
document.querySelectorAll('nav button').forEach(btn=>{
  btn.addEventListener('click',()=>{
    document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-selected','false'));
    document.querySelectorAll('section.tab').forEach(x=>x.classList.remove('on'));
    btn.setAttribute('aria-selected','true');
    document.getElementById(btn.dataset.target).classList.add('on');
  });
});
const cari=document.getElementById('cari');
if(cari){cari.addEventListener('input',()=>{
  const q=cari.value.toLowerCase();
  document.querySelectorAll('#tabel-komponen tbody tr').forEach(tr=>{
    tr.style.display=tr.textContent.toLowerCase().includes(q)?'':'none';
  });
});}
document.getElementById('cetak').addEventListener('click',()=>window.print());
document.getElementById('reset').addEventListener('click',()=>{
  if(!confirm('Hapus semua tanda kesiapan?'))return;
  localStorage.removeItem(kunci);
  document.querySelectorAll('.cek').forEach(b=>b.checked=false);
  hitung();
});
hitung();
"""


HEAD = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Laporan Hasil Rapat IRH 2027 - @@TANGGAL@@</title>
<style>@@CSS@@</style>
</head>
<body>
<header>
  <h1>Laporan Hasil Mengikuti Rapat<br>@@JUDUL@@</h1>
  <div class="sub">Bahan kerja @@DARI@@ &middot; Tim Kerja Perundang-undangan &middot;
  @@TANGGAL@@ &middot; Nomor naskah masih berupa penanda</div>
</header>
<div class="wrap">
  <div class="kartu">@@KARTU@@</div>
  <nav>
    <button aria-selected="true" data-target="t-ringkas">Ringkasan</button>
    <button aria-selected="false" data-target="t-komponen">Komponen dan Data Dukung</button>
    <button aria-selected="false" data-target="t-unggah">Mekanisme Unggah</button>
    <button aria-selected="false" data-target="t-jadwal">Jadwal</button>
    <button aria-selected="false" data-target="t-hukum">Catatan Hukum</button>
  </nav>

  <section class="tab on" id="t-ringkas">
    <h2>Ringkasan</h2>
    <p>Rapat diselenggarakan di lingkungan Biro Hukum Sekretariat Jenderal dan diikuti peserta
    sebagaimana Daftar Peserta Rapat pada lampiran Surat Undangan sejumlah 20 jabatan, serta 15 akun
    peserta daring. Perubahan variabel dan indikator Tahun 2027 menjadi alasan utama rapat.</p>
    <h3>Pokok pemaparan</h3>
    <ol>@@BUTIR@@</ol>
    <h3>Tanggapan dan rekomendasi internal</h3>
    <ol>@@REKOM@@</ol>
  </section>

  <section class="tab" id="t-komponen">
    <h2>Komponen Penilaian dan Data Dukung</h2>
    <table><thead><tr><th style="width:80px">Variabel</th><th>Uraian</th>
    <th style="width:70px">Bobot</th></tr></thead><tbody>@@VARROWS@@</tbody></table>
    <h3>Dua belas indikator</h3>
    <div class="progress"><i id="bar"></i></div>
    <div id="prog" style="font-size:12.5px;color:#5b6b7b"></div>
    <input type="search" id="cari" placeholder="Cari indikator, data dukung, atau unit...">
    <table id="tabel-komponen"><thead><tr><th style="width:40px">No</th>
    <th style="width:26%">Indikator</th><th style="width:56px">Bobot</th>
    <th>Data dukung yang disiapkan</th><th style="width:16%">Unit/Penanggung Jawab</th>
    <th style="width:60px">Siap</th></tr></thead><tbody>@@INDROWS@@</tbody></table>
    <div class="aksi">
      <button id="cetak">Cetak atau simpan PDF</button>
      <button class="ghost" id="reset">Reset tanda kesiapan</button>
    </div>
    <p style="font-size:12.5px;color:#5b6b7b;margin-top:12px">Tanda kesiapan disimpan di peramban
    perangkat ini dan tidak dikirim ke mana pun.</p>
  </section>

  <section class="tab" id="t-unggah">
    <h2>Mekanisme Unggah Dua Lapis</h2>
    <div class="catatan"><b>Lapis 1 - penyampaian kepada Biro Hukum</b>
    Data dukung disampaikan ke folder <b>Variabel 1</b>, <b>Variabel 2</b>, dan <b>Variabel 3</b>
    pada tautan yang tercantum dalam Surat Nomor 100.4.3/2652/Biro Hukum, paling lambat
    30 Desember 2026.
    <p style="margin:8px 0 0"><a href="@@TAUTAN@@">Buka folder PERSIAPAN IRH 2027 (Google Drive)</a></p></div>
    <div class="catatan"><b>Lapis 2 - pengunggahan ke Aplikasi IRH</b>
    Setiap indikator digabungkan menjadi <b>satu dokumen PDF tunggal</b>; tidak boleh berupa tautan
    penyimpanan awan maupun berkas terkompresi; kelengkapan wajib seratus persen.</div>
    <div class="catatan"><b>Variabel IV tidak memerlukan unggahan</b>
    Nilainya merupakan konversi Penilaian Kinerja Anggota JDIHN melalui integrasi Aplikasi IRH
    dengan Aplikasi e-Report, sehingga tidak tersedia folder Variabel 4.</div>
    <h3>Kontak</h3>
    <p>Narahubung Biro Hukum: Salsabila Khairunnisa, S.H. &middot; 0812-9905-1500 &middot;
    pedoman: https://s.bphn.go.id/PedomanIRHKL2027</p>
  </section>

  <section class="tab" id="t-jadwal">
    <h2>Jadwal</h2>
    <ul class="jadwal">@@JADWAL@@</ul>
  </section>

  <section class="tab" id="t-hukum">
    <h2>Catatan Hukum</h2>
    @@HUKUM@@
  </section>
</div>
<footer>
  Sumber: Surat Undangan 100.4.2/2006/Biro Hukum; Surat 100.4.3/2652/Biro Hukum; Pedoman Menteri
  Hukum M.HH-9.OT.03.01 Tahun 2026 (78 halaman); Permenkum 21 Tahun 2026; paparan BPHN; tangkapan
  layar Zoom 1 Desember 2026. Berkas ini dihasilkan skrip
  <code>scripts/generate_nd_irh_bundle.py</code> dari sumber fakta yang sama dengan Nota Dinas.
</footer>
<script>@@JS@@</script>
</body>
</html>
"""


def build_html() -> None:
    e = html.escape
    kartu = "".join(f'<div><b>{e(v)}</b><span>{e(t)}</span></div>' for v, t in FACTS["kartu"])

    var_rows = "".join(
        f'<tr><td class="c"><span class="pill var">{e(k)}</span></td><td>{e(n)}</td>'
        f'<td class="c bobot">{b}</td></tr>' for k, n, b in FACTS["variabel"])

    ind_rows = []
    for i, (var, ind, bobot, dukung, pj) in enumerate(FACTS["indikator"], start=1):
        ind_rows.append(
            f'<tr><td class="c">{i}</td>'
            f'<td><span class="pill var">Variabel {e(var)}</span><br>{e(ind)}</td>'
            f'<td class="c bobot">{bobot}</td><td>{e(dukung)}</td><td>{e(pj)}</td>'
            f'<td class="c"><input type="checkbox" class="cek" data-id="ind{i}" '
            f'aria-label="Tandai indikator {i} siap"></td></tr>')
    ind_rows = "".join(ind_rows)

    jadwal = "".join(
        f'<li class="{e(kelas)}"><b>{e(waktu)}</b><span>{e(kegiatan)}</span></li>'
        for waktu, kegiatan, kelas in FACTS["jadwal"])

    hukum = "".join(f'<div class="catatan"><b>{e(judul)}</b>{e(isi)}</div>'
                    for judul, isi in FACTS["catatan_hukum"])

    butir = "".join(f"<li>{e(b[0].upper() + b[1:])}.</li>" for b in FACTS["paparan"])
    rekom = "".join(f'<li><b>{e(h)}. {e(j)}</b><br>{e(i)}</li>'
                    for h, j, i in FACTS["tanggapan"])
    doc = HEAD
    for token, isi in (("@@CSS@@", CSS), ("@@JS@@", JS), ("@@JUDUL@@", e(JUDUL)),
                       ("@@TANGGAL@@", e(FACTS["tanggal"])), ("@@KARTU@@", kartu),
                       ("@@VARROWS@@", var_rows), ("@@INDROWS@@", ind_rows),
                       ("@@JADWAL@@", jadwal), ("@@HUKUM@@", hukum),
                       ("@@TAUTAN@@", e(FACTS["tautan_unggah"])), ("@@BUTIR@@", butir),
                       ("@@DARI@@", e(FACTS["dari"])), ("@@REKOM@@", rekom)):
        doc = doc.replace(token, isi)
    OUT_HTML.write_text(doc, encoding="utf-8")
    print(f"OK  HTML: {OUT_HTML} ({len(doc) / 1024:.1f} KB)")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_docx()
    build_html()
    sys.exit(0)
