#!/usr/bin/env python3
"""Generator Nota Dinas Laporan Hasil Rapat Isu-Isu Strategis DIM RUU Daerah Kepulauan.

Mengisi master template kanonik ``master_nd_laporan_rapat_with_placeholders.docx``
tanpa menghapus kop Garuda vektor (``<w:drawing>``), lalu menyusun seksi
I (Pelaksanaan Kegiatan), II (Hasil Pembahasan dan Pokok Pemaparan),
III (Tanggapan dan Rekomendasi), tabel matriks isu, paragraf penutup, dan blok
tanda tangan sesuai kanon 1 Desember 2026
(``docs/00-meta/05-pattern-nota-dinas-laporan.md``).

Seluruh substansi berasal dari bahan rapat di
``/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/pembahasan RUU Daerah Kepulauan``:
Surat Undangan 100.4.2/10711/Bangda beserta Lampiran I dan II, serta dua paparan
(Paparan DIM RUU Daerah Kepulauan, 20 slide; RUU Daerah Kepulauan II, 23 slide).
Setiap blok data mencantumkan rujukan sumbernya pada komentar.

Pemakaian::

    .venv/bin/python scripts/generate_nd_ruu_kepulauan_2026.py
    .venv/bin/python scripts/generate_nd_ruu_kepulauan_2026.py --emit-spec <jalur.json>
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
TPL = (ROOT / "storage/templates/naskah_dinas/nota_dinas"
       / "master_nd_laporan_rapat_with_placeholders.docx")
OUT_DIR = ROOT / "storage/reports/laporan-rapat/ruu-daerah-kepulauan-2026"
OUT_DOCX = OUT_DIR / "ND_Laporan_Rapat_Isu_Strategis_DIM_RUU_Daerah_Kepulauan_20261203.docx"
SPEC_DEFAULT = ROOT / "storage/tmp/rapat-ruu-kepulauan/spesifikasi.json"

FONT = "Arial"
SIZE_ISI = 12
SIZE_TABEL = 10
BATAS_BAWAH_CM = 2.5
NOMOR_MARKER = "000.1.5/                 /PUU"
TANGGAL = "3 Desember 2026"

# Rujukan: Surat Undangan 100.4.2/10711/Bangda, Lampiran II (jadwal).
JUDUL = (
    "Rapat Pembahasan Isu-Isu Strategis pada Daftar Inventarisasi Masalah "
    "Rancangan Undang-Undang tentang Daerah Kepulauan"
)

FACTS = {
    "judul": JUDUL,
    "tanggal": TANGGAL,
    "nomor_marker": NOMOR_MARKER,
    # Rujukan: 12-metadata-pejabat-tim-kerja-bangda.md section 7 butir 2.
    "yth": "Sekretaris Ditjen Bina Pembangunan Daerah",
    "dari": "Analis Hukum Ahli Madya",
    "tembusan": "Direktur Jenderal Bina Pembangunan Daerah",
    "sifat": "Segera",
    "lampiran": "-",
    "penandatangan": {
        "jabatan": "Analis Hukum Ahli Madya,",
        "nama": "Lady Diana Handayani, MH",
        "pangkat": "Pembina Tk.I (IV/b)",
        "nip": "NIP 19830306 200812 2 001",
    },
    # Rujukan: Surat Undangan hlm. 1 (nomor, tanggal, hal).
    "pembuka": (
        "Menindaklanjuti Surat Undangan Sekretariat Direktorat Jenderal Bina Pembangunan "
        "Daerah Nomor 100.4.2/10711/Bangda tanggal 27 November 2026 hal Undangan, dengan "
        "hormat kami laporkan beberapa hal sebagai berikut:"
    ),
}


FACTS.update({
    # Rujukan: Surat Undangan hlm. 1 (hari, tanggal, waktu, tempat, pemimpin rapat)
    # dan Lampiran II (narasumber, moderator, penutupan).
    "pelaksanaan": (
        "Rapat Pembahasan Isu-Isu Strategis pada Daftar Inventarisasi Masalah (DIM) "
        "Rancangan Undang-Undang tentang Daerah Kepulauan telah dilaksanakan pada hari "
        "Senin, 30 November 2026, pukul 08.00 WIB s.d. selesai, bertempat di Ruang Rapat "
        "Praja Bhakti Utama Lantai 2, Direktorat Jenderal Bina Pembangunan Daerah, Jalan "
        "Taman Makam Pahlawan Nomor 20 Kalibata, Jakarta Selatan, dipimpin oleh Direktur "
        "Jenderal Bina Pembangunan Daerah.",

        "Rapat diikuti perwakilan Kementerian/Lembaga sebagaimana Daftar Undangan pada "
        "Lampiran I Surat Undangan, dengan agenda Paparan I pukul 08.00 sampai dengan 12.00 "
        "WIB oleh Muhammad Rullyandi, pakar hukum, advokat, dan akademisi, serta Paparan II "
        "pukul 13.00 sampai dengan 17.00 WIB oleh Sony Maulana S, akademisi Universitas "
        "Indonesia, yang dimoderatori oleh Analis Hukum Ahli Madya pada Substansi "
        "Perundang-undangan dan ditutup pukul 17.00 WIB.",
    ),
    # Rujukan: slide 1 kedua paparan (judul materi dan penyampai).
    "paparan_intro": (
        "Pembahasan mengacu pada Paparan I dengan materi “Identifikasi Isu DIM RUU Daerah "
        "Kepulauan” dan Paparan II dengan materi “RUU tentang Daerah Kepulauan”, dengan "
        "pokok-pokok sebagai berikut:"
    ),
    "paparan": [],
})


# Rujukan: Paparan DIM slide 3-17; Paparan II slide 4-23.
FACTS["paparan"] += [
    "teridentifikasi empat temuan pokok, yaitu konsepsi, kewenangan, fiskal, dan tata "
    "ruang, yang seluruhnya bertumpu pada pengujian keselarasan rumusan RUU dengan "
    "Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
    "istilah Daerah Kepulauan dinilai tidak dikenal dalam Undang-Undang Dasar Negara "
    "Republik Indonesia Tahun 1945 dan tidak sejalan dengan semangat Konvensi Hukum Laut "
    "Perserikatan Bangsa-Bangsa Tahun 1982, sedangkan Pasal 1 angka 19 Undang-Undang "
    "Nomor 23 Tahun 2014 hanya mendefinisikan Daerah Provinsi yang Berciri Kepulauan "
    "sehingga kategori kabupaten/kota kepulauan merupakan perluasan",
    "terdapat pertanyaan kunci yang belum terjawab, yaitu apakah RUU membentuk kategori "
    "daerah baru atau mengatur perlakuan khusus bagi daerah yang berciri kepulauan",
    "Pasal 11 RUU mengusulkan kewenangan pengelolaan laut provinsi sejauh 4 sampai dengan "
    "12 mil laut yang diukur dari garis pangkal kepulauan, sedangkan Pasal 27 "
    "Undang-Undang Nomor 23 Tahun 2014 menetapkan 0 sampai dengan 12 mil laut yang diukur "
    "dari garis pantai, sehingga titik ukur dan rentang kewenangan provinsi berubah dan "
    "kabupaten/kota memperoleh wilayah laut 0 sampai dengan 4 mil laut yang tidak dikenal "
    "dalam undang-undang tersebut",
    "Pasal 13 RUU mengusulkan perizinan perikanan kapal di atas 30 sampai dengan di bawah "
    "60 gross tonnage menjadi kewenangan provinsi yang menurut Lampiran I huruf Y "
    "Undang-Undang Nomor 23 Tahun 2014 dan Peraturan Menteri Kelautan dan Perikanan Nomor "
    "58 Tahun 2020 masih berada pada Pemerintah Pusat, serta kapal 10 sampai dengan 30 "
    "gross tonnage menjadi kewenangan kabupaten/kota yang semula berada pada provinsi, "
    "dengan risiko kapal besar memasuki ruang tangkap nelayan kecil dan terbatasnya "
    "kapasitas pengawasan",
    "Pasal 22 RUU memberikan kewenangan pengelolaan ruang laut, perizinan pemanfaatan "
    "ruang laut, pengelolaan penangkapan ikan, dan penetapan lokasi pelabuhan perikanan "
    "kepada kabupaten/kota, padahal Pasal 27 Undang-Undang Nomor 23 Tahun 2014 tidak "
    "memberikan kewenangan sumber daya alam laut kepada kabupaten/kota dan pengelolaan "
    "pelabuhan perikanan merupakan kewenangan provinsi dengan kabupaten/kota mengelola "
    "Tempat Pelelangan Ikan",
]
FACTS["paparan"] += [
    "Pasal 14 RUU menempatkan perhubungan laut antarpulau, pelabuhan dan unit "
    "penyelenggara pelabuhan, pembinaan pelayaran, jaringan trayek tetap dan teratur, "
    "serta pengelolaan bandar udara pada provinsi, sehingga batas lintas provinsi dan "
    "lintas kabupaten/kota, hierarki pelabuhan, serta kewenangan Pemerintah Pusat menurut "
    "Undang-Undang Nomor 17 Tahun 2008 sebagaimana telah diubah dengan Undang-Undang "
    "Nomor 6 Tahun 2023 perlu ditegaskan",
    "Pasal 15 dan Pasal 34 RUU menempatkan penetapan wilayah izin usaha pertambangan serta "
    "penerbitan izin mineral logam, batubara, mineral bukan logam, dan batuan pada "
    "provinsi, sedangkan Peraturan Presiden Nomor 55 Tahun 2022 mendelegasikan sebagian "
    "perizinan mineral bukan logam dan batuan kepada provinsi sehingga frasa seluruh "
    "kewenangan berada pada Pemerintah Pusat perlu dikoreksi",
    "Pasal 16 dan Pasal 21 RUU mengusulkan kewenangan provinsi mengelola pendidikan tinggi "
    "bidang kelautan, perikanan, dan keperawatan serta kewenangan kabupaten/kota mengelola "
    "pendidikan menengah, menetapkan kurikulum muatan lokal, dan menerbitkan izin "
    "pendidikan menengah, sedangkan menurut Undang-Undang Nomor 12 Tahun 2012 dan "
    "Lampiran I huruf A Undang-Undang Nomor 23 Tahun 2014 pendidikan tinggi merupakan "
    "urusan Pemerintah Pusat dan pendidikan menengah merupakan kewenangan provinsi",
    "Pasal 17, Pasal 18, Pasal 19, dan Pasal 23 RUU mengatur perizinan rumah sakit kelas B "
    "dan kelas C milik masyarakat, izin perdagangan antarpulau skala besar, serta izin "
    "pendirian balai latihan kerja, dengan catatan bahwa klasifikasi rumah sakit, batasan "
    "skala besar, dan mekanisme perizinan berusaha berbasis risiko belum dirumuskan secara "
    "tegas",
    "Pasal 24 RUU memberikan kewenangan kabupaten/kota mengelola semua klasifikasi jalan, "
    "mengelola terminal, dan menerbitkan perizinan angkutan darat, sehingga rumusan "
    "tersebut perlu dibatasi pada jalan kabupaten dan jalan kota sesuai status jalan "
    "menurut Undang-Undang Nomor 22 Tahun 2009 serta terminal penumpang tipe C",
    "Pasal 27 sampai dengan Pasal 29 RUU mengatur penerimaan daerah melalui pendapatan asli "
    "daerah, dana perimbangan, dana khusus kepulauan, dan dana lain yang sah, sedangkan "
    "Undang-Undang Nomor 1 Tahun 2022 tentang Hubungan Keuangan antara Pemerintah Pusat dan "
    "Pemerintahan Daerah tidak lagi mengenal nomenklatur dana perimbangan, belum mengenal "
    "dana khusus kepulauan, dan belum mengatur retribusi izin usaha perikanan sebagai jenis "
    "retribusi",
    "Pasal 30 RUU merancang dana khusus kepulauan yang bersumber dari Anggaran Pendapatan "
    "dan Belanja Negara di luar pagu dana transfer umum, sedangkan instrumen yang tersedia "
    "adalah faktor penyesuaian dalam perhitungan alokasi umum menurut Pasal 126 "
    "Undang-Undang Nomor 1 Tahun 2022 dan dana percepatan menurut Pasal 29 ayat (6) "
    "Undang-Undang Nomor 23 Tahun 2014 yang dapat menjadi titik temu",
]
FACTS["paparan"] += [
    "Pasal 34 dan Pasal 35 RUU mengenai ekonomi kelautan serta sarana dan prasarana "
    "dinilai telah memiliki pengaturan dalam peraturan perundang-undangan sektoral, "
    "antara lain Undang-Undang Nomor 20 Tahun 2003, Undang-Undang Nomor 1 Tahun 2009, "
    "Undang-Undang Nomor 36 Tahun 1999, dan Peraturan Menteri Perhubungan Nomor 50 Tahun "
    "2021, sehingga yang diperlukan adalah kejelasan kewenangan antartingkat pemerintahan",
    "Pasal 41 ayat (2) RUU menjadikan rencana zonasi yang ditetapkan menteri kelautan dan "
    "perikanan sebagai dasar pemanfaatan pulau-pulau kecil terluar, padahal Peraturan "
    "Pemerintah Nomor 21 Tahun 2021 mengatur integrasi rencana zonasi tersebut ke dalam "
    "rencana tata ruang kawasan strategis nasional, dan Pasal 252 RUU mencabut Pasal 4 "
    "Peraturan Pemerintah Nomor 62 Tahun 2010 sehingga redaksi isu perlu dipertajam",
    "kolom masyarakat daerah kepulauan dan partisipasi masyarakat pada naskah DIM masih "
    "kosong sehingga perlu ditelaah sebelum DIM difinalkan, antara lain menyangkut nelayan "
    "kecil dan masyarakat hukum adat",
    "catatan verifikasi menunjukkan Undang-Undang Nomor 44 Tahun 2009 tentang Rumah Sakit "
    "telah dicabut oleh Pasal 454 Undang-Undang Nomor 17 Tahun 2023, Undang-Undang Nomor 3 "
    "Tahun 2020 telah diubah dengan Undang-Undang Nomor 2 Tahun 2025, sitasi Lampiran II "
    "Undang-Undang Nomor 23 Tahun 2014 bidang pendidikan seharusnya Lampiran I huruf A, "
    "serta rezim perizinan dan Undang-Undang Pelayaran telah berkembang antara lain dengan "
    "Undang-Undang Nomor 66 Tahun 2024",
    "Paparan II menegaskan Konvensi Hukum Laut Perserikatan Bangsa-Bangsa Tahun 1982 hanya "
    "mengenal negara kepulauan sebagai subjek hukum internasional, sehingga status daerah "
    "kepulauan tidak otomatis menambah kewenangan baru dan penguatannya harus melalui "
    "kerangka urusan pemerintahan menurut Undang-Undang Nomor 23 Tahun 2014, termasuk "
    "kemungkinan penugasan kepada daerah provinsi yang berciri kepulauan melalui asas tugas "
    "pembantuan menurut Pasal 28",
    "data Badan Pusat Statistik yang diolah Direktorat Jenderal Otonomi Daerah menunjukkan "
    "karakteristik kewilayahan antarpovinsi sangat beragam dan korelasi antara jumlah pulau "
    "atau luas wilayah dengan indikator ekonomi dan sosial relatif lemah, sehingga pemberian "
    "kewenangan dan perlakuan fiskal khusus memerlukan kriteria yang objektif, terukur, dan "
    "selektif",
    "pengaturan kelembagaan dinilai tidak memerlukan pembentukan badan atau unit kerja baru "
    "karena Peraturan Pemerintah Nomor 18 Tahun 2016 telah menyediakan penataan perangkat "
    "daerah melalui pemetaan urusan pemerintahan dengan memperhitungkan faktor kesulitan "
    "geografis sebesar 1,4 bagi daerah yang berciri kepulauan sebagaimana Pasal 104 dan "
    "Pasal 107",
    "penyelesaian sengketa kewenangan telah tersedia melalui Dewan Pertimbangan Otonomi "
    "Daerah menurut Pasal 396 dan Pasal 397 Undang-Undang Nomor 23 Tahun 2014 serta Keputusan "
    "Presiden Nomor 1 Tahun 2016, sedangkan pengurangan kesenjangan pembangunan diarahkan "
    "pada afirmasi perencanaan dan pendanaan tanpa mengubah sistem kewenangan",
]
FACTS.update({
    "tanggapan_intro": (
        "Dengan memperhatikan kerangka pembagian urusan pemerintahan konkuren, ketentuan tata "
        "kelola perundang-undangan, serta ketentuan keuangan daerah, perwakilan Direktorat "
        "Jenderal Bina Pembangunan Daerah menyampaikan tanggapan dan rekomendasi sebagai "
        "berikut:"
    ),
    "tanggapan": [
        ("Dukungan terhadap Kebijakan (Aspek Positif):",
         "Direktorat Jenderal Bina Pembangunan Daerah mendukung penguatan afirmasi bagi daerah "
         "yang berciri kepulauan, khususnya percepatan pembangunan, konektivitas antarpulau, "
         "dan pemenuhan standar pelayanan minimal di pulau-pulau kecil terluar; mendorong "
         "keadilan fiskal melalui pengakuan atas biaya logistik antarpulau, indeks kemahalan "
         "konstruksi, dan faktor kesulitan geografis; serta mendukung penguatan sinergi "
         "perencanaan pembangunan daerah berbasis gugus kepulauan dalam dokumen perencanaan "
         "daerah."),
        ("Catatan dan Rekomendasi Mitigasi Risiko bagi Pemerintah Daerah (Aspek Mitigasi):",
         "Rumusan RUU perlu diarahkan sebagai instrumen afirmasi tanpa membentuk kategori "
         "daerah baru, jenis dana baru, maupun kelembagaan baru, dengan tetap menjaga "
         "harmonisasi terhadap Undang-Undang Nomor 23 Tahun 2014 dan undang-undang sektoral. "
         "Isu strategis dan langkah mitigasi disampaikan pada matriks sebagai berikut:"),
        ("Posisi Strategis dan Tindak Lanjut Direktorat Jenderal Bina Pembangunan Daerah:",
         "Peran Direktorat Jenderal Bina Pembangunan Daerah bersifat strategis untuk mengawal "
         "kepatuhan pembagian urusan pemerintahan konkuren agar rumusan pasal tidak mencederai "
         "arsitektur Undang-Undang Nomor 23 Tahun 2014; menyusun matriks harmonisasi per pasal "
         "beserta rumusan alternatif bersama Direktorat Jenderal Otonomi Daerah, Biro Hukum, "
         "dan kementerian teknis; serta memastikan DIM lingkup Kementerian Dalam Negeri final "
         "sebelum pembahasan bersama alat kelengkapan Dewan Perwakilan Rakyat, termasuk "
         "melengkapi kolom masyarakat daerah kepulauan dan partisipasi masyarakat."),
    ],
    "penutup": "Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut.",
})
# Rujukan: Paparan DIM slide 4-17 dan Paparan II slide 5-23; sintesis tanggapan Ditjen.
FACTS["matriks"] = [
    ("Nomenklatur Daerah Kepulauan di luar kerangka Undang-Undang Nomor 23 Tahun 2014 dan "
     "Konvensi Hukum Laut Tahun 1982",
     "Mengarahkan RUU sebagai instrumen afirmasi dan mempertimbangkan nomenklatur Daerah "
     "Berciri Kepulauan sesuai Pasal 1 angka 19 Undang-Undang Nomor 23 Tahun 2014, tanpa "
     "membentuk kategori daerah baru."),
    ("Rentang dan titik ukur kewenangan pengelolaan laut provinsi 4 sampai 12 mil laut serta "
     "pemberian wilayah laut 0 sampai 4 mil laut kepada kabupaten/kota",
     "Mempertahankan Pasal 27 Undang-Undang Nomor 23 Tahun 2014, yaitu 0 sampai 12 mil laut "
     "diukur dari garis pantai, menegaskan kabupaten/kota tidak memperoleh kewenangan "
     "pengelolaan sumber daya alam laut, dan menolak penarikan garis pangkal oleh pemerintah "
     "daerah."),
    ("Pergeseran perizinan perikanan dan pelabuhan perikanan dari Pemerintah Pusat dan "
     "provinsi kepada provinsi dan kabupaten/kota",
     "Mempertahankan Lampiran I huruf Y Undang-Undang Nomor 23 Tahun 2014 dan Peraturan "
     "Menteri Kelautan dan Perikanan Nomor 58 Tahun 2020 untuk kapal di atas 5 sampai dengan "
     "30 gross tonnage pada provinsi, menata ulang batas ukuran kapal, dan memperkuat "
     "pengawasan agar ruang tangkap nelayan kecil terlindungi."),
    ("Perluasan kewenangan sektor perhubungan, energi dan sumber daya mineral, pendidikan, "
     "kesehatan, perdagangan, serta ketenagakerjaan",
     "Menyusun matriks harmonisasi per pasal bersama kementerian teknis dengan memperbarui "
     "dasar hukum, antara lain Undang-Undang Nomor 2 Tahun 2025, Lampiran I huruf A "
     "Undang-Undang Nomor 23 Tahun 2014, Undang-Undang Nomor 66 Tahun 2024, dan "
     "Undang-Undang Nomor 17 Tahun 2023, serta mencantumkan alasan dan norma lex specialis "
     "atas setiap penyimpangan."),
]
FACTS["matriks"] += [
    ("Pembentukan Dana Khusus Kepulauan sebagai jenis transfer baru di luar rezim "
     "Undang-Undang Nomor 1 Tahun 2022",
     "Menolak pembentukan jenis dana baru dan mengarahkan pada penguatan faktor penyesuaian "
     "menurut Pasal 126 Undang-Undang Nomor 1 Tahun 2022 serta dana percepatan menurut "
     "Pasal 29 ayat (6) Undang-Undang Nomor 23 Tahun 2014, disertai uji biaya per unit "
     "layanan."),
    ("Rencana zonasi pulau-pulau kecil terluar sebagai dasar pemanfaatan serta pencabutan "
     "Pasal 4 Peraturan Pemerintah Nomor 62 Tahun 2010",
     "Merujuk rencana tata ruang kawasan strategis nasional yang telah terintegrasi menurut "
     "Peraturan Pemerintah Nomor 21 Tahun 2021 dan Pasal 245 RUU, mempertajam redaksi "
     "Pasal 41 ayat (2) dan Pasal 252, serta melengkapi pengaturan masyarakat hukum adat dan "
     "partisipasi masyarakat."),
]

# --------------------------------------------------------------------- helpers
ALIGN = {"JUSTIFY": WD_ALIGN_PARAGRAPH.JUSTIFY, "CENTER": WD_ALIGN_PARAGRAPH.CENTER,
         "LEFT": WD_ALIGN_PARAGRAPH.LEFT, "RIGHT": WD_ALIGN_PARAGRAPH.RIGHT}
THEME_ATTR = ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme")


def style_run(run, size=SIZE_ISI, bold=False, underline=False):
    """Paksa Arial eksplisit dan buang atribut font tema (pemicu temuan font-tema)."""
    run.font.name = FONT
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT)
    for attr in THEME_ATTR:
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    run.bold = bold
    run.underline = underline


def set_p(par, text, size=SIZE_ISI, bold=False, underline=False, align="JUSTIFY",
          before=0, after=0, ls=1.15, first=None, left=None, keep_next=None,
          keep_together=None, no_num=False):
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
    if first is not None:
        pf.first_line_indent = Pt(first)
    if keep_next is not None:
        pf.keep_with_next = keep_next
    if keep_together is not None:
        pf.keep_together = keep_together
    return par


def cell_text(cell, text, size=SIZE_ISI, bold=False, align="LEFT", ls=1.0):
    cell.text = ""
    for idx, line in enumerate(text.split("\n")):
        par = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        set_p(par, line, size=size, bold=bold, align=align, before=0, after=0, ls=ls, no_num=True)

# ---------------------------------------------------------------- numbering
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
    """Sisipkan penomoran kanonik: judul seksi (upperRoman), butir, dan sub-butir."""
    part = document.part.numbering_part.element
    abs_ids = [int(e.get(qn("w:abstractNumId"))) for e in part.findall(qn("w:abstractNum"))]
    num_ids = [int(e.get(qn("w:numId"))) for e in part.findall(qn("w:num"))]
    abs_next = max(abs_ids) + 1 if abs_ids else 1
    num_next = max(num_ids) + 1 if num_ids else 1

    abs_butir, abs_judul = abs_next, abs_next + 1
    num_butir, num_sub, num_judul = num_next, num_next + 1, num_next + 2

    first_num = part.find(qn("w:num"))
    tempat = list(part).index(first_num) if first_num is not None else len(part)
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


def clone_after(par):
    """Duplikasi paragraf (termasuk numPr) dan sisipkan tepat setelahnya."""
    baru = copy.deepcopy(par._p)
    par._p.addnext(baru)
    return Paragraph(baru, par._parent)


def drop(par):
    par._p.getparent().remove(par._p)

# -------------------------------------------------------------------- build
def _pos(seq, acuan):
    """Indeks paragraf acuan berdasarkan identitas elemen XML (Paragraph tanpa __eq__)."""
    for i, p in enumerate(seq):
        if p._p is acuan._p:
            return i
    raise SystemExit("ABORT: paragraf acuan tidak ditemukan pada dokumen")


def find_par(doc, needle):
    for p in doc.paragraphs:
        if needle in p.text:
            return p
    raise SystemExit(f"ABORT: paragraf template tidak ditemukan: {needle!r}")


def isi_tabel_atribut(doc):
    t0 = doc.tables[0]
    nilai = {0: FACTS["yth"], 1: FACTS["dari"], 2: FACTS["tembusan"],
             3: FACTS["nomor_marker"], 4: FACTS["tanggal"], 5: FACTS["sifat"],
             6: FACTS["lampiran"], 7: "Laporan Pelaksanaan " + FACTS["judul"]}
    for ri, val in nilai.items():
        cell_text(t0.cell(ri, 0), t0.cell(ri, 0).text.strip(), size=SIZE_ISI, ls=1.0)
        cell_text(t0.cell(ri, 1), ":", size=SIZE_ISI, ls=1.0)
        cell_text(t0.cell(ri, 2), val, size=SIZE_ISI, bold=False, align="LEFT", ls=1.0)
    t0.autofit = False
    for i, w in enumerate([Cm(2.95), Cm(0.5), Cm(13.05)]):
        t0.columns[i].width = w
        for row in t0.rows:
            row.cells[i].width = w


def isi_tabel_matriks(doc):
    t1 = doc.tables[1]
    judul_kolom = ("No", "Isu Strategis / Potensi Risiko",
                   "Rekomendasi Kebijakan dan Langkah Mitigasi")
    for ci, teks in enumerate(judul_kolom):
        cell_text(t1.cell(0, ci), teks, size=SIZE_TABEL, align="CENTER")
    for ri, (isu, rekomendasi) in enumerate(FACTS["matriks"], start=1):
        cell_text(t1.cell(ri, 0), str(ri), size=SIZE_TABEL, align="CENTER")
        cell_text(t1.cell(ri, 1), isu, size=SIZE_TABEL, align="JUSTIFY")
        cell_text(t1.cell(ri, 2), rekomendasi, size=SIZE_TABEL, align="JUSTIFY")


def build_docx(out_docx=OUT_DOCX):
    doc = docx.Document(str(TPL))
    kop_awal = len(doc.element.body.findall(".//" + qn("w:drawing")))
    if kop_awal < 1:
        raise SystemExit("ABORT: kop Garuda (<w:drawing>) tidak ditemukan pada template")
    if len(doc.tables) != 2:
        raise SystemExit(f"ABORT: jumlah tabel template tak terduga ({len(doc.tables)})")

    # Baku margin bawah 2,5 cm (kanon §8); margin atas/kiri/kanan tidak diubah.
    for seksi in doc.sections:
        seksi.bottom_margin = Cm(BATAS_BAWAH_CM)

    # --- koleksi jangkar SEBELUM mutasi (indeks akan bergeser setelah clone/drop)
    p_nota = find_par(doc, "NOTA DINAS")
    p_pembuka = find_par(doc, "Menindaklanjuti Surat Undangan")
    p_j1 = find_par(doc, "Pelaksanaan Kegiatan")
    p_pelaksanaan = find_par(doc, "Kegiatan {{judul_kegiatan_rapat}}")
    p_j2 = find_par(doc, "Hasil Pembahasan dan Pokok Pemaparan")
    p_intro2 = find_par(doc, "Dalam pertemuan tersebut")
    p_slot0 = find_par(doc, "{{sub_judul_paparan_1}}")
    p_slotN = find_par(doc, "{{poin_penjelasan_materi_4d}}")
    i0 = _pos(doc.paragraphs, p_slot0)
    iN = _pos(doc.paragraphs, p_slotN)
    slot_paparan = doc.paragraphs[i0:iN + 1]
    p_j3 = find_par(doc, "Tanggapan dan Rekomendasi Ditjen")
    p_intro3 = find_par(doc, "Berdasarkan analisis urusan pemerintahan konkuren")
    p_d1 = find_par(doc, "a. Dukungan terhadap Kebijakan")
    p_isi1 = find_par(doc, "{{poin_dukungan_kebijakan_1}}")
    p_d2 = find_par(doc, "b. Catatan dan Rekomendasi Mitigasi")
    p_pos = find_par(doc, "Posisi Strategis dan Tindak Lanjut")
    p_posintro = find_par(doc, "Peran Ditjen Bina Pembangunan Daerah dalam kebijakan")
    p_penutup = find_par(doc, "Demikian kami laporkan")
    p_ttd_jab = find_par(doc, "Analis Hukum Ahli Madya,")
    p_ttd_nama = find_par(doc, "Lady Diana Handayani, MH")
    p_ttd_pkt = find_par(doc, "Pembina Tk.I (IV/b)")
    p_ttd_nip = find_par(doc, "NIP 19830306 200812 2 001")

    # --- kepala naskah
    isi_tabel_atribut(doc)
    set_p(p_nota, "NOTA DINAS", bold=False, align="CENTER", before=6, after=6)
    set_p(p_pembuka, FACTS["pembuka"], before=8, after=6, first=36)

    nomor = add_numbering(doc)

    # --- seksi I
    set_p(p_j1, "Pelaksanaan Kegiatan", bold=False, before=6, after=3, left=18,
          keep_next=True)
    set_number(p_j1, nomor["judul"])
    set_p(p_pelaksanaan, FACTS["pelaksanaan"][0], before=0, after=4, first=36, left=18)
    par = clone_after(p_pelaksanaan)
    set_p(par, FACTS["pelaksanaan"][1], before=0, after=4, first=36, left=18)

    # --- seksi II
    set_p(p_j2, "Hasil Pembahasan dan Pokok Pemaparan", bold=False, before=6, after=3,
          left=18, keep_next=True)
    set_number(p_j2, nomor["judul"])
    set_p(p_intro2, FACTS["paparan_intro"], before=0, after=4, first=36, left=18)

    terakhir = None
    total = len(FACTS["paparan"])
    for i, teks in enumerate(FACTS["paparan"]):
        par = slot_paparan[i] if i < len(slot_paparan) else clone_after(terakhir)
        isi = teks[0].upper() + teks[1:] + ("." if i == total - 1 else ";")
        set_p(par, isi, before=0, after=2, left=36, no_num=True)
        set_number(par, nomor["butir"])
        terakhir = par
    for par in slot_paparan[total:]:
        drop(par)

    # --- seksi III: tiga sub-butir (numbering restart 1)
    set_p(p_j3, "Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah", bold=False,
          before=6, after=3, left=18, keep_next=True)
    set_number(p_j3, nomor["judul"])
    set_p(p_intro3, FACTS["tanggapan_intro"], before=0, after=4, first=36, left=18)

    grup1, grup2, grup3 = FACTS["tanggapan"]

    set_p(p_d1, grup1[0], before=4, after=2, left=36, keep_next=True, no_num=True)
    set_number(p_d1, nomor["sub"])
    set_p(p_isi1, grup1[1], before=0, after=4, left=36, first=0, no_num=True)

    semua = list(doc.paragraphs)
    for par in semua[_pos(semua, p_isi1) + 1:_pos(semua, p_d2)]:
        drop(par)

    set_p(p_d2, grup2[0], before=4, after=2, left=36, keep_next=True, no_num=True)
    set_number(p_d2, nomor["sub"])
    isi2 = clone_after(p_d2)
    set_p(isi2, grup2[1], before=0, after=4, left=36, first=0, no_num=True)

    semua = list(doc.paragraphs)
    for par in semua[_pos(semua, p_d2) + 1:_pos(semua, p_pos)]:
        if not par.text.strip():
            drop(par)

    set_p(p_pos, grup3[0], before=4, after=2, left=36, keep_next=True, no_num=True)
    set_number(p_pos, nomor["sub"])
    set_p(p_posintro, grup3[1], before=0, after=4, left=36, first=0, no_num=True)

    semua = list(doc.paragraphs)
    for par in semua[_pos(semua, p_posintro) + 1:_pos(semua, p_penutup)]:
        drop(par)

    isi_tabel_matriks(doc)

    # --- penutup dan blok tanda tangan (left indent 306 pt, tanpa tabel)
    set_p(p_penutup, FACTS["penutup"], before=8, after=16, first=36)
    ttd = FACTS["penandatangan"]
    for par, teks in ((p_ttd_jab, ttd["jabatan"]), (p_ttd_nama, ttd["nama"]),
                      (p_ttd_pkt, ttd["pangkat"]), (p_ttd_nip, ttd["nip"])):
        set_p(par, teks, align="LEFT", before=0, after=0, left=306, first=0)

    semua = list(doc.paragraphs)
    for par in semua[_pos(semua, p_ttd_jab) + 1:_pos(semua, p_ttd_nama)]:
        par.paragraph_format.left_indent = Pt(306)
        par.paragraph_format.first_line_indent = Pt(0)

    for par in semua[_pos(semua, p_penutup):_pos(semua, p_ttd_nama) + 1]:
        par.paragraph_format.keep_with_next = True
        par.paragraph_format.keep_together = True
    p_ttd_nip.paragraph_format.keep_together = True

    # --- buang paragraf kosong pembawa page break (risiko halaman yatim)
    for par in list(doc.paragraphs):
        if par.text.strip():
            continue
        for br in par._p.findall(".//" + qn("w:br")):
            if br.get(qn("w:type")) == "page":
                drop(par)
                break

    # --- sanitasi akhir: Arial eksplisit, tanpa atribut font tema
    def _sanitize(par):
        for r in par.runs:
            if r.text.strip():
                style_run(r, size=(r.font.size.pt if r.font.size else SIZE_ISI),
                          bold=bool(r.bold), underline=bool(r.underline))

    for par in doc.paragraphs:
        _sanitize(par)
    for tabel in doc.tables:
        for baris in tabel.rows:
            for sel in baris.cells:
                for par in sel.paragraphs:
                    _sanitize(par)

    sisa = doc.element.body.findall(".//" + qn("w:t"))
    teks = "".join(t.text or "" for t in sisa)
    if "{{" in teks or "}}" in teks:
        raise SystemExit("ABORT: placeholder {{...}} masih tersisa")

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))
    kop_akhir = len(docx.Document(str(out_docx)).element.body.findall(".//" + qn("w:drawing")))
    print(f"OK  DOCX : {out_docx}")
    print(f"    paragraf={len(doc.paragraphs)} tabel={len(doc.tables)} "
          f"drawing={kop_awal}->{kop_akhir}")
    return out_docx


def emit_spec(jalur):
    jalur = Path(jalur)
    jalur.parent.mkdir(parents=True, exist_ok=True)
    jalur.write_text(json.dumps(FACTS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK  SPEC : {jalur}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Generator ND Laporan Rapat DIM RUU Daerah Kepulauan.")
    p.add_argument("--out", type=Path, default=OUT_DOCX, help="jalur DOCX keluaran")
    p.add_argument("--emit-spec", nargs="?", const=str(SPEC_DEFAULT), default=None,
                   help="tulis spesifikasi JSON dari FACTS (satu sumber fakta)")
    p.add_argument("--fit-autentikasi", action="store_true",
                   help="setel margin bawah 1,5-2,5 cm agar penutup + tanda tangan satu halaman")
    args = p.parse_args(argv)
    if args.emit_spec:
        emit_spec(args.emit_spec)
    build_docx(args.out)
    if args.fit_autentikasi:
        sys.path.insert(0, str(ROOT / "scripts" / "ops"))
        from fit_autentikasi_nota import fit  # noqa: PLC0415 - impor lokal agar skrip ringan

        hasil = fit(args.out)
        if not hasil["ok"]:
            print("  PERINGATAN: penutup + autentikasi belum satu halaman dalam rentang "
                  "1,5-2,5 cm; periksa ruang tanda tangan atau panjang naskah")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
