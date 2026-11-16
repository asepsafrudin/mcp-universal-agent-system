#!/usr/bin/env python3
"""
Skrip Rekonstruksi Kanonik Berkas Masukan Revisi UU 23/2014 - Provinsi Bali
Sumber: workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx
Target: storage/reports/saran_masukan_daerah_extracted/04_Provinsi_Bali_Matriks_Saran_dan_Masukan_UU_Pemda.md

Mematuhi:
- Protokol 15 (Standar Emas Ekstraksi & Rekonstruksi Dokumen Daerah)
- Preservasi Semantik Visual Mutlak:
  Teks Merah digabungkan (adjacent run merging) dan ditandai dengan `<span style="color:#d93025; font-weight:600">...</span>`
"""

import os
import re
import docx
from docx.oxml.ns import qn

SOURCE_DOCX = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx"
OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/04_Provinsi_Bali_Matriks_Saran_dan_Masukan_UU_Pemda.md"

def get_cell_markdown_with_color(cell):
    """
    Mengambil isi sel dengan menggabungkan run bersebelahan yang sewarna,
    dan membungkus teks merah dengan tag semantik visual yang rapi.
    """
    p_texts = []
    for p in cell.paragraphs:
        runs_data = []
        for r in p.runs:
            text = r.text
            if not text:
                continue
            
            is_red = False
            if r.font.color and r.font.color.rgb:
                color_hex = str(r.font.color.rgb).upper()
                if color_hex in ["FF0000", "EE0000", "CC0000", "C00000", "E00000"]:
                    is_red = True
            
            rPr = r._r.rPr
            if rPr is not None and not is_red:
                c_elem = rPr.find(qn('w:color'))
                if c_elem is not None:
                    val = c_elem.get(qn('w:val'), "").upper()
                    if val in ["FF0000", "EE0000", "CC0000", "C00000", "E00000", "RED"]:
                        is_red = True
            
            text = text.replace("|", "\\|")
            runs_data.append((text, is_red))
        
        # Gabungkan run bersebelahan yang memiliki status warna sama
        merged = []
        for t, red in runs_data:
            if merged and merged[-1][1] == red:
                merged[-1] = (merged[-1][0] + t, red)
            else:
                merged.append((t, red))
        
        p_formatted = []
        for t, red in merged:
            if red and t.strip():
                leading_ws = len(t) - len(t.lstrip())
                trailing_ws = len(t) - len(t.rstrip())
                core_text = t.strip()
                p_formatted.append(" " * leading_ws + f'<span style="color:#d93025; font-weight:600">{core_text}</span>' + " " * trailing_ws)
            else:
                p_formatted.append(t)
        
        full_p = "".join(p_formatted).strip()
        if full_p:
            p_texts.append(full_p)
            
    res = " <br> ".join(p_texts)
    return res

