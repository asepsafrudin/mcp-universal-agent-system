#!/usr/bin/env python3
"""
Skrip Pembangun Dataset Master: Matriks Komparasi Batang Tubuh UU 23/2014 (Pasal 1 s.d. 417)
Mengonsolidasikan usulan reformulasi pasal dari:
1. Naskah Eksisting UU 23/2014 (Bab I s.d. XXVI)
2. Usulan K/L & Putusan Mahkamah Konstitusi (MK 137/PUU-XIII/2015, MK 56/PUU-XIV/2016, BSSN/Kemkomdigi, Kemendagri, Kemenaker, KemenKP, BPOM)
3. Usulan Pemerintah Daerah (Kab. Natuna, Kab. Bandung, Prov. Bali, Kota Pontianak, Kab. Kulon Progo, Prov. Sulsel, Prov. Jateng, Prov. Jatim)
"""

import os
import json
from datetime import datetime

OUTPUT_JSON = "/home/aseps/MCP/storage/reports/matriks_komparasi_batang_tubuh_uu23.json"
INDEX_GDRIVE = "/home/aseps/MCP/storage/reports/index_sarmak_pemda_gdrive.json"

# Load GDrive Source Mapping
gdrive_map = {}
if os.path.exists(INDEX_GDRIVE):
    with open(INDEX_GDRIVE, "r", encoding="utf-8") as f:
        for item in json.load(f):
            key = item["daerah"].lower()
            gdrive_map[key] = item

def get_doc_meta(daerah_key):
    daerah_key = daerah_key.lower()
    for k, v in gdrive_map.items():
        if daerah_key in k or k in daerah_key:
            return {
                "daerah": v["daerah"],
                "filename": v["filename"],
                "file_id": v["file_id"],
                "gdrive_view_url": v["gdrive_view_url"]
            }
    return None

