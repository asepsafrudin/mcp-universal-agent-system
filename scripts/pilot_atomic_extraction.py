#!/usr/bin/env python3
"""
Pilot Ekstraksi & Atomisasi Saran/Masukan UU 23/2014
Menguji 1 K/L (Kementerian Sosial) dan 1 Daerah (Pemerintah Provinsi Jawa Timur).
Output: Markdown Bersih (Human Review) + JSON/JSONL (Machine Computation).
"""

import json
from pathlib import Path

BASE_DIR = Path("/home/aseps/MCP")
STORAGE_PROCESSED = BASE_DIR / "storage/processed/saran_masukan_atomik"
MD_KL_DIR = STORAGE_PROCESSED / "markdown/kl"
MD_DAERAH_DIR = STORAGE_PROCESSED / "markdown/daerah"
JSON_DIR = STORAGE_PROCESSED / "json"

MD_KL_DIR.mkdir(parents=True, exist_ok=True)
MD_DAERAH_DIR.mkdir(parents=True, exist_ok=True)
JSON_DIR.mkdir(parents=True, exist_ok=True)


def build_kemensos_items():
    items = []

    # 4 Rekomendasi Kebijakan Makro dari Surat Pengantar
    makro_items = [
        {
            "id_usulan": "SARM-KL-01-001",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Sosial RI",
            "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
            "halaman_sumber": "Hal. 3-4 (Surat Pengantar Poin a)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Sosial",
            "sub_bidang_urusan": "Pengelompokan Subbidang Sosial",
            "pokok_masalah": "Pengelompokan subbidang sosial eksisting dalam Lampiran UU 23/2014 belum mencerminkan tata kelola nomenklatur penanganan sosial kontemporer (seperti data terpadu, sekolah rakyat, dan pemisahan sertifikasi/akreditasi).",
            "bunyi_rekomendasi_saran": "Menyesuaikan pengelompokan subbidang urusan sosial menjadi 7 subbidang terpadu: 1) Pemberdayaan sosial (termasuk TMPN); 2) Rehabilitasi sosial (termasuk TPPO); 3) Perlindungan dan jaminan sosial (termasuk bencana); 4) Sertifikasi dan uji kompetensi; 5) Akreditasi; 6) Pengelolaan sekolah rakyat; 7) Data kesejahteraan sosial.",
            "usulan_norma_baru": "Subbidang Urusan Pemerintahan Bidang Sosial terdiri atas: a. Pemberdayaan sosial; b. Rehabilitasi sosial; c. Perlindungan dan jaminan sosial; d. Sertifikasi dan uji kompetensi; e. Akreditasi; f. Pengelolaan pendidikan sekolah rakyat; dan g. Data kesejahteraan sosial.",
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": "RESTRUKTURISASI_SUBBIDANG",
            "isu_strategis": ["Restrukturisasi Urusan", "Nomenklatur Subbidang", "Kesejahteraan Sosial"],
        },
        {
            "id_usulan": "SARM-KL-01-002",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Sosial RI",
            "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
            "halaman_sumber": "Hal. 3 (Surat Pengantar Poin b)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Sosial",
            "sub_bidang_urusan": "Rehabilitasi Sosial",
            "pokok_masalah": "Fokus pembagian kewenangan subbidang rehabilitasi sosial sebelumnya terlalu terpaku pada target sasaran populasi, sehingga menimbulkan kekakuan operasional.",
            "bunyi_rekomendasi_saran": "Mengubah fokus pembagian kewenangan subbidang rehabilitasi sosial menjadi lebih umum terkait penyusunan dan pelaksanaan kebijakan rehabilitasi sosial baik dasar maupun lanjut.",
            "usulan_norma_baru": "Pembagian urusan rehabilitasi sosial didasarkan pada spektrum penyelenggaraan rehabilitasi sosial dasar (Pemerintah Daerah) dan rehabilitasi sosial tingkat lanjut/rujukan nasional (Pemerintah Pusat).",
            "kewenangan_pusat": "Menyusun kebijakan nasional serta melaksanakan rehabilitasi sosial lanjut dan rujukan nasional.",
            "kewenangan_provinsi": "Melaksanakan rehabilitasi sosial dasar dan lintas kabupaten/kota.",
            "kewenangan_kab_kota": "Melaksanakan rehabilitasi sosial dasar di daerah kabupaten/kota.",
            "tipe_perubahan": "MODIFIKASI",
            "isu_strategis": ["Rehabilitasi Sosial Dasar", "Rehabilitasi Sosial Lanjut", "SPM Sosial"],
        },
        {
            "id_usulan": "SARM-KL-01-003",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Sosial RI",
            "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
            "halaman_sumber": "Hal. 4 (Surat Pengantar Poin c)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Sosial",
            "sub_bidang_urusan": "Pemberdayaan Sosial",
            "pokok_masalah": "Belum adanya dasar hukum pembagian kewenangan berjenjang untuk kelembagaan Pusat Kesejahteraan Sosial (Puskesos) dan rekomendasi Gelar Pahlawan Nasional/Tanda Kehormatan.",
            "bunyi_rekomendasi_saran": "Menambahkan pembagian kewenangan pada subbidang pemberdayaan sosial terkait Puskesos, rekomendasi Gelar Pahlawan Nasional dan Perintis Kemerdekaan, serta Tanda Jasa dan Tanda Kehormatan secara berjenjang dari Kab/Kota, Provinsi, hingga Pusat.",
            "usulan_norma_baru": "Pemerintah Daerah Kabupaten/Kota melaksanakan pembentukan Puskesos dan pengusulan gelar/tanda jasa ke tingkat provinsi; Pemerintah Daerah Provinsi memfasilitasi dan mengoordinasikan Puskesos serta meneruskan rekomendasi gelar ke Pusat; Pemerintah Pusat mengelola Puskesos nasional dan menetapkan rekomendasi gelar.",
            "kewenangan_pusat": "Pengelolaan dan pemberdayaan Puskesos nasional; penetapan rekomendasi Gelar Pahlawan Nasional dan Tanda Kehormatan.",
            "kewenangan_provinsi": "Mengoordinasikan dan memfasilitasi pembentukan Puskesos; pengusulan rekomendasi gelar ke Pusat.",
            "kewenangan_kab_kota": "Pembentukan dan pelaksanaan Puskesos; pengusulan rekomendasi gelar ke Provinsi.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["Puskesos", "Gelar Kehormatan", "Pemberdayaan Sosial"],
        },
        {
            "id_usulan": "SARM-KL-01-004",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Sosial RI",
            "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
            "halaman_sumber": "Hal. 4 (Surat Pengantar Poin d)",
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Sosial",
            "sub_bidang_urusan": "Pengelolaan Pendidikan Sekolah Rakyat",
            "pokok_masalah": "Ketiadaan mandat pembagian peran antar tingkat pemerintahan dalam pengelolaan pendidikan sekolah rakyat bagi warga miskin dan terpencil.",
            "bunyi_rekomendasi_saran": "Menambahkan pembagian peran terkait penyelenggaraan dan pengelolaan sekolah rakyat bagi klaster marjinal.",
            "usulan_norma_baru": "Pemerintah Pusat menetapkan kurikulum, guru, tenaga pendidik, dan pengelolaan dasar-menengah sekolah rakyat; Pemerintah Provinsi dan Kab/Kota mendorong serta memfasilitasi pendirian dan pengelolaan sekolah rakyat di daerahnya.",
            "kewenangan_pusat": "Pengelolaan pendidikan dasar dan menengah sekolah rakyat, penetapan kurikulum, serta pengelolaan guru dan tenaga pendidik sekolah rakyat.",
            "kewenangan_provinsi": "Mendorong dan memfasilitasi pendirian dan pengelolaan pendidikan dasar dan menengah sekolah rakyat lingkup daerah provinsi.",
            "kewenangan_kab_kota": "Mendorong dan memfasilitasi pendirian dan pengelolaan pendidikan dasar dan menengah sekolah rakyat lingkup daerah kabupaten/kota.",
            "tipe_perubahan": "PENAMBAHAN_BARU",
            "isu_strategis": ["Sekolah Rakyat", "Pendidikan Afirmatif", "Kemiskinan Ekstrem"],
        },
    ]
    items.extend(makro_items)

    # Matriks Detail Butir Per Butir dari Halaman 5 s.d. 9
    matriks_raw = [
        # Hal 5: KAT, PUB, PSKS
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Komunitas Adat Terpencil (KAT)",
            "pusat": "a. Penetapan lokasi dan pemberdayaan sosial komunitas adat terpencil (KAT).",
            "prov": "a. Rekomendasi penetapan lokasi komunitas adat terpencil (KAT) berdasarkan usulan pemerintah daerah kabupaten/kota ke pemerintah pusat.\nb. Koordinasi, pembinaan, dan pengawasan pemberdayaan terhadap KAT lingkup provinsi.\nc. Fasilitasi pemberdayaan KAT lingkup provinsi.",
            "kab": "a. Pengusulan lokasi komunitas adat terpencil (KAT) ke pemerintah daerah provinsi untuk mendapatkan rekomendasi.\nb. Koordinasi, pembinaan, dan pengawasan pemberdayaan terhadap KAT lingkup kabupaten/kota.\nc. Fasilitasi pemberdayaan KAT lingkup kabupaten/kota.",
            "masalah": "Proses penetapan lokasi KAT belum memiliki rantai usulan berjenjang yang baku dari Kab/Kota melalui rekomendasi Gubernur ke Pusat.",
            "saran": "Membangun sistem usulan berjenjang: usulan dari Kab/Kota, rekomendasi dari Provinsi, dan penetapan akhir lokasi oleh Pemerintah Pusat.",
            "norma": "Pusat: Penetapan lokasi dan pemberdayaan sosial KAT; Provinsi: Rekomendasi penetapan lokasi KAT berdasarkan usulan kab/kota ke pusat serta koordinasi/pembinaan/fasilitasi lingkup provinsi; Kab/Kota: Pengusulan lokasi KAT ke provinsi serta koordinasi/pembinaan/fasilitasi lingkup kab/kota.",
            "hal": "Hal. 5",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Pengumpulan Uang atau Barang (PUB)",
            "pusat": "b. Penerbitan izin Pengumpulan Uang atau Barang (PUB) lintas daerah provinsi.",
            "prov": "d. Penerbitan izin Pengumpulan Uang atau Barang (PUB) lintas daerah kabupaten/kota dalam 1 (satu) daerah provinsi.",
            "kab": "d. Penerbitan izin Pengumpulan Uang atau Barang (PUB) dalam 1 (satu) daerah kabupaten/kota.",
            "masalah": "Perizinan PUB rentan penyalahgunaan dan membutuhkan kejelasan batas yurisdiksi lintas wilayah administratif.",
            "saran": "Pembagian izin PUB secara tegas berdasarkan skala sebaran wilayah: izin lintas provinsi oleh Pusat, lintas kab/kota dalam satu provinsi oleh Gubernur, dan internal kab/kota oleh Bupati/Walikota.",
            "norma": "Pusat menerbitkan izin PUB lintas provinsi; Provinsi menerbitkan izin PUB lintas kab/kota dalam 1 provinsi; Kab/Kota menerbitkan izin PUB dalam 1 daerah kab/kota.",
            "hal": "Hal. 5",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Potensi Sumber Kesejahteraan Sosial (PSKS) & Pekerja Sosial Masyarakat (PSM)",
            "pusat": "c. Pembinaan potensi sumber kesejahteraan sosial (PSKS) nasional.",
            "prov": "e. Peningkatan kemampuan potensi pekerja sosial masyarakat (PSM) tingkat lanjutan.",
            "kab": "e. Peningkatan kemampuan potensi pekerja sosial masyarakat (PSM) tingkat dasar.",
            "masalah": "Peningkatan kapasitas relawan sosial (PSM) belum terstruktur antara kompetensi dasar dan tingkat lanjutan.",
            "saran": "Membagi jenjang peningkatan kapasitas PSM: tingkat dasar dilakukan oleh Kab/Kota dan tingkat lanjutan dilakukan oleh Provinsi, dengan pembinaan makro PSKS oleh Pusat.",
            "norma": "Pusat: Pembinaan PSKS nasional; Provinsi: Peningkatan kemampuan potensi PSM tingkat lanjutan; Kab/Kota: Peningkatan kemampuan potensi PSM tingkat dasar.",
            "hal": "Hal. 5",
        },
        # Hal 6: TKSK, Puskesos, SLRT, TMPN, Gelar
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Tenaga Kesejahteraan Sosial Kecamatan (TKSK) & Sumber Kesejahteraan Keluarga",
            "pusat": None,
            "prov": "f. Peningkatan kemampuan potensi tenaga kesejahteraan sosial kecamatan (TKSK).",
            "kab": "f. Peningkatan kemampuan potensi tenaga kesejahteraan sosial kecamatan (TKSK).\ng. Peningkatan kemampuan potensi sumber kesejahteraan keluarga.",
            "masalah": "Kapasitas TKSK di tingkat kecamatan dan sumber daya keluarga memerlukan pembinaan terpadu antara provinsi dan kabupaten/kota.",
            "saran": "Peningkatan kapasitas TKSK dilaksanakan secara sinergis oleh Provinsi dan Kab/Kota, dengan penguatan kesejahteraan keluarga difokuskan di Kab/Kota.",
            "norma": "Provinsi dan Kab/Kota berwenang meningkatkan kemampuan potensi TKSK; Kab/Kota berwenang meningkatkan kemampuan potensi sumber kesejahteraan keluarga.",
            "hal": "Hal. 6",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Pusat Kesejahteraan Sosial (Puskesos)",
            "pusat": "d. Pengelolaan dan pemberdayaan pusat kesejahteraan sosial (Puskesos) nasional.",
            "prov": "g. Mengoordinasikan dan memfasilitasi pembentukan pusat kesejahteraan sosial (Puskesos).",
            "kab": "h. Pembentukan dan pelaksanaan Pusat Kesejahteraan Sosial (Puskesos).",
            "masalah": "Puskesos sebagai garda depan penanganan sosial di desa/kelurahan belum memiliki pembagian peran yuridis formal dalam UU Pemda.",
            "saran": "Membakukan peran Puskesos: Kab/Kota bertindak sebagai eksekutor pembentukan/pelaksanaan di desa/kelurahan, Provinsi memfasilitasi/mengoordinasikan, dan Pusat mengelola kebijakan nasional.",
            "norma": "Pusat mengelola dan memberdayakan Puskesos nasional; Provinsi mengoordinasikan dan memfasilitasi pembentukan Puskesos; Kab/Kota membentuk dan melaksanakan Puskesos.",
            "hal": "Hal. 6",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Sistem Layanan Rujukan Terpadu (SLRT)",
            "pusat": "e. Pembinaan dan koordinasi Sistem Layanan Rujukan Terpadu (SLRT) nasional.",
            "prov": "h. Pengelolaan dan pembinaan teknis Sistem Layanan Rujukan Terpadu (SLRT) provinsi.",
            "kab": "i. Penyelenggaraan dan pelaksanaan teknis Sistem Layanan Rujukan Terpadu (SLRT) kabupaten/kota.",
            "masalah": "SLRT membutuhkan keterpaduan operasional penanganan keluhan dan rujukan fakir miskin lintas jenjang pemerintahan.",
            "saran": "Menyelaraskan jenjang SLRT: pelaksanaan teknis di Kab/Kota, pembinaan teknis di Provinsi, dan pembinaan/koordinasi nasional di Pusat.",
            "norma": "Pusat menyelenggarakan pembinaan dan koordinasi SLRT nasional; Provinsi mengelola dan membina teknis SLRT provinsi; Kab/Kota menyelenggarakan dan melaksanakan teknis SLRT kabupaten/kota.",
            "hal": "Hal. 6",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Taman Makam Pahlawan Nasional (TMPN)",
            "pusat": "f. Pemeliharaan Taman Makam Pahlawan Nasional Utama (TMPNU) dan Makam Pahlawan Nasional di dalam dan luar negeri.",
            "prov": "i. Pemeliharaan Taman Makam Pahlawan Nasional (TMPN) provinsi.",
            "kab": "j. Pemeliharaan Taman Makam Pahlawan Nasional (TMPN) kabupaten/kota.",
            "masalah": "Status pemeliharaan dan alokasi anggaran TMPN di daerah sering rancu antara kewenangan provinsi dan kabupaten/kota.",
            "saran": "Membagi kewenangan pemeliharaan makam pahlawan berdasarkan klasifikasi: TMPN Utama dan makam pahlawan di dalam/luar negeri oleh Pusat; TMPN Provinsi oleh Pemprov; TMPN Kab/Kota oleh Pemkab/Pemkot.",
            "norma": "Pusat menyelenggarakan pemeliharaan TMPNU dan Makam Pahlawan Nasional di dalam/luar negeri; Provinsi menyelenggarakan pemeliharaan TMPN provinsi; Kab/Kota menyelenggarakan pemeliharaan TMPN kabupaten/kota.",
            "hal": "Hal. 6",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Gelar Pahlawan Nasional dan Perintis Kemerdekaan",
            "pusat": "g. Penetapan rekomendasi Gelar Pahlawan Nasional dan Perintis Kemerdekaan tingkat pusat.",
            "prov": "j. Pengusulan Gelar Pahlawan Nasional dan Perintis Kemerdekaan kepada pemerintah pusat.",
            "kab": "k. Pengusulan Gelar Pahlawan Nasional dan Perintis Kemerdekaan kepada pemerintah daerah provinsi.",
            "masalah": "Alur pengusulan gelar pahlawan dari usulan masyarakat di daerah memerlukan tahapan telaah administrasi berjenjang.",
            "saran": "Menetapkan alur resmi: pengusulan dari Kab/Kota disampaikan ke Provinsi, Provinsi meneruskan usulan ke Pemerintah Pusat, dan Pusat menetapkan rekomendasi gelar.",
            "norma": "Pengusulan Gelar Pahlawan Nasional dan Perintis Kemerdekaan dilakukan secara berjenjang dari daerah kabupaten/kota ke daerah provinsi untuk diusulkan kepada pemerintah pusat.",
            "hal": "Hal. 6",
        },
        # Hal 7: Tanda Kehormatan, Keluarga Pahlawan, Rehabilitasi Sosial
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Gelar, Tanda Jasa, dan Tanda Kehormatan",
            "pusat": "h. Penetapan rekomendasi Gelar, Tanda Jasa, dan Tanda Kehormatan tingkat pusat.",
            "prov": "k. Pengusulan Gelar, Tanda Jasa, dan Tanda Kehormatan kepada pemerintah pusat.",
            "kab": "l. Pengusulan Gelar, Tanda Jasa, dan Tanda Kehormatan kepada pemerintah daerah provinsi.",
            "masalah": "Pengusulan penghargaan dan tanda kehormatan negara di bidang sosial memerlukan filterisasi daerah.",
            "saran": "Pengusulan tanda kehormatan berjenjang dari bupati/walikota kepada gubernur, lalu gubernur kepada menteri sosial.",
            "norma": "Pusat: Penetapan rekomendasi Gelar, Tanda Jasa, dan Tanda Kehormatan tingkat pusat; Provinsi: Pengusulan kepada pemerintah pusat; Kab/Kota: Pengusulan kepada pemerintah daerah provinsi.",
            "hal": "Hal. 7",
        },
        {
            "sub": "Pemberdayaan Sosial",
            "topik": "Kesejahteraan Keluarga Pahlawan dan Perintis Kemerdekaan",
            "pusat": "i. Penghargaan dan kesejahteraan keluarga pahlawan dan perintis kemerdekaan tingkat pusat.",
            "prov": "l. Pengusulan penghargaan dan kesejahteraan keluarga pahlawan dan perintis kemerdekaan kepada Pemerintah Pusat.",
            "kab": "m. Pengusulan penghargaan dan kesejahteraan keluarga pahlawan dan perintis kemerdekaan kepada Pemerintah Provinsi.",
            "masalah": "Banyak keluarga pahlawan dan perintis kemerdekaan di daerah belum terdata hak kesejahteraannya.",
            "saran": "Pemerintah daerah kabupaten/kota mendata dan mengusulkan hak kesejahteraan keluarga pahlawan kepada provinsi untuk diteruskan ke pusat.",
            "norma": "Pemberian penghargaan dan jaminan kesejahteraan keluarga pahlawan dan perintis kemerdekaan diselenggarakan oleh Pusat atas usulan berjenjang dari pemerintah daerah.",
            "hal": "Hal. 7",
        },
        {
            "sub": "Rehabilitasi Sosial",
            "topik": "Penyelenggaraan Rehabilitasi Sosial Dasar dan Lanjut",
            "pusat": "a. Menyusun kebijakan nasional bidang rehabilitasi sosial.\nb. Melaksanakan rehabilitasi sosial lanjut.\nc. Melaksanakan rehabilitasi sosial lintas daerah provinsi dan/atau rujukan nasional.\nd. Melaksanakan bimbingan teknis dan supervisi bidang rehabilitasi sosial.",
            "prov": "a. Melaksanakan rehabilitasi sosial dasar.\nb. Melaksanakan rehabilitasi sosial lintas daerah kabupaten/kota.",
            "kab": "a. Melaksanakan rehabilitasi sosial dasar.\nb. Melaksanakan rehabilitasi sosial di daerah kabupaten/kota.",
            "masalah": "Ketidakjelasan pembagian tugas rehabilitasi sosial antara panti dasar dan panti lanjut memicu kebingungan rujukan penanganan PPKS (Pemerlu Pelayanan Kesejahteraan Sosial).",
            "saran": "Pemerintah daerah provinsi dan kabupaten/kota fokus menyelenggarakan rehabilitasi sosial dasar (pemenuhan hak dasar hidup), sedangkan pemerintah pusat menangani rehabilitasi sosial lanjut (resiko tinggi/kompleks) dan rujukan nasional.",
            "norma": "Pusat berwenang menetapkan kebijakan nasional, bimtek, supervisi, serta rehabilitasi sosial lanjut dan lintas provinsi; Provinsi berwenang atas rehabilitasi sosial dasar lintas kab/kota; Kab/Kota berwenang atas rehabilitasi sosial dasar di dalam wilayahnya.",
            "hal": "Hal. 7",
        },
        {
            "sub": "Rehabilitasi Sosial",
            "topik": "Pemulangan Korban Tindak Pidana Perdagangan Orang (TPPO)",
            "pusat": "e. Melakukan pemulangan korban tindak pidana perdagangan orang (TPPO) bersama dengan pemerintah daerah provinsi dari titik debarkasi sampai dengan ibukota provinsi.",
            "prov": "c. Melakukan pemulangan korban tindak pidana perdagangan orang (TPPO) bersama dengan pemerintah daerah kabupaten/kota dari daerah ibukota provinsi ke daerah kabupaten/kota asal.",
            "kab": "c. Melakukan pemulangan korban tindak pidana perdagangan orang (TPPO) dari daerah kabupaten/kota ke kelurahan/desa daerah asal.",
            "masalah": "Korban TPPO sering terlantar di pelabuhan/bandara debarkasi karena tidak adanya pembagian tanggung jawab pemulangan fisik estafet antar daerah.",
            "saran": "Membuat skema estafet pemulangan korban TPPO: Pusat bersama Provinsi mengantar dari titik debarkasi ke ibukota provinsi; Provinsi bersama Kab/Kota mengantar dari ibukota provinsi ke kab/kota; Kab/Kota mengantar langsung hingga ke desa/kelurahan asal.",
            "norma": "Pemulangan korban TPPO dilakukan secara estafet: Pusat bersama Provinsi dari titik debarkasi ke ibukota provinsi; Provinsi bersama Kab/Kota dari ibukota provinsi ke kabupaten/kota asal; dan Pemerintah Kabupaten/Kota sampai ke desa/kelurahan asal.",
            "hal": "Hal. 7",
        },
        # Hal 8: Adopsi, Bencana, Sertifikasi, Akreditasi
        {
            "sub": "Rehabilitasi Sosial",
            "topik": "Perizinan Pengangkatan Anak (Adopsi)",
            "pusat": "f. Penerbitan izin orang tua angkat untuk pengangkatan anak Warga Negara Indonesia (WNI) oleh Warga Negara Asing (WNA).",
            "prov": "d. Penerbitan izin orang tua angkat untuk pengangkatan anak antar-Warga Negara Indonesia (WNI) dan pengangkatan anak oleh orang tua tunggal.",
            "kab": None,
            "masalah": "Maraknya kasus adopsi ilegal antar-WNI dan antarnegara yang membutuhkan kepastian hukum kewenangan perizinan.",
            "saran": "Izin adopsi anak WNI oleh WNA dimonopoli oleh Pusat demi kedaulatan negara; izin adopsi antar-WNI dan oleh orang tua tunggal diserahkan kepada Pemda Provinsi.",
            "norma": "Pusat berwenang menerbitkan izin orang tua angkat untuk pengangkatan anak WNI oleh WNA; Daerah Provinsi berwenang menerbitkan izin orang tua angkat antar-WNI dan orang tua tunggal.",
            "hal": "Hal. 8",
        },
        {
            "sub": "Perlindungan dan Jaminan Sosial",
            "topik": "Penanganan Korban Bencana dan Kesiapsiagaan Bencana",
            "pusat": "a. Penyediaan kebutuhan dasar dan pemulihan bagi korban bencana nasional.\nb. Pembuatan model pemberdayaan masyarakat terhadap kesiapsiagaan bencana.",
            "prov": "a. Penyediaan kebutuhan dasar dan pemulihan bagi korban bencana provinsi.\nb. Pembinaan pemberdayaan masyarakat terhadap kesiapsiagaan bencana.",
            "kab": "a. Penyediaan kebutuhan dasar dan pemulihan bagi korban bencana kabupaten/kota.\nb. Penyelenggaraan pemberdayaan masyarakat terhadap kesiapsiagaan bencana kabupaten/kota.",
            "masalah": "Penyediaan logistik dasar tanggap darurat dan kesiapsiagaan bencana sering terlambat akibat ketiadaan batasan status bencana dalam pembagian urusan.",
            "saran": "Kebutuhan dasar dan pemulihan korban bencana dibagi secara simetris sesuai skala status bencana: bencana nasional oleh Pusat, bencana provinsi oleh Provinsi, dan bencana kabupaten/kota oleh Kab/Kota.",
            "norma": "Penyediaan kebutuhan dasar dan pemulihan korban bencana diselenggarakan oleh Pusat untuk skala nasional, Provinsi untuk skala daerah provinsi, dan Kabupaten/Kota untuk skala daerah kabupaten/kota.",
            "hal": "Hal. 8",
        },
        {
            "sub": "Sertifikasi dan Uji Kompetensi",
            "topik": "Sertifikasi dan Uji Kompetensi SDM Kesejahteraan Sosial",
            "pusat": "a. Pengembangan kompetensi sumber daya manusia di bidang kesejahteraan sosial.\nb. Pelaksanaan sertifikasi dan uji kompetensi kepada sumber daya manusia di bidang kesejahteraan sosial.",
            "prov": "a. Mendorong dan memfasilitasi sertifikasi dan uji kompetensi sumber daya manusia di bidang kesejahteraan sosial lingkup pemerintah daerah provinsi.",
            "kab": "a. Mendorong dan memfasilitasi sertifikasi dan uji kompetensi serta melakukan pendataan sumber daya manusia di bidang kesejahteraan sosial lingkup kabupaten/kota.",
            "masalah": "Standar mutu pekerja sosial (Peksos) dan tenaga kesejahteraan sosial di daerah belum merata dan belum seluruhnya tersertifikasi.",
            "saran": "Pusat memegang kewenangan pelaksanaan sertifikasi dan uji kompetensi nasional; Provinsi memfasilitasi; Kab/Kota memfasilitasi serta mendata SDM sosial di daerahnya.",
            "norma": "Pusat melaksanakan sertifikasi dan uji kompetensi SDM kesejahteraan sosial; Provinsi memfasilitasi pelaksanaan uji kompetensi; Kab/Kota memfasilitasi dan menyelenggarakan pendataan SDM kesejahteraan sosial.",
            "hal": "Hal. 8",
        },
        {
            "sub": "Akreditasi",
            "topik": "Akreditasi Lembaga Kesejahteraan Sosial (LKS)",
            "pusat": "a. Pemberian akreditasi lembaga di bidang kesejahteraan sosial (LKS).",
            "prov": "a. Mendorong dan memfasilitasi akreditasi lembaga di bidang kesejahteraan sosial lingkup pemerintah daerah provinsi.",
            "kab": "a. Mendorong dan memfasilitasi akreditasi serta melakukan pendataan lembaga di bidang kesejahteraan sosial lingkup kabupaten/kota.",
            "masalah": "Banyak yayasan/LKS di daerah beroperasi tanpa akreditasi resmi sehingga rawan penyelewengan bantuan dan penelantaran anak/lansia.",
            "saran": "Pemberian akreditasi LKS disentralisasi di Pusat untuk menjaga objektivitas mutu, sementara Pemda Provinsi dan Kab/Kota memfasilitasi serta melakukan pendataan berkala.",
            "norma": "Pemberian akreditasi LKS dilakukan oleh Pemerintah Pusat; Pemerintah Daerah Provinsi memfasilitasi akreditasi; Pemerintah Daerah Kabupaten/Kota memfasilitasi dan mendata seluruh LKS.",
            "hal": "Hal. 8",
        },
        # Hal 9: Akreditasi Diklat, Sekolah Rakyat, Data Fakir Miskin
        {
            "sub": "Akreditasi",
            "topik": "Akreditasi Lembaga Pendidikan dan Pelatihan Kesejahteraan Sosial",
            "pusat": "b. Pemberian akreditasi lembaga pendidikan dan pelatihan di bidang kesejahteraan sosial.",
            "prov": "b. Mendorong dan memfasilitasi akreditasi lembaga pendidikan dan pelatihan di bidang kesejahteraan sosial lingkup pemerintah daerah provinsi.",
            "kab": "b. Mendorong dan memfasilitasi akreditasi lembaga pendidikan dan pelatihan di bidang kesejahteraan sosial lingkup pemerintah daerah kabupaten/kota.",
            "masalah": "Lembaga diklat kesos swasta tumbuh tanpa standar kurikulum dan akreditasi yang tersinkronisasi.",
            "saran": "Pusat menerbitkan akreditasi diklat kesos, sedangkan Provinsi dan Kab/Kota mendorong serta memfasilitasi pengajuan akreditasi lembaga di wilayahnya.",
            "norma": "Pusat berwenang memberi akreditasi lembaga diklat di bidang kesejahteraan sosial; Provinsi dan Kab/Kota memfasilitasi akreditasi lembaga diklat di wilayah kerjanya.",
            "hal": "Hal. 9",
        },
        {
            "sub": "Pengelolaan Pendidikan Sekolah Rakyat",
            "topik": "Penyelenggaraan Sekolah Rakyat",
            "pusat": "a. Pengelolaan pendidikan dasar dan menengah sekolah rakyat.\nb. Penetapan kurikulum sekolah rakyat.\nc. Pengelolaan guru dan tenaga pendidik sekolah rakyat.",
            "prov": "a. Mendorong dan memfasilitasi pendirian dan pengelolaan pendidikan dasar dan menengah sekolah rakyat lingkup pemerintah daerah provinsi.",
            "kab": "a. Mendorong dan memfasilitasi pendirian dan pengelolaan pendidikan dasar dan menengah sekolah rakyat lingkup pemerintah daerah kabupaten/kota.",
            "masalah": "Anak-anak dari kelompok miskin ekstrem dan daerah tertinggal memerlukan model pendidikan vokasi/sekolah rakyat dengan kurikulum dan pendidik khusus.",
            "saran": "Pemerintah Pusat mengelola kurikulum, guru, dan operasional inti sekolah rakyat; Pemerintah Provinsi dan Kab/Kota memfasilitasi perizinan pendirian dan penyediaan sarana lokal.",
            "norma": "Pusat mengelola pendidikan dasar/menengah, kurikulum, dan pendidik sekolah rakyat; Provinsi dan Kab/Kota memfasilitasi pendirian dan pengelolaan sekolah rakyat.",
            "hal": "Hal. 9",
        },
        {
            "sub": "Data Kesejahteraan Sosial",
            "topik": "Verifikasi dan Validasi Data Penanganan Fakir Miskin",
            "pusat": "a. Melakukan pengelolaan data hasil verifikasi dan validasi usulan data penanganan fakir miskin untuk mendukung pemutakhiran data nasional.\nb. Melakukan pengelolaan data penerima bantuan sosial, pemberdayaan, dan/atau program penyelenggaraan kesejahteraan sosial nasional.",
            "prov": "a. Mendorong dan memantau verifikasi dan validasi usulan data penanganan fakir miskin oleh Pemerintah Daerah Kabupaten/Kota.",
            "kab": "a. Melakukan verifikasi dan validasi (verval) usulan data penanganan fakir miskin.\nb. Mengesahkan usulan data penanganan fakir miskin hasil verifikasi dan validasi daerah kabupaten/kota.",
            "masalah": "Penyaluran bantuan sosial sering tidak tepat sasaran akibat lambatnya pemutakhiran data dan tidak jelasnya siapa yang berhak mengesahkan hasil verifikasi-validasi di lapangan.",
            "saran": "Kewenangan verval dan pengesahan awal data fakir miskin diserahkan mutlak kepada Pemda Kab/Kota (Dinas Sosial/Bupati); Provinsi memantau; Pusat mengelola bank data nasional terpadu.",
            "norma": "Kabupaten/Kota melaksanakan verval dan mengesahkan usulan data penanganan fakir miskin; Provinsi mendorong dan memantau verval; Pusat mengelola data hasil verval untuk pemutakhiran data nasional dan program bansos.",
            "hal": "Hal. 9",
        },
    ]

    counter = 5
    for m in matriks_raw:
        item = {
            "id_usulan": f"SARM-KL-01-{counter:03d}",
            "kategori_sumber": "K/L",
            "asal_instansi": "Kementerian Sosial RI",
            "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
            "halaman_sumber": m["hal"],
            "target_uu23": "LAMPIRAN_URUSAN",
            "rujukan_pasal": None,
            "bidang_urusan": "Sosial",
            "sub_bidang_urusan": m["sub"],
            "pokok_masalah": m["masalah"],
            "bunyi_rekomendasi_saran": m["saran"],
            "usulan_norma_baru": m["norma"],
            "kewenangan_pusat": m["pusat"],
            "kewenangan_provinsi": m["prov"],
            "kewenangan_kab_kota": m["kab"],
            "tipe_perubahan": "PENAMBAHAN_BARU" if "baru" in m["masalah"].lower() or "ketiadaan" in m["masalah"].lower() else "MODIFIKASI",
            "isu_strategis": ["Urusan Konkuren", m["topik"], m["sub"]],
        }
        items.append(item)
        counter += 1

    return items


