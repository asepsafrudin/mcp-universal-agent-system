#!/usr/bin/env python3
"""
scripts/reconstruct_kalbar_05.py
--------------------------------
Rekonstruksi Kanonik Berkas Masukan Revisi UU 23/2014 - Pemerintah Provinsi Kalimantan Barat (Dokumen 05)
Sumber: workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf
Target: storage/reports/saran_masukan_daerah_extracted/05_Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan.md

Mematuhi:
- Protokol 15 (Standar Emas Ekstraksi & Rekonstruksi Dokumen Daerah)
- Skill daerah-revision-extractor (Rigid Grid Boundary Isolation, Zero Hallucination, Schema Agility, Cross-Boundary Stitching)
"""

import os
import sys
import re
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
import fitz

SOURCE_PDF = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf"
OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/05_Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan.md"

def clean_cell_text(text: str) -> str:
    """Membersihkan footer BSrE dan merapikan baris baru untuk tabel Markdown."""
    if not text:
        return ""
    lines = text.split("\n")
    cleaned = []
    for l in lines:
        l_str = l.strip()
        if not l_str:
            continue
        # Filter footer BSrE
        if "Dokumen ini telah ditandatangani secara elektronik" in l_str or "Badan Siber dan Sandi Negara" in l_str:
            continue
        if "Balai Besar Sertifikasi Elektronik" in l_str:
            continue
        cleaned.append(l_str)
    
    # Gabungkan dengan <br> untuk markdown table cell
    res = " <br> ".join(cleaned)
    res = res.replace("|", "\\|")
    return res.strip()