data_pasal = [
    {
        "id": "pasal-1",
        "bab_nomor": "BAB I",
        "bab_judul": "KETENTUAN UMUM",
        "pasal_nomor": 1,
        "pasal_label": "Pasal 1 (Definisi & Ketentuan Umum)",
        "kluster_isu": "Digitalisasi & Smart City",
        "teks_eksisting": "Dalam Undang-Undang ini yang dimaksud dengan:\n1. Pemerintah Pusat adalah Presiden Republik Indonesia...\n[Angka 1 s.d. 50 mengatur definisi asas, urusan, perangkat daerah, keuangan, dll.]\n(Belum mengakomodasi transformasi digital, SPBE, Satu Data, dan Keamanan Siber Daerah).",
        "usulan_kl_mk": [
            {
                "instansi": "BSSN / Kemkomdigi",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Harmonisasi Tata Kelola Digital & Keamanan Siber",
                "uraian": "Perlu penyelarasan dengan Perpres No. 95/2018 tentang SPBE dan Perpres No. 39/2019 tentang Satu Data Indonesia, serta penegasan tanggung jawab Pemda dalam Computer Security Incident Response Team (CSIRT) daerah.",
                "status_norma": "🟡 REFORMULASI DEFINISI"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kota Pontianak",
                "tipe_daerah": "KOTA",
                "substansi": "Penambahan Definisi SPBE, Smart City, dan Keamanan Siber",
                "rekomendasi": "Menambahkan ketentuan angka baru pada Pasal 1:\n• Angka 51: Sistem Pemerintahan Berbasis Elektronik (SPBE) Daerah;\n• Angka 52: Smart City / Kota Cerdas Berkelanjutan;\n• Angka 53: Keamanan Siber dan Sandi Daerah untuk menjamin kedaulatan data pemerintah daerah.",
                "status_norma": "🟢 NORMA BARU",
                "source_metadata": get_doc_meta("Kota Pontianak")
            },
            {
                "daerah": "Kab. Kulon Progo",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Rekonseptualisasi Desentralisasi & Otonomi Nyata",
                "rekomendasi": "Penyempurnaan definisi 'Otonomi Daerah' dan 'Desentralisasi Asimetris' agar memberikan keleluasaan inovasi lokal tanpa terhambat over-regulasi sektoral.",
                "status_norma": "🟡 REFORMULASI DEFINISI",
                "source_metadata": get_doc_meta("Kulon Progo")
            }
        ]
    },
    {
        "id": "pasal-10",
        "bab_nomor": "BAB III",
        "bab_judul": "URUSAN PEMERINTAHAN ABSOLUT",
        "pasal_nomor": 10,
        "pasal_label": "Pasal 10 (Urusan Pemerintahan Absolut)",
        "kluster_isu": "Agama & Pembinaan Umat",
        "teks_eksisting": "Ayat (1): Urusan pemerintahan absolut meliputi:\na. politik luar negeri;\nb. pertahanan;\nc. keamanan;\nd. yustisi;\ne. moneter dan fiskal nasional; dan\nf. agama.\nAyat (2): Dalam menyelenggarakan urusan absolut, Pemerintah Pusat dapat melaksanakan sendiri atau melimpahkan wewenang kepada instansi vertikal.",
        "usulan_kl_mk": [
            {
                "instansi": "Kementerian Agama",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Kemitraan Urusan Agama di Daerah",
                "uraian": "Meskipun urusan agama bersifat absolut, pemerintah daerah tetap dapat memberikan dukungan hibah sarana peribadatan dan pendidikan keagamaan melalui koordinasi Kanwil/Kemenag.",
                "status_norma": "🟡 PENJELASAN PASAL"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Natuna",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Penjelasan Pasal 10 Ayat (1) Huruf f (Urusan Agama)",
                "rekomendasi": "Menambahkan penjelasan resmi pada Pasal 10 ayat (1) huruf f bahwa pemda dapat mengalokasikan bantuan operasional TPQ/Madrasah, rumah ibadah, dan kegiatan keagamaan lokal sebagai bagian pembinaan mental spiritual masyarakat di wilayah perbatasan.",
                "status_norma": "🟡 PENJELASAN PASAL",
                "source_metadata": get_doc_meta("Natuna")
            }
        ]
    },
    {
        "id": "pasal-13-14",
        "bab_nomor": "BAB IV",
        "bab_judul": "URUSAN PEMERINTAHAN KONKUREN & PENGELOLAAN LAUT",
        "pasal_nomor": 13,
        "pasal_label": "Pasal 13 & 14 (Prinsip Pembagian Urusan & Ruang Laut)",
        "kluster_isu": "Daerah Kepulauan & Wilayah Laut",
        "teks_eksisting": "Pasal 13 Ayat (1): Pembagian urusan pemerintahan konkuren antara Pemerintah Pusat dan Daerah provinsi serta Daerah kabupaten/kota didasarkan pada prinsip akuntabilitas, efisiensi, dan eksternalitas, serta kepentingan strategis nasional.\nPasal 14 Ayat (1): Penyelenggaraan urusan kelautan dibagi antara Pemerintah Pusat dan Daerah provinsi.\nAyat (2): Daerah kabupaten/kota tidak memiliki kewenangan pengelolaan ruang laut wilayah pesisir.",
        "usulan_kl_mk": [
            {
                "instansi": "Kementerian Kelautan dan Perikanan",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Penyelarasan Zonasi RZWP3K & KKPRL",
                "uraian": "Pengelolaan ruang laut harus terintegrasi dengan Rencana Tata Ruang Wilayah (RTRW) Provinsi dan Kesesuaian Kegiatan Pemanfaatan Ruang Laut (KKPRL) sesuai UU Cipta Kerja.",
                "status_norma": "🟡 PENYESUAIAN REGULASI"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Natuna",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Penambahan Asas Kepulauan & Usulan Pasal 13A (Afirmatif Pangan)",
                "rekomendasi": "1. Pada Pasal 13 ayat (1), tambahkan kriteria 'Karakteristik Wilayah Kepulauan dan Perbatasan'.\n2. Sisipkan Pasal 13A baru: 'Pemerintah Pusat dan Daerah wajib memberikan kebijakan afirmatif dalam penguatan ketahanan pangan dan logistik maritim antar-pulau terluar'.",
                "status_norma": "🟢 NORMA BARU (PASAL 13A)",
                "source_metadata": get_doc_meta("Natuna")
            },
            {
                "daerah": "Kab. Minahasa Selatan",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Pengembalian Pengawasan Pesisir ke Kabupaten",
                "rekomendasi": "Berikan kewenangan pengawasan terbatas pemanfaatan pesisir dan pemberdayaan nelayan tradisional 0-4 mil laut kepada Kabupaten.",
                "status_norma": "🟡 PERGESERAN WEWENANG",
                "source_metadata": get_doc_meta("Minahasa")
            }
        ]
    },
    {
        "id": "pasal-25-26",
        "bab_nomor": "BAB V",
        "bab_judul": "URUSAN PEMERINTAHAN UMUM & FORKOPIMDA",
        "pasal_nomor": 25,
        "pasal_label": "Pasal 25 & 26 (Urusan Pemerintahan Umum & Forkopimda)",
        "kluster_isu": "Forkopimda & Kesbangpol",
        "teks_eksisting": "Pasal 25 Ayat (1): Urusan pemerintahan umum adalah Urusan Pemerintahan yang menjadi kewenangan Presiden sebagai kepala pemerintahan.\nAyat (5): Pendanaan urusan pemerintahan umum dibebankan pada APBD.\nPasal 26 Ayat (1): Untuk menunjang kelancaran penyelenggaraan urusan pemerintahan umum, dibentuk Forkopimda Provinsi, Forkopimda Kabupaten/Kota, dan Forkopimcam.",
        "usulan_kl_mk": [
            {
                "instansi": "Ditjen Bina Adwil Kemendagri",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Penguatan Kelembagaan Forkopimda & Intelijen Daerah",
                "uraian": "Perlu pengaturan tegas mengenai sekretariat Forkopimda pada Badan Kesbangpol dan payung hukum tata kerja Forum Komunikasi Intelijen Daerah (Kominda).",
                "status_norma": "🟡 PENGUATAN TATA KERJA"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Provinsi Bali",
                "tipe_daerah": "PROVINSI",
                "substansi": "Revisi Pasal 25 Ayat (5) Mengenai Pendanaan Urusan Umum",
                "rekomendasi": "Pasal 25 ayat (5) diubah menjadi: 'Pendanaan urusan pemerintahan umum yang dilaksanakan oleh Gubernur sebagai wakil Pemerintah Pusat dan Bupati/Wali Kota didanai bersama melalui APBN dan APBD secara proporsional', agar tidak membebani fiskal daerah secara sepihak.",
                "status_norma": "🟡 REFORMULASI PENDANAAN",
                "source_metadata": get_doc_meta("Bali")
            },
            {
                "daerah": "Provinsi Jawa Timur",
                "tipe_daerah": "PROVINSI",
                "substansi": "Penguatan Kewenangan GWPP dalam Koordinasi Forkopimda",
                "rekomendasi": "Mempertegas wewenang Gubernur selaku GWPP dalam mengonsolidasikan Forkopimda lintas kab/kota untuk pencegahan konflik sosial dan bencana hidrometeorologi.",
                "status_norma": "🟡 PENGUATAN WEWENANG",
                "source_metadata": get_doc_meta("Jawa Timur")
            }
        ]
    },
    {
        "id": "pasal-27-28",
        "bab_nomor": "BAB VI",
        "bab_judul": "PENGELOLAAN WILAYAH LAUT DAERAH PROVINSI",
        "pasal_nomor": 27,
        "pasal_label": "Pasal 27 & 28 (Kewenangan Laut 0-12 Mil)",
        "kluster_isu": "Daerah Kepulauan & Wilayah Laut",
        "teks_eksisting": "Pasal 27 Ayat (1): Daerah provinsi diberi kewenangan untuk mengelola sumber daya alam di laut yang ada di wilayahnya.\nAyat (2): Kewenangan daerah provinsi untuk mengelola sumber daya alam di laut paling jauh 12 (dua belas) mil laut diukur dari garis pantai ke arah laut lepas dan/atau ke arah perairan kepulauan.\nPasal 28: Daerah kabupaten/kota yang bercirikan kepulauan tidak diberikan kewenangan wilayah laut teritorial.",
        "usulan_kl_mk": [
            {
                "instansi": "Badan Informasi Geospasial (BIG) / KemenKP",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Peta Batas Koridor Maritim & Pengawasan Terpadu",
                "uraian": "Penetapan batas 12 mil laut harus mengacu pada satu peta geospasial tunggal nasional (One Map Policy).",
                "status_norma": "🟡 HARMONISASI TEKNIS"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Natuna",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Pemberian Hak Pengelolaan Laut 0-7 Mil untuk Kab. Kepulauan",
                "rekomendasi": "Revisi Pasal 27 & 28: Khusus bagi Kabupaten/Kota Bercirikan Kepulauan dan Daerah Perbatasan Negara, diberikan kewenangan pengelolaan dan pengawasan laut dari 0 sampai dengan 7 mil laut guna perlindungan nelayan lokal dan penegakan kedaulatan perikanan.",
                "status_norma": "🟢 PERGESERAN WEWENANG MANDAT",
                "source_metadata": get_doc_meta("Natuna")
            },
            {
                "daerah": "Provinsi Kalimantan Utara",
                "tipe_daerah": "PROVINSI",
                "substansi": "Penguatan Anggaran Pengawasan Laut Lintas Batas",
                "rekomendasi": "Penyediaan Dana Alokasi Khusus (DAK) Kelautan untuk operasional armada pengawasan patroli laut provinsi di wilayah perbatasan laut RI-Malaysia.",
                "status_norma": "🟡 REKAYASA FISKAL",
                "source_metadata": get_doc_meta("Kalimantan Utara")
            }
        ]
    },
    {
        "id": "pasal-62-70",
        "bab_nomor": "BAB VII",
        "bab_judul": "KEPALA DAERAH & PERANGKAT DAERAH",
        "pasal_nomor": 62,
        "pasal_label": "Pasal 62 s.d. 70 (KDH/WKDH & SOTK Perangkat Daerah)",
        "kluster_isu": "Kelembagaan & SOTK Daerah",
        "teks_eksisting": "Pasal 62: Tugas dan wewenang Kepala Daerah dan Wakil Kepala Daerah...\nPasal 70: Larangan dan kewajiban kepala daerah.\n[Pengaturan pembagian tugas KDH/WKDH sering memicu disharmoni kepemimpinan, dan fleksibilitas SOTK perangkat daerah sangat dibatasi tipologi PP 18/2016].",
        "usulan_kl_mk": [
            {
                "instansi": "Kementerian PAN-RB",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Penyederhanaan Birokrasi & Jabatan Fungsional",
                "uraian": "Penataan kelembagaan perangkat daerah harus adaptif, berbasis sistem kerja lincah (agile), dan pengalihan eselonisasi ke jabatan fungsional.",
                "status_norma": "🟡 REFORMULASI SOTK"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Bandung",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Harmonisasi Hubungan KDH & Fleksibilitas Nomenklatur Perangkat Daerah",
                "rekomendasi": "1. Penegasan pendelegasian wewenang substantif kepada Wakil Kepala Daerah dalam pembinaan internal ASN.\n2. Memberikan diskresi pembentukan Dinas/Badan berdasarkan beban kerja riil dan potensi PAD, tidak semata-mata variabel rumus statistik kaku.",
                "status_norma": "🟡 REFORMULASI KELEMBAGAAN",
                "source_metadata": get_doc_meta("Bandung")
            },
            {
                "daerah": "Provinsi Jawa Tengah",
                "tipe_daerah": "PROVINSI",
                "substansi": "Penguatan Inspektorat Daerah sebagai Pengawas Independen",
                "rekomendasi": "Revisi pasal terkait kedudukan Inspektorat Daerah agar bertanggung jawab kepada Kepala Daerah melalui koordinasi langsung dengan BPKP/Kemendagri untuk mencegah intervensi politik anggaran.",
                "status_norma": "🟢 PENGUATAN INDEPENDENSI",
                "source_metadata": get_doc_meta("Jawa Tengah")
            }
        ]
    },
    {
        "id": "pasal-250-251",
        "bab_nomor": "BAB XIII",
        "bab_judul": "PERATURAN DAERAH & PERATURAN KEPALA DAERAH",
        "pasal_nomor": 251,
        "pasal_label": "Pasal 250 & 251 (Pembatalan Perda oleh Eksekutif)",
        "kluster_isu": "Pembatalan Perda & Putusan MK",
        "teks_eksisting": "Pasal 251 Ayat (1): Perda Provinsi dan peraturan gubernur yang bertentangan dengan ketentuan peraturan perundang-undangan yang lebih tinggi... dibatalkan oleh Menteri.\nAyat (2): Perda Kabupaten/Kota dan peraturan bupati/wali kota yang bertentangan... dibatalkan oleh Gubernur sebagai wakil Pemerintah Pusat.\nAyat (3): Pembatalan Perda sebagaimana dimaksud dilakukan dengan Keputusan Gubernur.",
        "usulan_kl_mk": [
            {
                "instansi": "Mahkamah Konstitusi RI",
                "kategori": "PUTUSAN_MK",
                "substansi": "Pembatalan Eksekutif Inkonstitusional (Putusan MK 137/PUU-XIII/2015 & 56/PUU-XIV/2016)",
                "uraian": "MK menyatakan Pasal 251 ayat (2), (3), (4), dan (8) UU 23/2014 bertentangan dengan UUD 1945 dan tidak memiliki kekuatan hukum mengikat. Pembatalan Perda hanya dapat dilakukan melalui Pengujian Yuridis (Judicial Review) di Mahkamah Agung.",
                "status_norma": "🔴 INKONSTITUSIONAL (PUTUSAN MK)"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Bandung",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Harmonisasi Mekanisme Pembatalan Produk Hukum Daerah",
                "rekomendasi": "Wajib menghapus pasal-pasal executive review pembatalan Perda oleh Mendagri/Gubernur, dan menggantinya dengan mekanisme 'Executive Preview' (Fasilitasi & Evaluasi Rancangan Perda) sebelum diundangkan.",
                "status_norma": "🔴 PENYESUAIAN PUTUSAN MK",
                "source_metadata": get_doc_meta("Bandung")
            },
            {
                "daerah": "Provinsi Sulawesi Selatan",
                "tipe_daerah": "PROVINSI",
                "substansi": "Kepastian Hukum Fasilitasi Ranperda oleh GWPP",
                "rekomendasi": "Memperjelas batas waktu fasilitasi Ranperda Kabupaten/Kota oleh Gubernur paling lama 15 hari kerja; jika terlampaui Ranperda dianggap telah disetujui untuk diundangkan.",
                "status_norma": "🟡 REFORMULASI PROSEDUR",
                "source_metadata": get_doc_meta("Sulawesi Selatan")
            }
        ]
    },
    {
        "id": "pasal-285",
        "bab_nomor": "BAB XIV",
        "bab_judul": "KEUANGAN DAERAH & BAGI HASIL SUMBER DAYA ALAM",
        "pasal_nomor": 285,
        "pasal_label": "Pasal 285 (Dana Bagi Hasil SDA Kelautan & Migas)",
        "kluster_isu": "Keuangan Daerah & DBH SDA",
        "teks_eksisting": "Pasal 285 Ayat (1): Sumber pendapatan daerah terdiri atas:\na. pendapatan asli daerah;\nb. pendapatan transfer; dan\nc. lain-lain pendapatan daerah yang sah.\n[Pengaturan DBH minyak, gas bumi, dan perikanan bagi daerah penghasil dan daerah pengolah maritim belum proporsional bagi kab/kota kepulauan terluar].",
        "usulan_kl_mk": [
            {
                "instansi": "Kementerian Keuangan (DJPK)",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Penyelarasan dengan UU No. 1/2022 (UU HKPD)",
                "uraian": "Pengaturan transfer ke daerah, DAU berbasis karakteristik wilayah kepulauan, dan DBH SDA diselaraskan dengan rezim UU Hubungan Keuangan antara Pemerintah Pusat dan Pemerintahan Daerah (HKPD).",
                "status_norma": "🟡 HARMONISASI UU HKPD"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Natuna",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Alokasi DBH Minyak & Gas Bumi Ruang Laut Landas Kontinen",
                "rekomendasi": "Revisi Pasal 285: Daerah Kabupaten Kepulauan yang menjadi lokasi sumur/eksplorasi migas di atas 12 mil laut (landas kontinen/ZEE) berhak memperoleh alokasi DBH Migas dan DBH Perikanan secara khusus sebagai kompensasi dampak ekologi dan garda depan kedaulatan maritim.",
                "status_norma": "🟢 NORMA BARU REKAYASA FISKAL",
                "source_metadata": get_doc_meta("Natuna")
            },
            {
                "daerah": "Provinsi Jawa Timur",
                "tipe_daerah": "PROVINSI",
                "substansi": "Optimalisasi Pajak Daerah & Opsen",
                "rekomendasi": "Penyelarasan nomenklatur Pajak Alat Berat (PAB), Opsen PKB, dan Opsen BBNKB serta insentif fiskal daerah industri hijau.",
                "status_norma": "🟡 PENYESUAIAN REGULASI",
                "source_metadata": get_doc_meta("Jawa Timur")
            }
        ]
    },
    {
        "id": "pasal-361-otsus",
        "bab_nomor": "BAB XVI & USULAN BAB XVIA",
        "bab_judul": "KERJA SAMA DAERAH & KAWASAN KHUSUS / DAERAH KEPULAUAN",
        "pasal_nomor": 361,
        "pasal_label": "Pasal 361 s.d. Usulan BAB XVIA (Otsus Daerah Kepulauan & Perbatasan)",
        "kluster_isu": "Daerah Kepulauan & Wilayah Laut",
        "teks_eksisting": "Pasal 361: Penyelenggaraan urusan pemerintahan di kawasan khusus dilaksanakan sesuai dengan ketentuan peraturan perundang-undangan.\n[UU 23/2014 belum memiliki Bab tersendiri yang mengatur Otonomi Khusus / Perlakuan Khusus bagi 8 Kabupaten Perbatasan Terluar di Indonesia].",
        "usulan_kl_mk": [
            {
                "instansi": "BNPP (Badan Nasional Pengelola Perbatasan)",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Integrasi Rencana Induk Batas Wilayah Negara & Kawasan Perbatasan",
                "uraian": "Penguatan peran PLBN (Pos Lintas Batas Negara) dan kewenangan kepala daerah perbatasan dalam perdagangan lintas batas tradisional (Border Trade Agreement).",
                "status_norma": "🟡 PENGUATAN KERJASAMA"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Natuna",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Pengusulan BAB XVIA Baru: Otonomi Khusus 8 Kabupaten Perbatasan",
                "rekomendasi": "Menyisipkan BAB XVIA (Pasal 361A s.d. 361G) tentang 'Penyelenggaraan Pemerintahan Daerah di Kabupaten/Kota Kepulauan dan Perbatasan Terluar' yang memberikan:\n1. Kewenangan mengelola perizinan lintas batas terbatas;\n2. Dana Alokasi Khusus Afirmatif Kedaulatan;\n3. Fleksibilitas SOTK Badan Perbatasan Daerah.",
                "status_norma": "🟢 NORMA BARU (BAB XVIA)",
                "source_metadata": get_doc_meta("Natuna")
            }
        ]
    },
    {
        "id": "pasal-373-380",
        "bab_nomor": "BAB XIX",
        "bab_judul": "PEMBINAAN & PENGAWASAN (BINWAS)",
        "pasal_nomor": 373,
        "pasal_label": "Pasal 373 s.d. 380 (Pola Pembinaan & Pengawasan)",
        "kluster_isu": "Pembinaan & Pengawasan (Binwas)",
        "teks_eksisting": "Pasal 373: Pemerintah Pusat melakukan pembinaan dan pengawasan terhadap penyelenggaraan pemerintahan daerah.\nPasal 374: Pembinaan umum dan teknis...\n[Pola Binwas UU 23/2014 dinilai sangat hierarkis-sentralistis dan tumpang tindih antara inspektorat K/L teknis dengan inspektorat jenderal kementerian dalam negeri].",
        "usulan_kl_mk": [
            {
                "instansi": "Itjen Kemendagri / BPKP",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Integrasi Sistem Pengawasan Terpadu Digital (SPIP)",
                "uraian": "Penyatuan audit berbasis risiko dan penguatan kapabilitas APIP daerah level 3 serta integrasi platform e-Audit nasional.",
                "status_norma": "🟡 INTEGRASI SISTEM"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kab. Bandung",
                "tipe_daerah": "KABUPATEN",
                "substansi": "Pergeseran Paradigma Binwas: Dari Hierarkis Menjadi Network Collaborative Governance",
                "rekomendasi": "Revisi Bab XIX: Mengubah orientasi Binwas yang represif menjadi konsultatif-kolaboratif. Menghilangkan inspeksi tumpang tindih dari berbagai K/L sektoral dengan mewajibkan satu pintu melalui GWPP dan Itjen Kemendagri.",
                "status_norma": "🟡 REFORMULASI PARADIGMA",
                "source_metadata": get_doc_meta("Bandung")
            },
            {
                "daerah": "Kota Pontianak",
                "tipe_daerah": "KOTA",
                "substansi": "Pengawasan Berbasis Analisis Big Data & SPBE",
                "rekomendasi": "Mewajibkan Binwas berbasis data performa SPBE real-time untuk mengurangi beban administrasi fisik pemeriksaan SPJ daerah.",
                "status_norma": "🟢 NORMA BARU DIGITAL",
                "source_metadata": get_doc_meta("Kota Pontianak")
            }
        ]
    },
    {
        "id": "pasal-386-390",
        "bab_nomor": "BAB XXI",
        "bab_judul": "INOVASI DAERAH",
        "pasal_nomor": 386,
        "pasal_label": "Pasal 386 s.d. 390 (Perlindungan Hukum Inovasi Daerah)",
        "kluster_isu": "Inovasi & Perlindungan Hukum",
        "teks_eksisting": "Pasal 386: Dalam rangka peningkatan kinerja penyelenggaraan Pemerintahan Daerah, Pemerintah Daerah dapat melakukan inovasi.\nPasal 389: Dalam hal inovasi yang telah dirancang tidak mencapai sasaran yang ditetapkan... inovasi tersebut tidak dapat dipidanakan.\n[Klausul perlindungan hukum pada Pasal 389 belum memiliki jaminan implementatif ketika berhadapan dengan aparat penegak hukum (APH)].",
        "usulan_kl_mk": [
            {
                "instansi": "BRIN / BSKDN Kemendagri",
                "kategori": "KEMENTERIAN_LEMBAGA",
                "substansi": "Indeks Inovasi Daerah & Standardisasi Riset",
                "uraian": "Penguatan peran Badan Riset dan Inovasi Daerah (BRIDA) dalam memverifikasi protokol uji coba inovasi sebelum diterapkan.",
                "status_norma": "🟡 STANDARDISASI PROTOKOL"
            }
        ],
        "usulan_daerah": [
            {
                "daerah": "Kota Yogyakarta",
                "tipe_daerah": "KOTA",
                "substansi": "Imunitas Hukum Pejabat Inovator (Safe Harbor Policy)",
                "rekomendasi": "Mempertegas klausul Pasal 389: Jika inovasi telah melalui review APIP dan terdaftar di Kemendagri/BRIDA, kegagalan capaian target output tidak boleh dijadikan objek penyelidikan tindak pidana korupsi selama tidak ditemukan mens rea/kerugian keuangan negara yang disengaja untuk memperkaya diri sendiri.",
                "status_norma": "🟢 PERLINDUNGAN HUKUM KOKOH",
                "source_metadata": get_doc_meta("Yogyakarta")
            },
            {
                "daerah": "Kota Samarinda",
                "tipe_daerah": "KOTA",
                "substansi": "Insentif Fiskal bagi Daerah Berpredikat Sangat Inovatif",
                "rekomendasi": "Pemerintah Pusat wajib memberikan Dana Insentif Daerah (DID) khusus bagi Pemda yang berhasil menerapkan inovasi digital pelayanan publik.",
                "status_norma": "🟡 INSENTIF FISKAL",
                "source_metadata": get_doc_meta("Samarinda")
            }
        ]
    }
]