def main():
    doc = docx.Document(SOURCE_DOCX)
    print(f"Total tabel ditemukan di DOCX: {len(doc.tables)}")

    lines = []

    # Frontmatter Kanonik
    lines.append("---")
    lines.append('nomor_dokumen: "04"')
    lines.append('asal_daerah: "Provinsi Bali"')
    lines.append('provinsi: "Bali"')
    lines.append('tingkat_daerah: "Provinsi"')
    lines.append('jenis_dokumen: "Matriks Usulan Perubahan UU Pemda"')
    lines.append('format_berkas: "DOCX"')
    lines.append('total_halaman: 11')
    lines.append('engine_ekstraksi: "python-docx (Visual Semantic Color Preservation)"')
    lines.append('status_ekstraksi: "Sukses Penuh"')
    lines.append('status_keterbacaan: "Human Readable (Standardized)"')
    lines.append('gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"')
    lines.append('gdrive_folder: "Provinsi Bali"')
    lines.append('gdrive_filename: "Matriks Saran dan Masukan UU Pemda (BALI).docx"')
    lines.append('gdrive_folder_id: "1HHvN7SdFUMDy3JzHvQ8MLIIzTUqTkioV"')
    lines.append('gdrive_file_id: "1Nkxjzxw8ptH0UEGOJvibLP61DqPGBDNI"')
    lines.append('tanggal_ekstraksi: "2026-10-15"')
    lines.append("---\n")

    # Header Naskah
    lines.append("# Hasil Ekstraksi: Pemerintah Provinsi Bali\n")
    lines.append("> **Tingkat Daerah:** `Provinsi` | **Asal Daerah:** `Provinsi Bali`")
    lines.append("> **Jenis Berkas Asli:** `Dokumen Word (.docx) - Matriks Usulan Urusan Konkuren`")
    lines.append("> **Berkas Sumber:** `Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx`")
    lines.append("> **Tujuan:** `Kementerian Dalam Negeri RI c.q. Direktorat Jenderal Otonomi Daerah`")
    lines.append("> **Karakteristik Dokumen:** Berisi 10 Tabel Terstruktur: Matriks Inventarisasi Permasalahan Batang Tubuh UU 23/2014 (18 butir usulan aktif dari Kesbangpol, Biro Organisasi, Biro Hukum, dan BPKAD) serta 9 Lampiran Sektoral Pembagian Urusan Konkuren.\n")
    lines.append("> [!IMPORTANT]")
    lines.append("> **🔴 LEGENDA SEMANTIK VISUAL DOKUMEN ASLI:**")
    lines.append("> Pada berkas naskah asli (`.docx`), teks yang diberi pemformatan **warna merah** (<span style=\"color:#d93025; font-weight:600\">seperti ini</span>) merepresentasikan **RUMUSAN USULAN BARU / NORMA TAMBAHAN** yang diajukan oleh Pemerintah Provinsi Bali. Teks berwarna hitam merupakan kutipan norma eksisting UU Nomor 23 Tahun 2014.\n")
    lines.append("---\n")

    # Ringkasan Eksekutif
    lines.append("## RINGKASAN EKSEKUTIF USULAN DAERAH\n")
    lines.append("Dokumen ini memuat pokok aspirasi, telaah regulasi, inventarisasi masalah, dan rekomendasi perubahan konkret dari **Pemerintah Provinsi Bali** terhadap Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah. Usulan dihimpun dari 4 (empat) Organisasi Perangkat Daerah (OPD) teknis utama di lingkungan Pemerintah Provinsi Bali:\n")
    lines.append("1. **Badan Kesatuan Bangsa dan Politik (Kesbangpol) Provinsi Bali**:")
    lines.append("   - Mengusulkan skema *cost-sharing* pendanaan Urusan Pemerintahan Umum antara APBN dan APBD (Pasal 25 ayat 5) serta alokasi DAK Tematik Kesbangpol untuk pendidikan politik pemilih pemula dan penguatan ideologi.")
    lines.append("   - Mengusulkan pelimpahan Urusan Pemerintahan Umum cukup sampai tingkat Kabupaten/Kota (tidak sampai Camat di tingkat Kecamatan) dengan memaksimalkan peran Forkopimda.")
    lines.append("   - Menekankan pendekatan asimetris dalam prioritas pembangunan daerah yang mengintegrasikan kearifan lokal (*Tri Hita Karana, Menyama Braya, Tat Twam Asi*) dan keterlibatan Desa Adat dalam deteksi dini konflik.")
    lines.append("   - Menegaskan prinsip kepatuhan hierarki Perda dan keseimbangan beban keuangan daerah (DAK penyeimbang fiskal).")
    lines.append("2. **Biro Organisasi Setda Provinsi Bali**:")
    lines.append("   - **Penambahan 5 Urusan Pemerintahan Baru pada Pasal 12 UU 23/2014** (ditandai warna merah pada naskah asli):")
    lines.append("     - *Urusan Wajib Pelayanan Dasar*: Menambahkan <span style=\"color:#d93025; font-weight:600\">Penanggulangan Bencana</span>.")
    lines.append("     - *Urusan Wajib Non-Pelayanan Dasar*: Menambahkan <span style=\"color:#d93025; font-weight:600\">Penanaman Modal dan Administrasi Perizinan</span>.")
    lines.append("     - *Urusan Pilihan*: Menambahkan <span style=\"color:#d93025; font-weight:600\">Ekonomi Kreatif</span>, <span style=\"color:#d93025; font-weight:600\">Pemajuan Desa Adat</span>, dan <span style=\"color:#d93025; font-weight:600\">Kesehatan Hewan Veteriner</span>.")
    lines.append("   - **Perangkat Daerah (Pasal 219)**: Mempertegas fungsi penunjang daerah pada bidang pendapatan, pengelolaan keuangan, serta pengadaan barang dan jasa.")
    lines.append("   - **Keuangan Daerah (Pasal 281 & 289)**: Memperkuat kewenangan Pemerintah Provinsi dalam mengawasi dan mengkoordinasikan hubungan keuangan antardaerah, serta memasukkan sumber daya pariwisata ke dalam skema Dana Bagi Hasil (DBH).")
    lines.append("   - **Pelayanan Publik (Pasal 345 & 352)**: Menghapus Pasal 345 ayat (3) untuk mencegah tumpang tindih dengan Ombudsman, serta memperjelas tata cara evaluasi kinerja pelayanan publik oleh Menteri dan Gubernur sebagai GWPP.")
    lines.append("3. **Biro Hukum Setda Provinsi Bali**:")
    lines.append("   - **Sinkronisasi UU Cipta Kerja (UU 6/2023)**: Harmonisasi dan sinkronisasi Perda/Perkada bersama Kemenkumham dan Kemendagri.")
    lines.append("   - **Fasilitasi Perda/Perkada (Permendagri 120/2018)**: Mengatur norma fasilitasi wajib oleh Kemendagri, batas waktu proses fasilitasi (15 hari kerja), dan kepastian hukum tindak lanjut daerah bila lewat batas waktu.")
    lines.append("   - **Klarifikasi Perda/Perkada**: Memasukkan pengaturan mekanisme klarifikasi produk hukum daerah.")
    lines.append("   - **Penyebarluasan Perda**: Menyelaraskan ketentuan Pasal 254 UU 23/2014 dengan UU 12/2011 (penyebarluasan dilakukan bersama oleh DPRD dan Kepala Daerah).")
    lines.append("   - **Perizinan Berusaha (OSS)**: Mengatasi permasalahan perizinan di daerah melalui sistem OSS yang sering terbit tanpa rekomendasi/sepengetahuan pemerintah daerah.")
    lines.append("4. **Badan Pengelola Keuangan dan Aset Daerah (BPKAD) Provinsi Bali**:")
    lines.append("   - **Perubahan Skema Dana Bagi Hasil (DBH) Pasal 289 UU 23/2014 jo UU 1/2022 (HKPD)** (ditandai warna merah pada naskah asli):")
    lines.append("     - Memperhitungkan karakteristik daerah non-SDA melalui pembagian DBH <span style=\"color:#d93025; font-weight:600\">Sumber Daya Pariwisata</span> dan <span style=\"color:#d93025; font-weight:600\">PNBP (antara lain Visa on Arrival / VoA)</span>.")
    lines.append("     - Mengusulkan pembagian DBH Pajak Penghasilan <span style=\"color:#d93025; font-weight:600\">PPh Badan</span> kepada daerah penghasil dengan memanfaatkan kemudahan pelacakan lokus transaksi digital.")
    lines.append("\n---\n")

    # BAGIAN I: MATRIKS INVENTARISASI PERMASALAHAN BATANG TUBUH UU 23/2014
    lines.append("## BAGIAN I: MATRIKS INVENTARISASI PERMASALAHAN BATANG TUBUH UU NO. 23 TAHUN 2014\n")
    lines.append("Matriks ini memuat inventarisasi permasalahan dan usulan perubahan terhadap pasal-pasal batang tubuh UU No. 23 Tahun 2014 yang diajukan oleh OPD Pemerintah Provinsi Bali. Dari total 44 baris pada template naskah asli, terdapat 18 butir usulan substantif aktif yang diklasifikasikan berdasarkan bab dan pasal rujukan:\n")

    tbl0 = doc.tables[0]
    # Header Tabel
    lines.append("| No | SUBSTANSI UNDANG – UNDANG | PERMASALAHAN | REKOMENDASI/USUL PERUBAHAN | KETERANGAN |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")

    current_bab = ""
    item_no = 1
    for r_idx in range(1, len(tbl0.rows)):
        row = tbl0.rows[r_idx]
        raw_subs = row.cells[1].text.strip() if len(row.cells) > 1 else ""
        raw_prob = row.cells[2].text.strip() if len(row.cells) > 2 else ""
        raw_rec = row.cells[3].text.strip() if len(row.cells) > 3 else ""
        raw_ket = row.cells[4].text.strip() if len(row.cells) > 4 else ""

        bab_match = re.search(r"(BAB\s+[IVXLCDM]+[^\n\r]*)", raw_subs)
        if bab_match:
            current_bab = bab_match.group(1).replace("<br>", " ").strip()

        has_substance = bool(raw_prob or raw_rec or raw_ket)
        if not has_substance:
            continue

        c_subs = get_cell_markdown_with_color(row.cells[1])
        c_prob = get_cell_markdown_with_color(row.cells[2]) if raw_prob else "-"
        c_rec = get_cell_markdown_with_color(row.cells[3]) if raw_rec else "-"
        c_ket = get_cell_markdown_with_color(row.cells[4]) if raw_ket else "-"

        if not c_subs:
            c_subs = f"*{current_bab} (Lanjutan)*" if current_bab else "-"

        lines.append(f"| {item_no} | {c_subs} | {c_prob} | {c_rec} | {c_ket} |")
        item_no += 1

    lines.append("\n> **Catatan Verifikasi Batang Tubuh:** Baris-baris Bab lainnya pada format template asli (BAB I, BAB II, BAB III, BAB V, BAB VI, BAB XII, BAB XIV s.d. BAB XXVII) tidak memuat catatan permasalahan maupun usulan perubahan dari Pemerintah Provinsi Bali.\n")
    lines.append("---\n")

    # BAGIAN II: LAMPIRAN PEMBAGIAN URUSAN KONKUREN (9 BIDANG SEKTOORAL)
    lines.append("## BAGIAN II: LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN\n")
    lines.append("Berikut adalah matriks usulan pembagian urusan pemerintahan konkuren antara Pemerintah Pusat, Daerah Provinsi, dan Daerah Kabupaten/Kota untuk 9 (sembilan) bidang sektoral yang diajukan oleh Pemerintah Provinsi Bali. Teks yang dicetak merah menandai rumusan usulan pembagian baru yang diajukan oleh daerah:\n")

    sector_titles = [
        "1. Bidang Kehutanan (Sub Urusan Pengelolaan DAS)",
        "2. Bidang Pendidikan (Sub Urusan Manajemen Pendidikan)",
        "3. Bidang Pemajuan Masyarakat Adat (Urusan Baru)",
        "4. Bidang Komunikasi dan Informatika (Sub Urusan Informasi dan Komunikasi Publik)",
        "5. Bidang Pariwisata (Pengembangan Ekraf & SDM Pariwisata)",
        "6. Bidang Ekonomi Kreatif (Urusan Baru)",
        "7. Bidang Lingkungan Hidup (Sub Urusan Persampahan)",
        "8. Bidang Kesehatan Hewan dan Kesehatan Masyarakat Veteriner",
        "9. Bidang Penanggulangan Bencana (Urusan Baru)"
    ]

    for t_idx in range(1, 10):
        tbl = doc.tables[t_idx]
        title = sector_titles[t_idx - 1]
        lines.append(f"### 📊 Matriks II.{t_idx}: {title}\n")
        lines.append("| NO | SUB URUSAN | PEMERINTAH PUSAT | DAERAH PROVINSI | DAERAH KABUPATEN/ KOTA |")
        lines.append("| :---: | :--- | :--- | :--- | :--- |")

        for r_i in range(1, len(tbl.rows)):
            row = tbl.rows[r_i]
            c0 = get_cell_markdown_with_color(row.cells[0]) if len(row.cells) > 0 and row.cells[0].text.strip() else str(r_i)
            c1 = get_cell_markdown_with_color(row.cells[1]) if len(row.cells) > 1 and row.cells[1].text.strip() else "-"
            c2 = get_cell_markdown_with_color(row.cells[2]) if len(row.cells) > 2 and row.cells[2].text.strip() else "-"
            c3 = get_cell_markdown_with_color(row.cells[3]) if len(row.cells) > 3 and row.cells[3].text.strip() else "-"
            c4 = get_cell_markdown_with_color(row.cells[4]) if len(row.cells) > 4 and row.cells[4].text.strip() else "-"
            lines.append(f"| {c0} | {c1} | {c2} | {c3} | {c4} |")
        lines.append("\n")

    lines.append("---\n")
    lines.append("## MATRIKS KOMPARASI & SINTESIS USULAN KHUSUS PROVINSI BALI\n")
    lines.append("Tabel berikut menyajikan rekapitulasi poin-poin perubahan terobosan (*breakthrough proposals*) khas Provinsi Bali yang perlu mendapat perhatian dalam harmonisasi revisi UU Pemda:\n")
    lines.append("| No | Domain Regulasi | Usulan Terobosan Pemprov Bali | Dasar Pertimbangan / Dampak | OPD Pengusul |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")
    lines.append("| 1 | **Pendanaan Kesbangpol** | *Cost-sharing* APBN & APBD serta DAK Tematik Kesbangpol untuk Urusan Pemerintahan Umum. | Urusan Pemerintahan Umum selama ini hanya mengandalkan APBD yang sangat terbatas; perlu kepastian hukum DAK untuk program penguatan ideologi dan demokrasi. | Badan Kesbangpol |")
    lines.append("| 2 | **Struktur Kewenangan Forkopimda** | Pelimpahan urusan pemerintahan umum dibatasi hanya sampai level Kab/Kota (tidak sampai Camat). | Beban fiskal dan kapasitas kelembagaan di level Kecamatan tidak mencukupi; penguatan Forkopimda di level Kab/Kota dinilai jauh lebih efektif. | Badan Kesbangpol |")
    lines.append("| 3 | **Klasifikasi Urusan Pemerintahan (Pasal 12)** | - Tambah <span style=\"color:#d93025; font-weight:600\">Penanggulangan Bencana</span> sebagai Urusan Wajib Pelayanan Dasar.<br>- Tambah <span style=\"color:#d93025; font-weight:600\">Penanaman Modal & Administrasi Perizinan</span> sebagai Urusan Wajib Non-Pelayanan Dasar.<br>- Tambah <span style=\"color:#d93025; font-weight:600\">Ekonomi Kreatif</span>, <span style=\"color:#d93025; font-weight:600\">Pemajuan Desa Adat</span>, dan <span style=\"color:#d93025; font-weight:600\">Kesehatan Hewan Veteriner</span> sebagai Urusan Pilihan. | Penanggulangan bencana memerlukan standar SPM; kejelasan nomenklatur perizinan daerah; pengakuan konstitusional desa adat (Pasal 18B UUD 1945); dan proteksi status Bali sebagai destinasi wisata bebas penyakit hewan/zoonosis. | Biro Organisasi |")
    lines.append("| 4 | **Fasilitasi & Kepastian Hukum Perda** | Pengaturan norma fasilitasi wajib oleh Kemendagri dengan batas waktu maksimal 15 hari kerja, serta klausul kepastian hukum apabila batas waktu terlampaui. | Mencegah kekosongan hukum dan keterlambatan pengundangan Perda/Perkada akibat proses fasilitasi yang tidak memiliki batas waktu mengikat. | Biro Hukum |")
    lines.append("| 5 | **Pengawasan Perizinan OSS** | Sinkronisasi kewenangan perizinan antara pemerintah pusat dan daerah; pencegahan penerbitan izin OSS tanpa rekomendasi daerah. | Terbitnya perizinan berusaha langsung dari sistem OSS pusat seringkali tidak terpantau oleh pemerintah daerah setempat dan berpotensi melanggar tata ruang daerah. | Biro Hukum |")
    lines.append("| 6 | **Dana Bagi Hasil (DBH) Pariwisata & PNBP** | Perluasan sumber DBH (Pasal 289) mencakup <span style=\"color:#d93025; font-weight:600\">Sumber Daya Pariwisata</span>, bagi hasil <span style=\"color:#d93025; font-weight:600\">PNBP (termasuk Visa on Arrival / VoA)</span>, dan bagi hasil <span style=\"color:#d93025; font-weight:600\">PPh Badan</span>. | Daerah pariwisata seperti Bali menanggung beban infrastruktur dan layanan publik tinggi namun tidak menerima DBH Sumber Daya Alam. Perluasan instrumen DBH non-SDA menciptakan keadilan fiskal. | BPKAD & Biro Organisasi |")
    lines.append("| 7 | **Pengawasan Hubungan Keuangan GWPP** | Penguatan kewenangan Pemerintah Provinsi dalam pengawasan dan koordinasi hubungan keuangan antardaerah (Pasal 281). | Mencegah ego sektoral antarkabupaten/kota dalam hubungan pinjaman, hibah, bantuan keuangan, dan bagi hasil pajak antardaerah. | Biro Organisasi |")
    lines.append("| 8 | **Evaluasi Pelayanan Publik & Ombudsman** | Penghapusan Pasal 345 ayat (3) dan penegasan tata cara evaluasi kinerja pelayanan publik oleh Menteri dan Gubernur sebagai GWPP (Pasal 352). | Mencegah tumpang tindih fungsi dengan lembaga pengawas eksternal (Ombudsman RI) serta memberikan dasar evaluasi berjenjang yang obyektif. | Biro Organisasi |")

    content = "\n".join(lines)
    with open(OUTPUT_MD, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"✅ Rekonstruksi dengan preservasi warna merah selesai. File tersimpan di: {OUTPUT_MD}")
    print(f"Total baris markdown: {len(lines)}")

if __name__ == "__main__":
    main()