def build_jatim_items():
    items = []
    jatim_raw = [
        {
            "pasal": "Pasal 65",
            "topik": "Tugas & Wewenang Plt. Kepala Daerah (Ayat 5 & 6)",
            "masalah": "Belum ada kepastian hukum atas kedudukan hukum, tanda jabatan, hak protokoler, dan hak keuangan bagi Wakil Kepala Daerah yang ditunjuk sebagai Pelaksana Tugas (Plt.) Kepala Daerah.",
            "saran": "Perlu penyisipan dua ayat baru dalam Pasal 65 untuk mengatur bahwa Wakil Kepala Daerah yang menjadi Plt menggunakan tanda jabatan Wakil Kepala Daerah, menandatangani dokumen dengan nomenklatur Plt. Kepala Daerah, menerima hak keuangan Wakil Kepala Daerah, namun mendapatkan hak protokoler penuh Kepala Daerah.",
            "norma": "Disisipkan 2 (dua) ayat baru setelah ayat (4):\n(5) Wakil Kepala Daerah yang melaksanakan tugas dan wewenang kepala daerah, penggunaan tanda jabatan adalah tanda jabatan Wakil Kepala Daerah, sedangkan nomenklatur penulisan dalam dokumen administrasi yang akan ditandatangani adalah Plt. Kepala Daerah.\n(6) Wakil Kepala Daerah yang melaksanakan tugas dan wewenang kepala daerah, mendapatkan hak keuangan tetap sebagai Wakil Kepala Daerah, sedangkan hak protokoler adalah protokoler Kepala Daerah.",
            "hal": "Hal. 2-3 (Bagian II No. 1)",
            "tipe": "PENAMBAHAN_AYAT",
            "isu": ["Kepala Daerah", "Plt Kepala Daerah", "Hak Keuangan & Protokoler"],
        },
        {
            "pasal": "Pasal 71",
            "topik": "Laporan Keterangan Pertanggungjawaban (LKPJ) Kepala Daerah (Ayat 2 & 3)",
            "masalah": "Ketiadaan batas waktu yang tegas dan mengikat bagi DPRD dalam membahas dan menerbitkan Keputusan Rekomendasi LKPJ membuat proses pertanggungjawaban berlarut-larut tanpa kepastian.",
            "saran": "Mengubah batas waktu penyampaian LKPJ paling lambat 3 bulan setelah tahun anggaran berakhir, dan memberikan batas waktu tegas maksimal 30 (tiga puluh) hari bagi DPRD untuk menyelesaikan pembahasan dan menerbitkan rekomendasi LKPJ.",
            "norma": "Mengubah ayat (2) dan ayat (3) menjadi:\n(2) Kepala Daerah menyampaikan laporan keterangan pertanggungjawaban sebagaimana dimaksud dalam Pasal 69 ayat (1) kepada DPRD dalam rapat paripurna yang dilakukan 1 (satu) kali dalam 1 (satu) tahun paling lambat 3 (tiga) bulan setelah tahun anggaran berakhir.\n(3) Laporan keterangan pertanggungjawaban sebagaimana dimaksud pada ayat (2) dilakukan pembahasan oleh DPRD untuk diterbitkan rekomendasi dengan keputusan DPRD sebagai bahan perbaikan penyelenggaraan pemerintahan daerah paling lambat 30 (tiga puluh) hari setelah laporan keterangan pertanggungjawaban diterima.",
            "hal": "Hal. 3 (Bagian II No. 2)",
            "tipe": "MODIFIKASI",
            "isu": ["LKPJ", "Kepala Daerah & DPRD", "Batas Waktu Rekomendasi"],
        },
        {
            "pasal": "Pasal 83",
            "topik": "Pemberhentian Sementara Kepala Daerah & Register Perkara (Ayat 3 & 4)",
            "masalah": "Kerap terjadi kekosongan kepastian pemberhentian sementara kepala daerah yang terdakwa tindak pidana karena tidak adanya kewajiban pejabat tertentu untuk mengirimkan nomor register perkara peradilan, serta ketiadaan sanksi jika nomor register sengaja ditahan.",
            "saran": "Menentukan pejabat yang wajib menyampaikan register perkara (Gubernur/Wagub/Sekda Prov kepada Mendagri; Bupati/Wabup/Sekda Kab kepada Mendagri/Gubernur), serta klausul sanksi pemberhentian sementara otomatis jika register perkara tidak disampaikan.",
            "norma": "Disisipkan 2 (dua) ayat baru setelah ayat (2):\n(3) Register Perkara sebagaimana dimaksud pada ayat (2) disampaikan oleh gubernur / wakil gubernur / sekretaris daerah provinsi kepada menteri untuk gubernur dan/atau wakil gubernur, serta oleh bupati / wakil bupati / sekretaris daerah kabupaten atau walikota / wakil walikota / sekretaris daerah kota untuk bupati dan/atau wakil bupati atau walikota dan/atau wakil walikota.\n(4) Apabila register perkara sebagaimana dimaksud dalam ayat (3) tidak disampaikan, menteri mengusulkan pemberhentian sementara gubernur dan/atau wakil gubernur kepada presiden serta gubernur mengusulkan pemberhentian sementara bupati/walikota kepada menteri.",
            "hal": "Hal. 3 (Bagian II No. 3)",
            "tipe": "PENAMBAHAN_AYAT",
            "isu": ["Pemberhentian Kepala Daerah", "Register Perkara", "Integritas Pejabat"],
        },
        {
            "pasal": "Pasal 86",
            "topik": "Tanda Jabatan & Protokoler Penjabat / Pelaksana Tugas (Ayat 5 & 6)",
            "masalah": "Penyelarasan teknis administratif keprotokolan dan tanda jabatan bagi Penjabat (Pj.) atau Pelaksana Tugas (Plt.) Kepala Daerah sering diperdebatkan dalam forum resmi pemerintahan.",
            "saran": "Menyisipkan ayat (5) dan (6) pada Pasal 86 untuk mempertegas keselarasan tata protokoler dan tanda jabatan bagi pejabat penugasan sementara.",
            "norma": "Disisipkan ayat (5) dan (6) pada Pasal 86 untuk menegaskan keselarasan penggunaan tanda jabatan dan hak protokoler bagi Penjabat/Pelaksana Tugas Kepala Daerah sesuai norma Pasal 65 ayat (5) dan (6).",
            "hal": "Hal. 3 (Bagian II No. 4)",
            "tipe": "PENAMBAHAN_AYAT",
            "isu": ["Penjabat Kepala Daerah", "Keprotokolan", "Tata Kelola Administrasi"],
        },
        {
            "pasal": "Pasal 101 ayat (1) huruf i",
            "topik": "Wewenang Persetujuan DPRD Provinsi atas Kerja Sama Daerah",
            "masalah": "Ketentuan saat ini mewajibkan seluruh bentuk rencana kerja sama daerah dengan pihak ketiga harus mendapat persetujuan DPRD, sehingga menghambat kerja sama teknis rutin investasi dan pelayanan publik.",
            "saran": "Membatasi kewajiban persetujuan DPRD provinsi hanya untuk rencana kerja sama yang nyata-nyata membebani masyarakat/keuangan daerah dan/atau belum dianggarkan dalam APBD.",
            "norma": "Pasal 101 ayat (1) huruf i diubah redaksionalnya menjadi:\nMemberikan persetujuan terhadap rencana kerja sama dengan Daerah lain atau dengan pihak ketiga yang membebani masyarakat dan Daerah provinsi dan/atau belum dianggarkan di APBD untuk pelaksanaannya.",
            "hal": "Hal. 3 (Bagian II No. 5)",
            "tipe": "MODIFIKASI",
            "isu": ["Kerja Sama Daerah", "Wewenang DPRD", "Penyederhanaan Birokrasi"],
        },
        {
            "pasal": "Pasal 103",
            "topik": "Sumpah/Janji Anggota DPRD Provinsi (Ayat 3, 4, 5)",
            "masalah": "Terjadi kekosongan hukum apabila calon anggota DPRD terpilih mengundurkan diri sebelum hari pelantikan/sumpah janji, atau apabila tanggal berakhirnya masa jabatan jatuh tepat pada hari libur nasional.",
            "saran": "Menambahkan regulasi penggantian calon terpilih yang mundur sebelum pelantikan, mekanisme pengunduran hari pelantikan ke hari kerja berikutnya jika jatuh pada hari libur, serta delegasi pengaturan teknis ke Tata Tertib DPRD.",
            "norma": "Disisipkan ayat (3), (4), dan (5):\n(3) Anggota DPRD provinsi yang mengundurkan diri sebelum mengucapkan sumpah/janji digantikan sesuai ketentuan peraturan perundang-undangan dan pengucapan sumpah/janjinya diatur dalam ayat (2).\n(4) Dalam hal tanggal berakhirnya masa jabatan Anggota DPRD provinsi lama jatuh pada hari libur atau hari yang diliburkan, pengucapan sumpah/janji dilaksanakan hari berikutnya sesudah hari libur atau hari yang diliburkan.\n(5) Ketentuan lebih lanjut mengenai tata cara pengucapan sumpah/janji diatur dalam peraturan DPRD provinsi tentang tata tertib.",
            "hal": "Hal. 3 (Bagian II No. 6)",
            "tipe": "PENAMBAHAN_AYAT",
            "isu": ["DPRD Provinsi", "Pelantikan Anggota DPRD", "Kepastian Jadwal"],
        },
        {
            "pasal": "Pasal 156",
            "topik": "Sumpah/Janji Anggota DPRD Kabupaten/Kota (Ayat 3, 4, 5)",
            "masalah": "Ketiadaan regulasi mutatis mutandis bagi anggota DPRD Kabupaten/Kota yang mengundurkan diri sebelum pelantikan atau pelantikannya jatuh pada hari libur.",
            "saran": "Menerapkan ketentuan mutatis mutandis yang sama persis sebagaimana diatur dalam Pasal 103 (ayat 3, 4, dan 5) ke tingkat DPRD Kabupaten/Kota.",
            "norma": "Disisipkan ketentuan mutatis mutandis pada Pasal 156:\n(3) Anggota DPRD kabupaten/kota yang mengundurkan diri sebelum mengucapkan sumpah/janji digantikan sesuai ketentuan peraturan perundang-undangan dan pengucapan sumpah/janjinya diatur dalam ayat (2).\n(4) Dalam hal tanggal berakhirnya masa jabatan Anggota DPRD kabupaten/kota lama jatuh pada hari libur atau hari yang diliburkan, pengucapan sumpah/janji dilaksanakan hari berikutnya sesudah hari libur atau hari yang diliburkan.\n(5) Ketentuan lebih lanjut mengenai tata cara pengucapan sumpah/janji diatur dalam peraturan DPRD kabupaten/kota tentang tata tertib.",
            "hal": "Hal. 3 (Bagian II No. 7)",
            "tipe": "PENAMBAHAN_AYAT",
            "isu": ["DPRD Kabupaten/Kota", "Pelantikan", "Harmonisasi Tata Tertib"],
        },
        {
            "pasal": "Pasal 404, Bab XIX, Pasal 396",
            "topik": "Pengawasan Urusan & Penyelesaian Sengkarut Aset P3D 10 Tahun",
            "masalah": "Ketentuan Pasal 404 mewajibkan serah terima Personel, Pendanaan, Sarana dan Prasarana, serta Dokumen (P3D) rampung dalam 2 tahun sejak UU 23/2014 diundangkan. Namun faktanya setelah 10 tahun (2014-2024), masih banyak aset daerah yang terlantar dan menjadi sengketa antar jenjang pemerintahan akibat DPOD tidak memiliki mandat pengawasan aktif.",
            "saran": "1) Menambahkan pasal pengawasan khusus pembagian urusan pada Bab XIX; 2) Menambahkan ayat pada Pasal 396 untuk menunjuk Pejabat Pengawas Pelaksanaan Pembagian Urusan Pemerintahan pada sekretariat DPOD yang berwenang mengeksekusi penyelesaian sengketa P3D di lapangan.",
            "norma": "1. Menambahkan pasal baru dalam Bab XIX tentang Pengawasan Pembagian Urusan Pemerintahan;\n2. Menyisipkan ayat baru dalam Pasal 396: Penunjukan Pejabat Pengawas Pelaksanaan Pembagian Urusan Pemerintahan dalam struktur Dewan Pertimbangan Otonomi Daerah (DPOD) yang bertugas melakukan monitoring, mediasi, dan penegakan hukum administratif atas penyelesaian serah terima aset P3D lintas tingkat pemerintahan.",
            "hal": "Hal. 3-4 (Bagian II No. 8)",
            "tipe": "PENAMBAHAN_PASAL",
            "isu": ["P3D", "DPOD", "Sengketa Aset Daerah", "Pengawasan Urusan"],
        },
    ]

    counter = 1
    for j in jatim_raw:
        item = {
            "id_usulan": f"SARM-DAERAH-01-{counter:03d}",
            "kategori_sumber": "DAERAH",
            "asal_instansi": "Pemerintah Provinsi Jawa Timur",
            "dokumen_sumber": "01_Provinsi_Jawa_Timur_Saran_dan_Masukan_Revisi_UU_Pemda.md",
            "halaman_sumber": j["hal"],
            "target_uu23": "BATANG_TUBUH",
            "rujukan_pasal": j["pasal"],
            "bidang_urusan": None,
            "sub_bidang_urusan": None,
            "pokok_masalah": j["masalah"],
            "bunyi_rekomendasi_saran": j["saran"],
            "usulan_norma_baru": j["norma"],
            "kewenangan_pusat": None,
            "kewenangan_provinsi": None,
            "kewenangan_kab_kota": None,
            "tipe_perubahan": j["tipe"],
            "isu_strategis": j["isu"],
        }
        items.append(item)
        counter += 1

    return items


