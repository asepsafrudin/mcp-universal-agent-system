import os
import shutil
import docx

def replace_text_in_paragraph(paragraph, replacements):
    text = paragraph.text
    has_change = False
    for k, v in replacements.items():
        if k in text:
            text = text.replace(k, v)
            has_change = True
    
    if has_change:
        # If paragraph has runs, set first run to new text and clear others
        if paragraph.runs:
            paragraph.runs[0].text = text
            for r in paragraph.runs[1:]:
                r.text = ""
        else:
            paragraph.text = text

def replace_text_in_cell(cell, replacements):
    for p in cell.paragraphs:
        replace_text_in_paragraph(p, replacements)

def main():
    template_path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/master ND Laporan Rapat.docx"
    output_wsl_path = "/home/aseps/MCP/storage/reports/ND_Telaahan_Staf_SEB_Kementan_Kemendagri_2026.docx"
    output_win_path = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/ND Telaahan Staf SEB Kementan-Kemendagri 2026.docx"

    print("Loading master template:", template_path)
    doc = docx.Document(template_path)

    replacements = {
        "{{Nomor SUPD / Pejabat Terkait}}": "I (Bidang Pertanian dan Pangan)",
        "{{tanggal_laporan}}": "24 September 2026",
        "{{judul_kegiatan_rapat}}": "Pembahasan dan Telaahan Yuridis Rancangan Surat Edaran Bersama Menteri Pertanian dan Menteri Dalam Negeri tentang Pengelolaan Sarana dan Prasarana serta Ketenagaan Penyuluhan Pertanian dalam rangka Swasembada Pangan Berkelanjutan",
        
        # Paragraf Pembuka
        "{{instansi_pengundang}}": "Kementerian Pertanian Republik Indonesia",
        "{{nomor_surat_undangan}}": "B-140.2/TU.020/A/09/2026",
        "{{tanggal_surat_undangan}}": "18 September 2026",
        "{{hal_surat_undangan}}": "Pembahasan Final Rancangan Surat Edaran Bersama Mentan dan Mendagri",

        # Pelaksanaan
        "{{hari_tanggal}}": "Kamis, 24 September 2026",
        "{{waktu_pelaksanaan}}": "09.00",
        "{{tempat_pelaksanaan_luring_atau_daring_zoom}}": "Ruang Rapat Ditjen Bina Pembangunan Daerah Kemendagri / Hybrid Meeting",
        "{{daftar_peserta_rapat}}": "perwakilan Ditjen Bina Pembangunan Daerah (Sekretariat Ditjen cq. Bagian Perundang-undangan dan Dit. SUPD I), Badan Penyuluhan dan Pengembangan SDM Pertanian (BPPSDMP) Kementan, Biro Hukum Kementan, serta Biro Hukum Kemendagri",

        # Pokok Pemaparan
        "{{pemrakarsa_narasumber}}": "Kementerian Pertanian bersama Tim Pembahas Bersama",
        "{{judul_materi_paparan}}": "Rancangan Akhir Surat Edaran Bersama Mentan dan Mendagri tentang Pengelolaan Sarpras dan Ketenagaan Penyuluhan Pertanian Menuju Swasembada Pangan",

        "{{sub_judul_paparan_1}}": "Latar Belakang dan Urgensi Penerbitan SEB",
        "{{poin_penjelasan_materi_1a}}": "Percepatan swasembada pangan nasional sebagai program prioritas Asta Cita Presiden 2026 menuntut kesiapan kelembagaan Balai Penyuluhan Pertanian (BPP) di tingkat kecamatan",
        "{{poin_penjelasan_materi_1b}}": "Perlunya pedoman administratif bersama antara Kementan dan Kemendagri guna memastikan sinkronisasi komitmen pembinaan teknis pertanian dengan tata kelola pemerintahan dan anggaran daerah",

        "{{sub_judul_paparan_2}}": "Tugas dan Tanggung Jawab Pemerintah Provinsi",
        "{{poin_penjelasan_materi_2a}}": "Gubernur melakukan pembinaan, pendampingan, monitoring, dan evaluasi pengelolaan BPP serta ketenagaan penyuluhan pertanian di kabupaten/kota",
        "{{poin_penjelasan_materi_2b}}": "Gubernur mengoordinasikan pemanfaatan sarana dan prasarana penunjang serta redistribusi tenaga penyuluh lintas daerah kabupaten/kota",
        "{{poin_penjelasan_materi_2c}}": "Gubernur menyampaikan laporan hasil pembinaan dan evaluasi secara berkala kepada Menteri Pertanian (cq. BPPSDMP) dan Menteri Dalam Negeri (cq. Ditjen Bina Pembangunan Daerah)",

        "{{sub_judul_paparan_3}}": "Tugas dan Tanggung Jawab Pemerintah Kabupaten/Kota",
        "{{poin_penjelasan_materi_3a}}": "Bupati/Wali Kota menetapkan dan memperkuat kelembagaan BPP di setiap kecamatan sebagai unit pelaksana teknis fungsional di bawah Dinas Pertanian Kabupaten/Kota",
        "{{poin_penjelasan_materi_3b}}": "Penyediaan sarana dan prasarana kerja penunjang penyuluhan (lahan percontohan, kantor BPP, perlengkapan IT, videotron, drone seeder, dan operasional lapangan)",
        "{{poin_penjelasan_materi_3c}}": "Mengembalikan fungsi BPP yang selama ini dialihfungsikan menjadi peruntukan lain untuk mendukung penuh aktivitas penyuluhan",
        "{{poin_penjelasan_materi_3d}}": "Melakukan penataan, redistribusi, dan penilaian kinerja ASN Penyuluh Pertanian (PNS dan PPPK) secara berkala",

        "{{sub_judul_paparan_4}}": "Ketentuan Pelaporan dan Pembiayaan",
        "{{poin_penjelasan_materi_4a}}": "Pemerintah Provinsi dan Kabupaten/Kota menyampaikan laporan pelaksanaan pengelolaan sarpras dan ketenagaan penyuluhan secara berkala setiap 6 (enam) bulan",
        "{{poin_penjelasan_materi_4b}}": "Pendanaan bersumber dari APBN, APBD Provinsi, APBD Kabupaten/Kota, dan/atau sumber lain yang sah dan tidak mengikat sesuai ketentuan peraturan perundang-undangan",
        "{{poin_penjelasan_materi_4c}}": "Kementerian Pertanian memfasilitasi norma standar pedoman teknis (NSPK) dan penguatan kapasitas substansi pertanian",
        "{{poin_penjelasan_materi_4d}}": "Kementerian Dalam Negeri melakukan pembinaan umum terhadap tata kelola kelembagaan, kepatuhan perencanaan daerah, dan penganggaran APBD",

        # Tanggapan & Dukungan Kebijakan
        "{{poin_dukungan_kebijakan_1}}": "Ditjen Bina Pembangunan Daerah mendukung penuh penerbitan SEB ini sebagai instrumen sinergi pembinaan teknis pertanian dengan pembinaan umum pemerintahan daerah dalam mewujudkan target Swasembada Pangan Berkelanjutan",
        "{{poin_dukungan_kebijakan_2}}": "Penegasan posisi kelembagaan BPP di tingkat kecamatan berada di bawah wewenang Pemerintah Kabupaten/Kota telah sepenuhnya sejalan dengan Lampiran Pembagian Urusan Konkuren UU No. 23 Tahun 2014 dan PP No. 18 Tahun 2016 jo. PP No. 72 Tahun 2019",
        "{{poin_dukungan_kebijakan_3}}": "Mekanisme pelaporan berjenjang melalui Gubernur sebagai Wakil Pemerintah Pusat (GWPP) kepada Menteri Dalam Negeri cq. Ditjen Bina Pembangunan Daerah dan Menteri Pertanian telah memenuhi kaidah PP No. 33 Tahun 2018",

        # Tabel Isu & Rekomendasi
        "{{isu_strategis_1}}": "Kewajiban Pengadaan Sarpras Berteknologi Tinggi (videotron, drone, laptop seluruh penyuluh, tenaga keamanan) berisiko memicu unfunded mandate dan membebani APBD Kabupaten/Kota berkapasitas fiskal rendah.",
        "{{rekomendasi_mitigasi_1}}": "Menyempurnakan rumusan Diktum KEDUA Angka 2 huruf a dengan menambahkan klausul pengendali: '...dilaksanakan secara bertahap dengan memperhatikan kemampuan keuangan daerah dan/atau memanfaatkan dukungan Transfer ke Daerah (TKD) seperti DAK Fisik/Non-Fisik' guna menjaga kepatuhan UU No. 1 Tahun 2022 (HKPD) dan PP No. 12 Tahun 2019.",

        "{{isu_strategis_2}}": "Instruksi mutlak pengembalian aset BPP yang telah dialihfungsikan tanpa mekanisme transisi berpotensi mengganggu pelayanan publik esensial yang sudah berjalan di daerah.",
        "{{rekomendasi_mitigasi_2}}": "Menyempurnakan Diktum KEDUA Angka 2 huruf b dengan menambahkan frasa: '...dilakukan melalui inventarisasi dan penataan kembali sesuai ketentuan pengelolaan Barang Milik Daerah (PP No. 27/2014 jo. PP No. 28/2020) tanpa mengganggu stabilitas pelayanan publik yang ada.'",

        "{{isu_strategis_3}}": "Kewenangan Penilaian Kinerja ASN Penyuluh Pertanian oleh instansi vertikal (BPPSDMP Kementan) rawan mendegradasi kewenangan Kepala Daerah selaku Pejabat Pembina Kepegawaian (PPK).",
        "{{rekomendasi_mitigasi_3}}": "Menegaskan batasan norma bahwa penilaian BPPSDMP Kementan berfokus pada rekomendasi teknis kompetensi fungsional penyuluh, sedangkan penetapan Sasaran Kinerja Pegawai (SKP) dan pembinaan karir ASN tetap menjadi wewenang Kepala Daerah selaku PPK sesuai amanat UU No. 20 Tahun 2023 tentang ASN.",

        "{{isu_strategis_4}}": "Bentuk Hukum Surat Edaran Bersama (Beleidsregel) tidak boleh memuat sanksi atau membatasi hak hukum kelembagaan daerah.",
        "{{rekomendasi_mitigasi_4}}": "Memastikan draf tetap mempertahankan fungsi pengawasan dan evaluasi pembinaan (Binwas) kolaboratif tanpa memuat klausul sanksi administratif sepihak kepada pemerintah daerah.",

        "{{isu_strategis_5}}": "Beban Operasional Lapangan (BOP) dan Penataan Tenaga Honorer/THL-TBPP di BPP Kecamatan.",
        "{{rekomendasi_mitigasi_5}}": "Mendorong Kementan bersama Kemenkeu untuk memformulasikan Bantuan Operasional Penyuluhan melalui DAK Non-Fisik, serta memprioritaskan THL-TBPP dalam formasi PPPK daerah sesuai peta kebutuhan analisis jabatan dan beban kerja.",

        "{{isu_strategis_6}}": "Sistem Pelaporan dan Integrasi Data Ketenagaan & Sarpras BPP antar K/L dan Daerah.",
        "{{rekomendasi_mitigasi_6}}": "Mengintegrasikan pelaporan berkala BPP kecamatan ke dalam modul Sistem Informasi Pembangunan Daerah (SIPD-RI) modul e-Walidata Pangan guna mencegah fragmentasi aplikasi dan duplikasi pelaporan oleh dinas daerah.",

        # Posisi Strategis
        "{{butir_posisi_strategis_1}}": "Mengawal penyempurnaan klausul yuridis fiskal dan pengelolaan aset BMD pada pembahasan akhir bersama Biro Hukum Kementan dan Biro Hukum Kemendagri sebelum dokumen diteken kedua Menteri",
        "{{butir_posisi_strategis_2}}": "Mengintegrasikan pembinaan pelaporan Gubernur sebagai Wakil Pemerintah Pusat (GWPP) dalam instrumen evaluasi kinerja pembangunan daerah di Ditjen Bina Pembangunan Daerah",
        "{{butir_posisi_strategis_3}}": "Menyiapkan Surat Edaran Tindak Lanjut dari Ditjen Bina Pembangunan Daerah kepada Gubernur dan Bupati/Wali Kota se-Indonesia guna memberikan panduan praktis penganggaran APBD dan penataan BPP pasca terbitnya SEB"
    }

    # Replace in Paragraphs
    for p in doc.paragraphs:
        replace_text_in_paragraph(p, replacements)

    # Replace in Tables
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                replace_text_in_cell(cell, replacements)

    # Save to storage/reports
    doc.save(output_wsl_path)
    print("Saved to WSL:", output_wsl_path)

    # Copy to Windows OneDrive folder for user direct access
    try:
        shutil.copyfile(output_wsl_path, output_win_path)
        print("Successfully copied to Windows OneDrive:", output_win_path)
    except Exception as e:
        print("Failed copying to Windows path:", e)

if __name__ == "__main__":
    main()
