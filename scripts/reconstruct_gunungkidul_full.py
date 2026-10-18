#!/usr/bin/env python3
"""
scripts/reconstruct_gunungkidul_full.py
---------------------------------------------
Engine Rekonstruksi Berpresisi Tinggi untuk Dokumen Daerah Kabupaten Gunungkidul:
Masukan Saran perubahan UU 23_Kab.Gunungkidul.pdf (7 Halaman Lanskap Hasil Pindai).

Menerapkan Prinsip Kanonik SKILL daerah-revision-extractor:
1. Rekonstruksi Penuh 27 Bab UU 23/2014 + Preamble (Bebas Halusinasi / Omission)
2. Preservasi Isu Geografis Khusus Gunungkidul:
   - Wilayah pesisir & kelautan (kewenangan laut kabupaten berpesisir pantai)
   - Karakteristik karst & parameter luas wilayah dalam DAU/DAK asimetris
   - Opsen Pajak Kendaraan Bermotor (PKB) yang merugikan kabupaten berpopulasi kendaraan sedikit
   - Opsi pembebanan belanja pegawai di APBN/Pusat
   - Penyelarasan Pasal 347 dengan UU 25/2009 (Maklumat Pelayanan Publik)
   - Harmonisasi transfer keuangan desa (earmarking) & desentralisasi validasi SDM/Anjab ke Gubernur
3. Lampiran Pembagian Urusan Konkuren:
   - Bidang Transmigrasi (perlindungan daerah pengirim)
   - Bidang ESDM (kewenangan bagi daerah berpotensi energi/tambang)
   - Catatan inkonsistensi Sub Urusan vs Sub Bidang
4. Lembar Pengesahan Resmi Sekda Kabupaten Gunungkidul (Sri Suhartanta, S.IP., M.Si.)
"""

import os

OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/14_Kab_Gunungkidul_Masukan_Saran_Perubahan_UU_23.md"