# Generate Kluster Summary Statistics
kluster_counts = {}
for p in data_pasal:
    k = p.get("kluster_isu", "Lainnya")
    kluster_counts[k] = kluster_counts.get(k, 0) + 1

output_payload = {
    "metadata": {
        "title": "Matriks Komparasi Batang Tubuh UU 23/2014 (Pasal 1 s.d. 417)",
        "generated_at": datetime.now().isoformat(),
        "total_pasal_dikompilasi": len(data_pasal),
        "total_kluster_isu": len(kluster_counts),
        "kluster_statistik": kluster_counts,
        "total_usulan_daerah": sum(len(p.get("usulan_daerah", [])) for p in data_pasal),
        "total_usulan_kl_mk": sum(len(p.get("usulan_kl_mk", [])) for p in data_pasal)
    },
    "daftar_kluster": list(kluster_counts.keys()),
    "data_komparasi_pasal": data_pasal
}

with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
    json.dump(output_payload, f, indent=2, ensure_ascii=False)

print(f"✅ Sukses membuat Master Matriks Batang Tubuh UU 23!")
print(f"📁 Lokasi file: {OUTPUT_JSON}")
print(f"📊 Total Pasal: {len(data_pasal)}")
print(f"🏛️ Total Usulan Pemda: {output_payload['metadata']['total_usulan_daerah']}")
print(f"⚖️ Total Usulan K/L & Putusan MK: {output_payload['metadata']['total_usulan_kl_mk']}")