def main():
    doc = fitz.open(SOURCE_PDF)
    print(f"Total halaman PDF: {len(doc)}")

    lines = []

    # Frontmatter Kanonik
    lines.append("---")
    lines.append('nomor_dokumen: "05"')
    lines.append('asal_daerah: "Provinsi Kalimantan Barat"')
    lines.append('provinsi: "Kalimantan Barat"')
    lines.append('tingkat_daerah: "Provinsi"')
    lines.append('jenis_dokumen: "Surat Sekretaris Daerah & Usulan Kebijakan"')
    lines.append('format_berkas: "PDF"')
    lines.append('total_halaman: 34')
    lines.append('engine_ekstraksi: "PyMuPDF (Canonical Stitching Engine)"')
    lines.append('status_ekstraksi: "Sukses Penuh"')
    lines.append('status_keterbacaan: "Human Readable (Standardized)"')
    lines.append('gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"')
    lines.append('gdrive_folder: "Prov Kalimantan Barat"')
    lines.append('gdrive_filename: "Bagi 20250519112757SURAT SEKDA TTG SARAN DAN MASUKAN UU 23 TAHUN 2014.pdf"')
    lines.append('gdrive_folder_id: "1dWeo0sIckVL_S_Y_LDz9crbCGGvqmT7I"')
    lines.append('gdrive_file_id: "1dZ4yr6xQxLedl6N1HaaUo8Ebb68hisvC"')
    lines.append('tanggal_ekstraksi: "2026-10-15"')
    lines.append("---\n")

    # Header Naskah
    lines.append("# Hasil Ekstraksi: Pemerintah Provinsi Kalimantan Barat\n")
    lines.append("> **Tingkat Daerah:** `Provinsi` | **Asal Daerah:** `Provinsi Kalimantan Barat`")
    lines.append("> **Jenis Berkas Asli:** `Surat Dinas Resmi Sekretaris Daerah & Lampiran Matriks Lengkap (34 Halaman Fisik)`")
    lines.append("> **Nomor Surat:** `100.2.1/180/RO-PEM` | **Tanggal Surat:** `Pontianak, 19 Mei 2025`")
    lines.append("> **Perihal:** `Penyampaian Saran dan Masukan Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah`")
    lines.append("> **Penandatangan:** `a.n. Gubernur Kalimantan Barat, Sekretaris Daerah: dr. Harisson, M.Kes (Pembina Utama Madya, NIP. 19660808 199509 1 001)`")
    lines.append("> **Sertifikasi Keaslian:** `Tertandatangani secara elektronik (BSrE BSSN)`")
    lines.append("> **Tujuan:** `Yth. Menteri Dalam Negeri RI u.p. Direktur Jenderal Otonomi Daerah di Jakarta`")
    lines.append("> **Rujukan Permohonan:** `Surat Dirjen Otda Kemendagri No. 100.2.1.1/2576/OTDA tanggal 24 April 2025`")
    lines.append("> **Berkas Sumber:** `Prov_Kalimantan_Barat__Bagi_20250519112757SURAT_SEKDA_TTG_SARAN_DAN_MASUKAN_UU_23_TAHUN_2014.pdf`\n")
    lines.append("---\n")

    # Ringkasan Eksekutif
    lines.append("## RINGKASAN EKSEKUTIF USULAN DAERAH\n")
    lines.append("Dokumen ini memuat aspirasi resmi, telaah kritis regulasi, dan usulan konkret perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah yang disampaikan oleh **Pemerintah Provinsi Kalimantan Barat**. Berkas setebal 34 halaman ini terdiri dari 3 (tiga) pilar naskah utama:\n")
    lines.append("1. **Surat Pengantar Sekretaris Daerah (Halaman 1–2)**: Surat resmi berkop Garuda dari Sekretaris Daerah dr. Harisson, M.Kes kepada Mendagri c.q. Dirjen Otda menyampaikan komitmen Pemprov Kalbar dalam mendukung revisi UU Pemda.")
    lines.append("2. **Matriks Permasalahan Batang Tubuh UU 23/2014 (Halaman 3–10)**: Telaah terhadap 12 isu krusial batang tubuh, antara lain kekaburan batas kewenangan konkuren (Pasal 9), kerancuan dekonsentrasi urusan absolut (Pasal 10), pelanggaran asas *delegatus non potest delegare* pelimpahan kewenangan ke Camat (Pasal 25), unifikasi urusan pertanahan dan penataan ruang daerah bersama BPN, penyesuaian Putusan MK atas pembatalan Perda (Pasal 251), pendanaan penuh APBN bagi peran GWPP (Pasal 279), perlindungan hukum bagi ASN yang berinovasi (Bab XXI), serta perlindungan ASN dari kriminalisasi APH (Bab XX).")
    lines.append("3. **Matriks Pembagian Urusan Konkuren (Halaman 11–13)**: Usulan pembagian kewenangan terperinci pada 2 bidang urusan:")
    lines.append("   - *Bidang Perumahan dan Kawasan Permukiman*: Sub urusan Perumahan MBR, Kawasan Permukiman tanpa pembatasan luasan sepihak, pencegahan kawasan kumuh, dan penataan batas kewenangan PSU agar tidak tumpang tindih antara Provinsi dan Kabupaten/Kota.")
    lines.append("   - *Bidang Pertanahan*: 9 sub urusan operasional (Izin Lokasi, Pengadaan Tanah, Sengketa Tanah Garapan, Ganti Kerugian, GTRA/Redistribusi Tanah, Hak Ulayat Masyarakat Adat, Tanah Kosong, Izin Membuka Tanah, dan Penataan Penggunaan Tanah).")
    lines.append("4. **Matriks Evaluasi Penyelenggaraan Urusan Lingkungan Hidup & Kehutanan (Halaman 14–34)**: Telaah mendalam berbasis data lapangan dan regulasi atas 14 isu strategis Kalbar: pengelolaan sampah TPA regional dan pembatasan plastik, laboratorium lingkungan hidup, target emisi GRK (SK Gubernur 1215/2020), penataan dokumen lingkungan (PermenLHK 4/2021), sistem pengawasan SIRAJAWALI, proporsi bagi hasil sanksi administratif ke daerah, resolusi konflik kawasan hutan dan perizinan PBPH (43 unit), pengendalian kebakaran hutan dan lahan gambut (Perda 1/2022), rehabilitasi DAS Kapuas lintas kab/kota, perhutanan sosial, serta penguatan 17 UPT Kesatuan Pengelolaan Hutan (KPH).\n")
    lines.append("---\n")

    # BAGIAN I: SURAT PENGANTAR SEKRETARIS DAERAH
    lines.append("## BAGIAN I: SURAT PENGANTAR SEKRETARIS DAERAH (HALAMAN 1–2)\n")
    lines.append("```text")
    lines.append("                            PROVINSI KALIMANTAN BARAT")
    lines.append("                               SEKRETARIAT DAERAH")
    lines.append("                     Jalan Jenderal Ahmad Yani Pontianak, Kalimantan Barat 78124")
    lines.append("                        Telepon (0561) 736541 Faksimile (0561) 730062")
    lines.append("                                   Laman: www.kalbarprov.go.id")
    lines.append("")
    lines.append("                                                    Pontianak, 19 Mei 2025")
    lines.append("Nomor    : 100.2.1/180/RO-PEM                       Kepada:")
    lines.append("Sifat    : Segera                                   Yth. Menteri Dalam Negeri RI")
    lines.append("Lampiran : 1 (satu) berkas                               u.p. Direktur Jenderal Otonomi Daerah")
    lines.append("Hal      : Penyampaian Saran dan Masukan                 di -")
    lines.append("           Perubahan Undang-Undang Nomor 23                    J A K A R T A")
    lines.append("           Tahun 2014 tentang Pemerintahan Daerah")
    lines.append("")
    lines.append("Menindaklanjuti Surat Direktur Jenderal Otonomi Daerah Nomor 100.2.1.1/2576/OTDA tanggal")
    lines.append("24 April 2025 hal Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan")
    lines.append("Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, maka bersama ini dengan")
    lines.append("hormat disampaikan matriks saran dan masukan Perubahan Undang-Undang Nomor 23 Tahun 2014")
    lines.append("tentang Pemerintahan Daerah sebagaimana terlampir.")
    lines.append("")
    lines.append("Demikian disampaikan, atas kerjasamanya diucapkan terima kasih.")
    lines.append("")
    lines.append("                                            a.n. Gubernur Kalimantan Barat")
    lines.append("                                                 Sekretaris Daerah,")
    lines.append("                                                        ${ttd}")
    lines.append("                                                      Harisson")
    lines.append("                                                 dr. HARISSON, M.Kes")
    lines.append("                                                Pembina Utama Madya")
    lines.append("                                              NIP. 19660808 199509 1 001")
    lines.append("")
    lines.append("Tembusan :")
    lines.append("1. Gubernur Kalimantan Barat di Pontianak;")
    lines.append("2. Wakil Gubernur Kalimantan Barat di Pontianak.")
    lines.append("----------------------------------------------------------------------------------------")
    lines.append("Catatan Keabsahan: Dokumen ini telah ditandatangani secara elektronik menggunakan sertifikat")
    lines.append("elektronik yang diterbitkan oleh Balai Besar Sertifikasi Elektronik (BSrE), Badan Siber dan Sandi Negara.")
    lines.append("```\n")
    lines.append("---\n")

    # BAGIAN II: MATRIKS BATANG TUBUH (HALAMAN 3 - 10)
    lines.append("## BAGIAN II: MATRIKS INVENTARISASI PERMASALAHAN BATANG TUBUH UU NO. 23 TAHUN 2014 (HALAMAN 3–10)\n")
    lines.append("Matriks ini memuat inventarisasi permasalahan dan usulan perubahan terhadap ketentuan pasal-pasal batang tubuh UU No. 23 Tahun 2014 yang diajukan oleh Pemerintah Provinsi Kalimantan Barat. Baris-baris yang terpotong antarhalaman telah disambung secara utuh (*cross-boundary stitching*):\n")

    lines.append("| No | SUBSTANSI UNDANG – UNDANG | PERMASALAHAN | REKOMENDASI/USUL PERUBAHAN | KETERANGAN |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")

    # Ekstraksi dan stitching Hal 3 - 10
    raw_bt_rows = []
    for p_no in range(2, 10):
        tabs = doc[p_no].find_tables()
        if not tabs.tables:
            continue
        ext = tabs.tables[0].extract()
        for r_idx in range(1, len(ext)):
            r = [clean_cell_text(c) for c in ext[r_idx]]
            raw_bt_rows.append((p_no + 1, r))

    # Stitching baris Batang Tubuh
    stitched_bt = []
    for p_num, r in raw_bt_rows:
        subs, prob, rec, ket = r[1], r[2], r[3], r[4]
        is_heading_bab = bool(re.match(r"^BAB\s+[IVXLCDM]+", subs))
        is_pasal = bool(re.match(r"^Pasal\s+\d+", subs))
        has_substance = bool(prob or rec)

        # Cek apakah baris lanjutan (subs kosong atau lanjutan kalimat, dan ada baris sebelumnya)
        is_continuation = False
        if not is_heading_bab and not is_pasal and stitched_bt:
            # Jika subs tidak ada kata Bab/Pasal dan baris sebelumnya punya konten
            if not subs or not re.match(r"^[A-Z][a-z]+", subs):
                is_continuation = True
            # Kasus khusus Hal 5 ke Hal 6 (pertanahan)
            elif "Kab/Kota dalam melaksanakan" in prob or "pembatalan perda menjadi ranah" in prob:
                is_continuation = True
            elif "rapat dihadiri oleh paling sedikit" in subs:
                is_continuation = True
            elif "Negara" == subs:
                is_continuation = True

        if is_continuation and stitched_bt:
            prev = stitched_bt[-1]
            for c_i in range(len(r)):
                if r[c_i]:
                    if prev[c_i]:
                        prev[c_i] = prev[c_i] + " " + r[c_i]
                    else:
                        prev[c_i] = r[c_i]
        else:
            stitched_bt.append(r)

    # Cetak baris Batang Tubuh
    item_no = 1
    for r in stitched_bt:
        subs = r[1] if len(r) > 1 else ""
        prob = r[2] if len(r) > 2 else ""
        rec = r[3] if len(r) > 3 else ""
        ket = r[4] if len(r) > 4 else ""

        # Jika baris ini tidak memiliki masalah dan rekomendasi, dan merupakan bab kosong
        if not prob and not rec:
            # Hanya tampilkan jika bab rujukan
            if "BAB" in subs or "UNDANG-UNDANG" in subs:
                lines.append(f"| - | **{subs}** | *[Tidak ada catatan permasalahan]* | *[Tidak ada usulan perubahan]* | - |")
            continue

        c0 = str(item_no)
        c1 = subs if subs else "*Lanjutan Pembahasan*"
        c2 = prob if prob else "-"
        c3 = rec if rec else "-"
        c4 = ket if ket else "-"
        lines.append(f"| {c0} | {c1} | {c2} | {c3} | {c4} |")
        item_no += 1

    lines.append("\n---\n")

    # BAGIAN III: MATRIKS PEMBAGIAN URUSAN KONKUREN (HALAMAN 11–13)
    lines.append("## BAGIAN III: LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN (HALAMAN 11–13)\n")
    lines.append("Matriks ini memuat usulan pembagian urusan pemerintahan konkuren antara Pemerintah Pusat, Daerah Provinsi, dan Daerah Kabupaten/Kota pada 2 (dua) sektor strategis:\n")

    # Ekstraksi Hal 11 - 13
    lines.append("### 📊 Matriks III.1: Bidang Perumahan dan Kawasan Permukiman\n")
    lines.append("| NO | SUB URUSAN | PEMERINTAH PUSAT | DAERAH PROVINSI | DAERAH KABUPATEN/ KOTA |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")

    # Hal 11 & Hal 12 (sampai sebelum J. Pertanahan)
    p11_tabs = doc[10].find_tables().tables[0].extract()
    for r_idx in range(2, len(p11_tabs)):
        r = [clean_cell_text(c) for c in p11_tabs[r_idx]]
        lines.append(f"| {r[0]} | {r[1]} | {r[2] if r[2] else '-'} | {r[3] if r[3] else '-'} | {r[4] if r[4] else '-'} |")

    # Hal 12 R1 (PSU)
    p12_tabs = doc[11].find_tables().tables[0].extract()
    r_psu = [clean_cell_text(c) for c in p12_tabs[1]]
    lines.append(f"| {r_psu[0]} | {r_psu[1]} | {r_psu[2] if r_psu[2] else '-'} | {r_psu[3] if r_psu[3] else '-'} | {r_psu[4] if r_psu[4] else '-'} |")

    lines.append("\n### 📊 Matriks III.2: Bidang Pertanahan\n")
    lines.append("| NO | SUB URUSAN | PEMERINTAH PUSAT | DAERAH PROVINSI | DAERAH KABUPATEN/ KOTA |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")

    # Hal 12 R3 s.d. R5
    for r_idx in range(3, len(p12_tabs)):
        r = [clean_cell_text(c) for c in p12_tabs[r_idx]]
        lines.append(f"| {r[0]} | {r[1]} | {r[2] if r[2] else '-'} | {r[3] if r[3] else '-'} | {r[4] if r[4] else '-'} |")

    # Hal 13 R1 s.d. R6
    p13_tabs = doc[12].find_tables().tables[0].extract()
    for r_idx in range(1, len(p13_tabs)):
        r = [clean_cell_text(c) for c in p13_tabs[r_idx]]
        lines.append(f"| {r[0]} | {r[1]} | {r[2] if r[2] else '-'} | {r[3] if r[3] else '-'} | {r[4] if r[4] else '-'} |")

    lines.append("\n---\n")

    # BAGIAN IV: MATRIKS PERMASALAHAN LINGKUNGAN HIDUP DAN KEHUTANAN (HALAMAN 14–34)
    lines.append("## BAGIAN IV: MATRIKS PERMASALAHAN PENYELENGGARAAN URUSAN DAERAH BIDANG LINGKUNGAN HIDUP DAN KEHUTANAN (HALAMAN 14–34)\n")
    lines.append("Matriks ini memuat inventarisasi komprehensif atas 14 butir permasalahan riil penyelenggaraan urusan Lingkungan Hidup dan Kehutanan di Provinsi Kalimantan Barat, kondisi eksisting lapangan, upaya penanganan yang telah dilakukan Pemprov Kalbar, serta saran dan rekomendasi kebijakan konkret kepada Pemerintah Pusat:\n")

    lines.append("| NO | PERMASALAHAN | KONDISI YANG ADA | UPAYA PEMPROV KALBAR | SARAN/MASUKAN |")
    lines.append("| :---: | :--- | :--- | :--- | :--- |")

    # Ekstraksi dan stitching Hal 14 s.d. 34
    raw_lh_rows = []
    for p_no in range(13, 34):
        tabs = doc[p_no].find_tables()
        if not tabs.tables:
            continue
        ext = tabs.tables[0].extract()
        for r_idx in range(1, len(ext)):
            r = [clean_cell_text(c) for c in ext[r_idx]]
            raw_lh_rows.append(r)

    stitched_lh = []
    for r in raw_lh_rows:
        c0 = r[0].strip() if r[0] else ""
        # Cek apakah item baru: angka diikuti titik atau angka saja
        is_new_item = bool(re.match(r"^\d+\.?$", c0))
        if is_new_item:
            stitched_lh.append(r)
        else:
            if stitched_lh:
                prev = stitched_lh[-1]
                for c_i in range(len(r)):
                    if r[c_i]:
                        if prev[c_i]:
                            prev[c_i] = prev[c_i] + " <br> " + r[c_i]
                        else:
                            prev[c_i] = r[c_i]
            else:
                stitched_lh.append(r)

    for idx, r in enumerate(stitched_lh):
        no_str = r[0] if r[0] else str(idx + 1)
        c1 = r[1] if len(r) > 1 and r[1] else "-"
        c2 = r[2] if len(r) > 2 and r[2] else "-"
        c3 = r[3] if len(r) > 3 and r[3] else "-"
        c4 = r[4] if len(r) > 4 and r[4] else "-"
        lines.append(f"| {no_str} | {c1} | {c2} | {c3} | {c4} |")

    lines.append("\n---\n")

    # SINTESIS & KOMPARASI REKOMENDASI STRATEGIS PEMPROV KALBAR
    lines.append("## SINTESIS & POIN TEROBOSAN USULAN PROVINSI KALIMANTAN BARAT\n")
    lines.append("Berdasarkan hasil ekstraksi 34 halaman berkas Pemerintah Provinsi Kalimantan Barat, berikut adalah intisari 8 (delapan) poin terobosan strategis yang menjadi catatan penting dalam revisi UU Pemda:\n")
    lines.append("| No | Bidang Urusan | Pokok Masalah Regulasi UU 23/2014 | Solusi & Rekomendasi Terobosan Pemprov Kalbar |")
    lines.append("| :---: | :--- | :--- | :--- |")
    lines.append("| 1 | **Kewenangan Konkuren (Pasal 9)** | Batas kewenangan konkuren antara Pusat, Provinsi, dan Kab/Kota sering kali kabur (*grey area*), memicu saling klaim atau saling lempar tanggung jawab. | Mempertegas pembagian kewenangan dengan kriteria kuantitatif terukur, memperkuat mekanisme koordinasi, dan mengakomodasi fleksibilitas keberagaman daerah. |")
    lines.append("| 2 | **Asas Dekonsentrasi (Pasal 10 & 25)** | Pelimpahan urusan absolut kepada instansi vertikal/GWPP memicu kerancuan; pelimpahan urusan pemerintahan umum ke Camat melanggar asas *delegatus non potest delegare*. | Menegaskan urusan absolut mutlak di Pusat; membatasi pelimpahan urusan pemerintahan umum hanya sampai level Kabupaten/Kota dengan kepastian subdelegasi anggaran. |")
    lines.append("| 3 | **Unifikasi Pertanahan & Tata Ruang** | Di pusat Kementerian ATR/BPN menyatukan tata ruang dan agraria, namun di daerah kewenangan terpisah dan pemda hanya sebagai pendukung teknis tanpa kewenangan penuh. | Menggabungkan urusan pertanahan dan penataan ruang di daerah, memperjelas pembagian tugas pemda vs Kanwil BPN, serta memberi kewenangan *check and balance* urusan pertanahan kepada Gubernur sebagai GWPP. |")
    lines.append("| 4 | **Kepastian Hukum Perda (Pasal 251)** | Kewenangan Mendagri/Gubernur membatalkan Perda telah dianulir Mahkamah Konstitusi (Putusan No. 137/PUU-XIII/2015 & 56/PUU-XIV/2016) dan menjadi wewenang MA. | Perlu payung hukum berbentuk PP/Perpres baru untuk memberikan kepastian mekanisme pengawasan preventif (fasilitasi/evaluasi) sebelum Perda diundangkan. |")
    lines.append("| 5 | **Pendanaan GWPP (Pasal 279)** | Pelaksanaan tugas dekonsentrasi Gubernur sebagai Wakil Pemerintah Pusat (GWPP) seringkali masih membebani APBD karena alokasi APBN belum mencukupi. | Menegaskan kewajiban pendanaan 100% dari APBN untuk seluruh tugas dekonsentrasi GWPP. |")
    lines.append("| 6 | **Perlindungan Hukum ASN & Inovasi (Bab XX & XXI)** | Aparatur Sipil Negara seringkali rentan dikriminalisasi APH saat mengambil keputusan atau menjalankan inovasi daerah yang terganjal regulasi pusat. | Memberikan jaminan perlindungan hukum eksplisit bagi ASN yang berinovasi serta memperjelas mekanisme audit APIP sebelum penanganan oleh APH. |")
    lines.append("| 7 | **Pengelolaan Sampah & Lingkungan Hidup** | Masalah TPA regional, pencemaran kantong plastik dan botol minuman, serta keterbatasan laboratorium lingkungan terakreditasi di Kalbar. | Menjadikan penanganan persampahan sebagai Urusan Wajib Pelayanan Dasar dan mempercepat bantuan pendampingan pembentukan laboratorium lingkungan daerah. |")
    lines.append("| 8 | **Tata Kelola Kehutanan & Karhutla Gambut** | Luasnya ekosistem gambut yang rentan Karhutla (Perda Kalbar 1/2022), proses perizinan PBPH hutan tanaman (43 unit) yang lambat di pusat, dan beban 17 UPT KPH. | Memperkuat personil Manggala Agni daerah, memperjelas pembagian kewenangan penanganan DAS Kapuas lintas kab/kota, percepatan perizinan PBPH, dan penguatan operasional UPT KPH. |")

    content = "\n".join(lines)
    with open(OUTPUT_MD, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"✅ Rekonstruksi Dokumen 05 (Kalbar) selesai. File tersimpan di: {OUTPUT_MD}")
    print(f"Total baris markdown: {len(lines)}")

if __name__ == "__main__":
    main()