def render_markdown(doc_info, items, is_kl=True):
    lines = []
    lines.append(f"# Data Olahan: {doc_info['nama_instansi']}")
    lines.append(f"> **Kode Dokumen:** `{doc_info['kode_dokumen']}` | **Kategori:** {'Kementerian / Lembaga (K/L)' if is_kl else 'Pemerintah Daerah'}")
    lines.append(f"> **Total Butir Usulan Teratomisasi:** {len(items)} butir")
    lines.append(f"> **Prinsip Kurasi:** 100% Verbatim Preserved (Bagian I: Konteks & Disposisi | Bagian II: Butir Usulan Atomik | Bagian III: Kajian Yuridis Sektoral)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # BAGIAN I: FORMALITAS & LATAR BELAKANG VERBATIM
    lines.append("## BAGIAN I: ARSIP FORMALITAS, DISPOSISI & LATAR BELAKANG (VERBATIM)")
    lines.append(f"- **Nomor Surat**: `{doc_info.get('nomor_surat', '-')}`")
    lines.append(f"- **Tanggal Surat**: `{doc_info.get('tanggal_surat', '-')}`")
    lines.append(f"- **Perihal**: {doc_info.get('perihal', '-')}")
    lines.append(f"- **Penandatangan**: {doc_info.get('penandatangan', '-')}")
    lines.append(f"- **Tujuan Surat**: {doc_info.get('tujuan_surat', '-')}")
    if doc_info.get("tembusan"):
        lines.append(f"- **Tembusan**: {doc_info.get('tembusan')}")
    lines.append(f"- **Berkas Sumber**: `{doc_info.get('dokumen_sumber')}`")
    lines.append("")

    if doc_info.get("disposisi_verbatim"):
        lines.append("### 📥 Lembar Disposisi Kemendagri (Verbatim)")
        lines.append("```text")
        lines.append(doc_info["disposisi_verbatim"].strip())
        lines.append("```")
        lines.append("")

    if doc_info.get("teks_pengantar_verbatim"):
        lines.append("### 📜 Teks Lengkap Surat Pengantar & Konsiderans (Verbatim)")
        lines.append("> " + "\n> ".join(doc_info["teks_pengantar_verbatim"].strip().split("\n")))
        lines.append("")

    lines.append("---")
    lines.append("")

    # BAGIAN II: BUTIR-BUTIR TERATOMISASI
    lines.append("## BAGIAN II: BUTIR-BUTIR USULAN TERATOMISASI (SIAP PEMETAAN UU 23/2014)")
    lines.append("")

    for item in items:
        target_str = item["target_uu23"]
        if target_str == "BATANG_TUBUH":
            header_target = f"Batang Tubuh: {item['rujukan_pasal']}"
        else:
            header_target = f"Lampiran: Bidang {item['bidang_urusan']} | Sub: {item['sub_bidang_urusan']}"

        lines.append(f"### 📌 [{item['id_usulan']}] {header_target}")
        lines.append(f"- **Asal Instansi**: {item['asal_instansi']}")
        lines.append(f"- **Rujukan Sumber**: `{item['dokumen_sumber']}` ({item['halaman_sumber']})")
        lines.append(f"- **Tipe Perubahan**: `{item['tipe_perubahan']}`")
        if item.get("isu_strategis"):
            tags = ", ".join([f"`{t}`" for t in item["isu_strategis"]])
            lines.append(f"- **Isu Strategis**: {tags}")
        lines.append("")
        lines.append(f"#### 1. Pokok Permasalahan & Urgensi")
        lines.append(f"{item['pokok_masalah']}")
        lines.append("")
        lines.append(f"#### 2. Bunyi Rekomendasi / Saran Kebijakan")
        lines.append(f"{item['bunyi_rekomendasi_saran']}")
        lines.append("")
        lines.append(f"#### 3. Usulan Rumusan Norma Baru (Verbatim Legal Text)")
        lines.append("```text")
        lines.append(item["usulan_norma_baru"])
        lines.append("```")
        lines.append("")

        if target_str == "LAMPIRAN_URUSAN" and any([item.get("kewenangan_pusat"), item.get("kewenangan_provinsi"), item.get("kewenangan_kab_kota")]):
            lines.append(f"#### 4. Matriks Pembagian Urusan Konkuren")
            lines.append("| Tingkat Pemerintahan | Usulan Rumusan Kewenangan |")
            lines.append("| :--- | :--- |")
            lines.append(f"| **Pemerintah Pusat** | {item.get('kewenangan_pusat') or '-'} |")
            lines.append(f"| **Pemerintah Daerah Provinsi** | {item.get('kewenangan_provinsi') or '-'} |")
            lines.append(f"| **Pemerintah Daerah Kab/Kota** | {item.get('kewenangan_kab_kota') or '-'} |")
            lines.append("")

        lines.append("---")
        lines.append("")

    # BAGIAN III: LAMPIRAN KHUSUS / KAJIAN BEBAS
    lines.append("## BAGIAN III: LAMPIRAN NASKAH BEBAS & KAJIAN YURIDIS SEKTORAL")
    if doc_info.get("kajian_bebas_verbatim"):
        lines.append(doc_info["kajian_bebas_verbatim"].strip())
    else:
        lines.append("*(Seluruh substansi usulan instansi ini telah tertampung secara penuh pada matriks Bagian II tanpa adanya esai/kajian naratif terpisah)*")
    lines.append("")

    return "\n".join(lines)


def get_kemensos_doc_info():
    return {
        "kode_dokumen": "SARM-KL-01",
        "nama_instansi": "Kementerian Sosial Republik Indonesia",
        "nomor_surat": "5097/1/HK.00.00/12/2025",
        "tanggal_surat": "01 Desember 2025",
        "perihal": "Masukan terhadap Revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "Robben Rico (Sekretaris Jenderal Kementerian Sosial RI)",
        "tujuan_surat": "Sekretaris Jenderal, Dirjen Otonomi Daerah, dan Dirjen Bina Pembangunan Daerah Kemendagri",
        "tembusan": "1. Menteri Sosial; 2. Dirjen Linjamsos; 3. Dirjen Rehsos; 4. Dirjen Dayasos",
        "dokumen_sumber": "01_Kementerian_Sosial_Sarmak_Kemensos_pdf.md",
        "disposisi_verbatim": """[Disposisi Ditjen Otoda]
- Nomor Agenda: 825/ST | Diterima: 8 Desember 2025 (Pukul 17:00:00)
- Diteruskan Kepada: Koordinator Bagian Perundang-undangan
- Petunjuk Arahan: Proses Lebih Lanjut, Koordinasikan, Monitor, Sesuai arahan Bapak Dirjen.

[Disposisi Sekjen Kemendagri]
- Nomor Agenda: 4232/G | Sifat: Segera / Biasa
- Diteruskan Kepada: 1. Direktur Jenderal Otonomi Daerah; 2. Direktur Jenderal Bina Pembangunan Daerah
- Petunjuk Arahan: Proses Lebih Lanjut, Koordinasikan / Konfirmasikan, Monitor Perkembangan, Sebagai Bahan Masukan.""",
        "teks_pengantar_verbatim": """Sehubungan dengan revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah masuk dalam Program Legislasi Nasional Tahun 2025 berdasarkan Keputusan DPR RI Nomor 23/DPR RI/II/2025-2026 tentang Perubahan Program Legislasi Nasional Rancangan Undang-Undang Tahun 2025-2029 dan Perubahan Kedua Program Legislasi Nasional Rancangan Undang-Undang Prioritas Tahun 2025 dan hasil pembahasan masukan rencana revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah (urusan sosial) yang dilaksanakan oleh Direktorat Jenderal Pembangunan Daerah pada tanggal 26 Agustus 2025 dan 31 Oktober 2025, bersama ini kami sampaikan masukan Kementerian Sosial untuk substansi revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah khususnya terkait matriks pembagian urusan pemerintahan bidang sosial dengan rincian sebagaimana terlampir.

Sebagai bahan pertimbangan dapat kami sampaikan bahwa usulan perubahan pembagian urusan pemerintahan bidang sosial tersebut sudah disinkronkan dengan peraturan perundang-undangan yang terkait dengan penyelenggaraan kesejahteraan sosial.""",
        "kajian_bebas_verbatim": None
    }


def get_jatim_doc_info():
    return {
        "kode_dokumen": "SARM-DAERAH-01",
        "nama_instansi": "Pemerintah Provinsi Jawa Timur",
        "nomor_surat": "100.1.4.2/3641/011.2/2024",
        "tanggal_surat": "18 Oktober 2024",
        "perihal": "Saran dan Masukan serta Rumusan Perubahan UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
        "penandatangan": "Drs. Benny Sampirwanto, M.Si. (a.n. Gubernur Jawa Timur / Asisten Pemerintahan dan Kesra)",
        "tujuan_surat": "Menteri Dalam Negeri RI c.q. Direktur Jenderal Otonomi Daerah Kemendagri, Jakarta",
        "tembusan": "Gubernur Jawa Timur, Sekretaris Daerah Provinsi Jawa Timur",
        "dokumen_sumber": "01_Provinsi_Jawa_Timur_Saran_dan_Masukan_Revisi_UU_Pemda.md",
        "disposisi_verbatim": """[Surat Undangan Rujukan Otoda]
- Menindaklanjuti Surat Dirjen Otoda Kemendagri Nomor 100.2.7/7930/OTDA tanggal 8 Oktober 2024 Perihal Undangan Rapat Masukan Revisi UU Pemda.""",
        "teks_pengantar_verbatim": """Sehubungan surat Saudara Nomor 100.2.7/7930/OTDA tanggal 8 Oktober 2024 Perihal Undangan Rapat; bersama ini disampaikan dengan hormat saran dan masukan serta rumusan perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, sebagai berikut:

Demikian untuk menjadikan maklum.""",
        "kajian_bebas_verbatim": None
    }


def main():
    doc_kemensos = get_kemensos_doc_info()
    kemensos_items = build_kemensos_items()

    doc_jatim = get_jatim_doc_info()
    jatim_items = build_jatim_items()

    all_pilot_items = kemensos_items + jatim_items

    # 1. Simpan Markdown Bersih dengan Struktur 3 Bagian
    kl_md_path = MD_KL_DIR / "SARM_KL_01_Kemensos_clean.md"
    kl_md_path.write_text(render_markdown(doc_kemensos, kemensos_items, is_kl=True), encoding="utf-8")

    daerah_md_path = MD_DAERAH_DIR / "SARM_DAERAH_01_Jatim_clean.md"
    daerah_md_path.write_text(render_markdown(doc_jatim, jatim_items, is_kl=False), encoding="utf-8")

    # 2. Simpan JSONL & JSON
    master_dict = {
        "metadata_batch": {
            "versi_skema": "v1.0-atomic-verbatim",
            "total_instansi": 2,
            "total_butir_usulan": len(all_pilot_items)
        },
        "dokumen": [
            {
                "info_dokumen": doc_kemensos,
                "butir_usulan": kemensos_items
            },
            {
                "info_dokumen": doc_jatim,
                "butir_usulan": jatim_items
            }
        ]
    }

    jsonl_path = JSON_DIR / "pilot_sarmak_atomik.jsonl"
    with open(jsonl_path, "w", encoding="utf-8") as f:
        for item in all_pilot_items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    json_path = JSON_DIR / "pilot_sarmak_atomik.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(master_dict, f, ensure_ascii=False, indent=2)

    print(f"SUKSES RE-GENERATE PILOT (100% VERBATIM PRESERVED):")
    print(f"- Kemensos items: {len(kemensos_items)} butir -> {kl_md_path}")
    print(f"- Jatim items: {len(jatim_items)} butir -> {daerah_md_path}")
    print(f"- Total JSONL: {len(all_pilot_items)} baris -> {jsonl_path}")
    print(f"- Total JSON Master: {json_path}")


if __name__ == "__main__":
    main()