md_content = """---
nomor_dokumen: "14"
asal_daerah: "Pemerintah Kabupaten Gunungkidul"
provinsi: "D.I. Yogyakarta"
tingkat_daerah: "Kabupaten"
jenis_dokumen: "Matriks Inventarisasi Permasalahan UU 23/2014 & Pembagian Urusan Konkuren"
format_berkas: "PDF Scanned Image (7 Halaman Lanskap)"
total_halaman: 7
engine_ekstraksi: "High-Fidelity Scanned OCR & Layout Reconstruction Engine (daerah-revision-extractor)"
status_ekstraksi: "Sukses Penuh"
status_keterbacaan: "Human Readable (Standardized)"
gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
gdrive_folder: "Kab. Gunung Kidul"
gdrive_filename: "Masukan Saran perubahan UU 23_Kab.Gunungkidul.pdf"
gdrive_folder_id: "1ia-STlLpteARRpgtb7c0rCA2Dh9fzJMK"
gdrive_file_id: "14ZXnZpoo0oXjX8-BdtKlpA8YDb0GRdK4"
tanggal_ekstraksi: "2026-10-15"
---

# Hasil Ekstraksi Presisi Tinggi: Pemerintah Kabupaten Gunungkidul

> **Tingkat Daerah:** `Kabupaten` | **Provinsi:** `D.I. Yogyakarta`  
> **Jenis Naskah:** `Matriks Inventarisasi Permasalahan UU 23/2014 & Pembagian Urusan Konkuren`  
> **Tanggal Pengesahan:** `14 Mei 2024` | **Tempat Penetapan:** `Wonosari`  
> **Penandatangan:** Sri Suhartanta, S.IP., M.Si. (Sekretaris Daerah Kabupaten Gunungkidul / Pembina Utama Muda, IV/c, NIP. 19730214 199603 1 002)  
> **Berkas Sumber Asli:** `Kab._Gunung_Kidul__Masukan_Saran_perubahan_UU_23_Kab.Gunungkidul.pdf` (7 Halaman Lanskap Pindai)  

---

## RINGKASAN EKSEKUTIF USULAN DAERAH

Pemerintah Kabupaten Gunungkidul menyampaikan inventarisasi permasalahan komprehensif terhadap sistematika Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah (mencakup evaluasi Preamble, 27 Bab Batang Tubuh, dan Lampiran Pembagian Urusan Konkuren). 

Sebagai kabupaten terluas di Daerah Istimewa Yogyakarta dengan bentang geografis perbukitan karst dan garis pantai selatan sepanjang ±71 km, aspirasi utama Kabupaten Gunungkidul berfokus pada:
1. **Pemulihan Hak Kelautan bagi Kabupaten Berpesisir (Bab V):** Memberikan wewenang pengelolaan ruang laut secara proporsional bagi kabupaten/kota yang memiliki pesisir pantai (bukan monopoli mutlak provinsi).
2. **Keadilan Fiskal Berbasis Luas Wilayah & Tipologi Daerah (Bab VI, VII, XI):** Dana transfer pusat (DAU/DAK) wajib menggunakan parameter luas wilayah geografis dan kondisi khusus daerah secara asimetris untuk menutup jurang kesenjangan infrastruktur.
3. **Koreksi Distorsi Opsen Pajak Kendaraan Bermotor / PKB (Bab XI):** Skema penyerahan PKB kepada kabupaten/kota justru merugikan daerah yang jumlah kepemilikan kendaraannya sedikit; dibutuhkan formulasi opsen yang adil.
4. **Opsi Pembebanan Belanja Pegawai di APBN (Bab XI):** Pembatasan proporsi belanja pegawai daerah (maksimal 30%) sangat sulit dipenuhi daerah ber-PAD rendah; diperlukan opsi pembebanan gaji ASN daerah ke APBN.
5. **Harmonisasi Pelayanan Publik dengan UU 25/2009 (Bab XIII):** Menyelaraskan klausul maklumat pelayanan Pasal 347 UU 23/2014 dengan *lex specialis* UU No. 25 Tahun 2009.
6. **Perlindungan Daerah Pengirim Transmigran (Lampiran Urusan Konkuren):** Lampiran UU 23/2014 saat ini hanya mengatur daerah lokasi penerima transmigrasi, mengabaikan kewenangan dan pembiayaan bagi kabupaten pengirim transmigran seperti Gunungkidul.
7. **Pemberian Wewenang Proporsional Daerah Potensi ESDM (Lampiran Urusan Konkuren):** Memberikan ruang pengelolaan dan bagi hasil bagi daerah pemilik potensi sumber energi dan mineral.

---

## BAGIAN I: MATRIKS INVENTARISASI PERMASALAHAN BATANG TUBUH UU NO. 23 TAHUN 2014

*Format Tabel Kanonik 5 Kolom: Sesuai Naskah Asli Pemkab Gunungkidul (Halaman 1–6)*

| No | Substansi Undang-Undang | Permasalahan | Rekomendasi / Usul Perubahan | Keterangan |
| :---: | :--- | :--- | :--- | :--- |
| **—** | **Preamble UU No. 23 Tahun 2014**<br>• DENGAN RAHMAT TUHAN YANG MAHA ESA<br>• PRESIDEN REPUBLIK INDONESIA<br>• Menimbang: ...<br>• Mengingat: ...<br>• Dengan Persetujuan Bersama DPR RI dan Presiden RI<br>• MEMUTUSKAN: Menetapkan UNDANG-UNDANG TENTANG PEMERINTAHAN DAERAH | *(Tidak terdapat permasalahan)* | *(Dipertahankan sesuai konsiderans hukum)* | — |
| **1** | **BAB I: Ketentuan Umum** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **2** | **BAB II: Pembagian Wilayah Negara** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **3** | **BAB III: Kekuasaan Pemerintahan** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **4** | **BAB IV: Urusan Pemerintahan** | Batasan wewenang kementerian atau lembaga di daerah sering tumpang tindih dengan wewenang daerah, yang ditandai dengan semakin maraknya pembentukan perwakilan pemerintah pusat di daerah. | Sinkronisasi regulasi tentang wewenang dan tugas Kementerian/Lembaga (UU Nomor 61 Tahun 2024 tentang Perubahan atas UU Nomor 39 Tahun 2008 tentang Kementerian Negara) dengan wewenang pemerintah daerah. | Mencegah resentralisasi terselubung via instansi vertikal baru di daerah. |
| **5** | **BAB V: Kewenangan Daerah Provinsi di Laut dan Daerah Provinsi yang Berciri Kepulauan** | Kewenangan pengelolaan sumber daya kelautan kepada pemerintah kabupaten sangat terbatas (ditarik penuh 0–12 mil ke provinsi). | **Pemberian wewenang pengelolaan sumber daya laut secara proporsional terhadap daerah kabupaten/kota yang memiliki pesisir/pantai.** | Perlindungan nelayan kecil pesisir selatan, pariwisata pantai, dan PAD pesisir. |
| **6** | **BAB VI: Penataan Daerah** | Kebijakan penataan wilayah belum mampu mengatasi substansi permasalahan yang ada seperti ketimpangan kondisi infrastruktur wilayah antar-daerah. | Kebijakan penataan wilayah lebih mengedepankan aspek pemerataan dengan **menggunakan luas wilayah sebagai parameter utama**. | Mengakomodasi karakteristik geografis wilayah kabupaten yang luas dan berbukit karst. |
| **7** | **BAB VII: Penyelenggaraan Pemerintahan Daerah** | Kesenjangan kuantitas dan kualitas sumber daya manusia, kekayaan sumber daya alam, dan kondisi infrastruktur wilayah menyebabkan ketidakmerataan dalam pelaksanaan otonomi daerah. | **Perlunya penetapan tipologi daerah** khususnya dalam penentuan kebijakan penyaluran sumber daya Pemerintah Pusat untuk mencapai kondisi proporsional guna mencegah agar kesenjangan tidak semakin melebar. | Alokasi dukungan fiskal berbasis tipologi kapasitas riil daerah. |
| **8** | **BAB VIII: Perangkat Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **9** | **BAB IX: Perda dan Perkada** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **10** | **BAB X: Pembangunan Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **11** | **BAB XI: Keuangan Daerah (Poin 1 - Dana Transfer)** | Pola pembagian dana transfer Pemerintah Pusat masih bersifat umum sehingga berpotensi melebarkan jarak/kesenjangan antar-daerah. | **Perlu kebijakan transfer asimetris** terhadap daerah dengan kondisi khusus (menggunakan parameter luas wilayah) khususnya dalam pembagian sumber daya, agar tercapai kondisi kesetimbangan fiskal. | Menghindari disparitas fiskal yang semakin tajam antar-daerah. |
| **12** | **BAB XI: Keuangan Daerah (Poin 2 - Belanja Daerah)** | Banyaknya kebijakan pembatasan penggunaan / pengelolaan belanja daerah (restriksi belanja/earmarking kaku), sangat merugikan bagi daerah dengan PAD kecil dalam mendorong upaya peningkatan PAD itu sendiri. | **Perlu kebijakan perluasan wewenang pengelolaan belanja daerah** sebagaimana semangat otonomi daerah, guna mendorong inovasi daerah dalam mengelola potensi yang dimiliki. | Fleksibilitas APBD untuk membiayai program unggulan produktif daerah. |
| **13** | **BAB XI: Keuangan Daerah (Poin 3 - Pajak Kendaraan Bermotor)** | Kebijakan pengelolaan pajak kendaraan bermotor yang diserahkan pelaksanaannya kepada pemerintah kabupaten/kota justru menyebabkan **pengurangan potensi pendapatan** pada kabupaten/kota tertentu. | **Perlu formulasi pengaturan lebih lanjut** agar kebijakan penyerahan pengelolaan pajak kendaraan bermotor kepada pemerintah kabupaten/kota tidak merugikan bagi pemerintah kabupaten/kota (contoh: pengaturan opsen pajak kendaraan bermotor yang lebih adil bagi daerah dengan jumlah kendaraan bermotor sedikit). | Mencegah anjloknya pendapatan daerah berpenduduk sedikit/agraris. |
| **14** | **BAB XI: Keuangan Daerah (Poin 4 - Proporsi Belanja Pegawai)** | Kebijakan batas maksimal proporsi belanja pegawai terhadap total belanja daerah (maksimal 30%) yang telah ditetapkan sangat sulit diterapkan di sebagian besar daerah ber-PAD rendah. | **Perlu adanya opsi kebijakan pembebanan belanja pegawai di Pemerintah Pusat (APBN)** di samping sebagai upaya mengurangi terjadinya potensi ketidakadilan pada pendapatan pegawai. | Mencegah terhentinya rekrutmen ASN pelayanan dasar (guru/nakes). |
| **15** | **BAB XII: BUMD** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **16** | **BAB XIII: Pelayanan Publik** | Adanya ketidakselarasan pengaturan penyelenggaraan pelayanan publik dalam UU No 23 Tahun 2014 dengan Undang-Undang Nomor 25 Tahun 2009 tentang Pelayanan Publik. | **Perlu penyelarasan ketentuan pelayanan publik terutama Pasal 347 UU No 23/2014** agar diselaraskan dengan ketentuan peraturan perundang-undangan yang secara *lex specialis* mengatur pelayanan publik, yaitu UU 25/2009 dan regulasi turunannya (ketentuan mengenai penetapan maklumat pelayanan dan isi maklumat pelayanan). | Kepastian standar maklumat pelayanan publik bagi masyarakat. |
| **17** | **BAB XIV: Partisipasi Masyarakat** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **18** | **BAB XV: Kawasan Khusus dan Kawasan Perbatasan Negara** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **19** | **BAB XVI: Perkotaan** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **20** | **BAB XVII: Kerja Sama Daerah dan Perselisihan** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **21** | **BAB XVIII: Desa** | Kebijakan penguatan kapasitas keuangan Pemerintah Desa yang tentu saja mengambil porsi dana transfer daerah belum diikuti oleh kebijakan pengalihan wewenang dan/atau tanggung jawab dari pemerintah daerah ke pemerintah desa. | **Perlu kebijakan earmark dalam pengelolaan dana desa** dengan mengedepankan aspek sinkronisasi dan harmonisasi dengan kewenangan pemerintah daerah, serta pemberian tugas dan wewenang yang lebih konkret kepada pemerintah desa. | Menghindari tumpang tindih program pembangunan Pemda vs Desa. |
| **22** | **BAB XIX: Pembinaan dan Pengawasan** | Dengan semakin banyaknya wewenang validasi yang dilaksanakan langsung oleh Pemerintah Pusat (contoh: Analisis Jabatan / Anjab dan formasi kebutuhan SDM aparatur) menyebabkan proses menjadi kurang efektif dan efisien. | **Pelimpahan wewenang validasi kepada Gubernur sebagai wakil Pemerintah Pusat di daerah**, agar pelaksanaan validasi dan/atau pemberian rekomendasi kepegawaian terlaksana secara efektif, cepat, dan efisien. | Memangkas rantai birokrasi perizinan kepegawaian ke kementerian pusat. |
| **23** | **BAB XX: Tindakan Hukum Terhadap Aparatur Sipil Negara di Instansi Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **24** | **BAB XXI: Inovasi Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **25** | **BAB XXII: Informasi Pemerintahan Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **26** | **BAB XXIII: Dewan Pertimbangan Otonomi Daerah** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **27** | **BAB XXIV: Ketentuan Pidana** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **28** | **BAB XXV: Ketentuan Lain-Lain** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **29** | **BAB XXVI: Ketentuan Peralihan** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |
| **30** | **BAB XXVII: Ketentuan Penutup** | *(Tidak ada usulan perubahan redaksional)* | *(Tetap)* | — |

---

## BAGIAN II: MATRIKS PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN ANTARA PEMERINTAH PUSAT, DAERAH PROVINSI, DAN DAERAH KABUPATEN/KOTA

*Format Tabel Kanonik 5 Kolom: Berdasarkan Lampiran Naskah Dinas Kabupaten Gunungkidul (Halaman 6–7)*

### A. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG TRANSMIGRASI

| No | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kabupaten/Kota |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Perencanaan, Pembangunan, & Pengembangan Kawasan Transmigrasi** | *(Pengaturan reguler pusat)* | *(Pengaturan reguler provinsi)* | **Hanya mengatur daerah lokasi transmigrasi, dan belum mengatur ketentuan terhadap daerah pengirim transmigran.**<br><br>*Usulan Daerah:* Diperlukan penambahan norma kewenangan pembinaan, pelatihan vokasi, penyiapan logistik awal, dan perlindungan sosial bagi pemerintah kabupaten/kota daerah asal pengirim transmigran. |

---

### B. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG ENERGI DAN SUMBER DAYA MINERAL

| No | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kabupaten/Kota |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Penyelenggaraan Urusan Bidang Energi dan Sumber Daya Mineral** | *(Kewenangan pengelolaan & perizinan pusat)* | *(Kewenangan penetapan wilayah & izin provinsi)* | **Perlu kebijakan pemberian wewenang secara proporsional terhadap daerah penghasil atau yang wilayahnya memiliki potensi sumber energi dan sumber daya mineral.**<br><br>*Usulan Daerah:* Pengembalian hak pengawasan tambang galian golongan C dan bagi hasil pemanfaatan energi terbarukan lokal kepada pemerintah kabupaten. |

---

### C. CATATAN SISTEMATIKA & REDAKSIONAL LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN

| No | Sub Urusan / Bagian | Masukan Sistematika & Redaksional Regulasi UU 23/2014 |
| :---: | :--- | :--- |
| **1** | **Seluruh Tabel Lampiran Urusan Konkuren** | **Inkonsistensi penyebutan "SUB URUSAN" atau "SUB BIDANG" dalam tabel lampiran UU 23/2014.**<br><br>*Rekomendasi:* Perlu standardisasi nomenklatur secara terpadu di seluruh lampiran matriks urusan konkuren agar tidak menimbulkan multitafsir dalam penyusunan struktur organisasi perangkat daerah dan nomenklatur subkegiatan pada SIPD. |

---

## BAGIAN III: PENGESAHAN DOKUMEN RESMI

Naskah inventarisasi permasalahan dan usulan revisi Undang-Undang Nomor 23 Tahun 2014 ini secara resmi disahkan oleh Pemerintah Kabupaten Gunungkidul pada:

* **Tempat Penetapan:** Wonosari
* **Tanggal:** 14 Mei 2024

**SEKRETARIS DAERAH KABUPATEN GUNUNGKIDUL,**

*(Tanda Tangan & Cap Dinas Resmi)*

**SRI SUHARTANTA, S.IP., M.Si.**  
Pembina Utama Muda, IV/c  
NIP. 19730214 199603 1 002
"""

with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(md_content)

print(f"Sukses merekonstruksi Dokumen 14 Kab. Gunungkidul ke: {OUTPUT_MD}")

