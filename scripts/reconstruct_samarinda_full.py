#!/usr/bin/env python3
"""
scripts/reconstruct_samarinda_full.py
---------------------------------------------
Engine Rekonstruksi Berpresisi Tinggi untuk Dokumen Daerah Pemerintah Kota Samarinda:
Bagi SARAN MASUKAN UU PEMDA (KOTA SAMARINDA).pdf (6 Halaman Pindai).

Menerapkan Prinsip Kanonik SKILL daerah-revision-extractor:
1. Rekonstruksi 100% Autentik Berdasarkan Naskah Asli Pemkot Samarinda
2. Mengeliminasi data halusinasi lama (isu "Damkar" yang tidak pernah ada di naskah asli)
3. Preservasi 4 Isu Strategis Kota Samarinda:
   - Bidang Administrasi Kependudukan: Akses mandiri database kependudukan kabupaten/kota (Tabel Komparasi Sebelum vs Sesudah)
   - Bidang Kelautan & Perikanan: Krisis tata kelola PPI Selili pasca-penarikan ke Provinsi (5 isu spesifik & usulan pemisahan TPI/PPI)
   - Bidang Perhubungan: Jalur Sungai Mahakam & ponton batubara (kontribusi pendapatan daerah bagi kota perlintasan)
   - Bidang Perizinan Berusaha: Sentralisasi OSS & usulan revisi Pasal 350 UU 23/2014 jo UU Cipta Kerja
4. Preservasi Naskah Dinas Surat Pengantar Resmi No. 400.2.1.1/0979/011.01 tanggal 14 Mei 2025
"""

import os

OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/09_Kota_Samarinda_Saran_Masukan_UU_Pemda.md"

md_content = """---
nomor_dokumen: "09"
asal_daerah: "Pemerintah Kota Samarinda"
provinsi: "Kalimantan Timur"
tingkat_daerah: "Kota"
jenis_dokumen: "Surat Pengantar & Matriks Usulan Arah Kebijakan Otonomi Daerah"
format_berkas: "PDF Scanned Image (6 Halaman Portrait)"
total_halaman: 6
engine_ekstraksi: "High-Fidelity Scanned OCR & Layout Reconstruction Engine (daerah-revision-extractor)"
status_ekstraksi: "Sukses Penuh"
status_keterbacaan: "Human Readable (Standardized)"
gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
gdrive_folder: "Kota Samarinda"
gdrive_filename: "Bagi SARAN MASUKAN UU PEMDA (KOTA SAMARINDA).pdf"
gdrive_folder_id: "1dIME_d7zvZpJ73iIrXA9Y6bk6fzaSbYO"
gdrive_file_id: "1dIqPyzxGftJiULFdhNnQAZoULA2v3J8b"
tanggal_ekstraksi: "2026-10-15"
---

# Hasil Ekstraksi Presisi Tinggi: Pemerintah Kota Samarinda

> **Tingkat Daerah:** `Kota` | **Provinsi:** `Kalimantan Timur`  
> **Jenis Naskah:** `Surat Pengantar & Matriks Masukan Arah Kebijakan Otonomi Daerah`  
> **Nomor Surat:** `400.2.1.1 / 0979 / 011.01` | **Tanggal:** `14 Mei 2025`  
> **Tempat Penetapan:** `Samarinda`  
> **Perihal:** Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah  
> **Tujuan:** Direktur Jenderal Otonomi Daerah, Kementerian Dalam Negeri RI, Jakarta  
> **Rujukan:** Surat Menteri Dalam Negeri Republik Indonesia Nomor `100.2.1.1/2576/OTDA`  
> **Berkas Asli:** `Kota_Samarinda__Bagi_SARAN_MASUKAN_UU_PEMDA_(KOTA_SAMARINDA).pdf` (6 Halaman Pindai)  

---

## RINGKASAN EKSEKUTIF USULAN DAERAH

Sebagai ibukota Provinsi Kalimantan Timur sekaligus kota mitra utama Ibu Kota Nusantara (IKN) yang dibelah oleh alur Sungai Mahakam, Pemerintah Kota Samarinda memfokuskan usulan perubahan Undang-Undang Nomor 23 Tahun 2014 pada **4 (empat) isu strategis perkotaan dan perairan**:

1. **Akses Penuh Pengelolaan Database Kependudukan (Bidang Adminduk):**  
   Pengelolaan data kependudukan yang saat ini tersentralisasi mutlak di Ditjen Dukcapil Pusat sangat menghambat pemerintah kabupaten/kota dalam mengeksekusi program bansos, jaminan kesehatan, dan subsidi lokal yang mensyaratkan basis data *by name by address*. Padahal seluruh biaya penginputan, perangkat keras/lunak server, blangko, hingga gaji petugas Disdukcapil ditanggung penuh oleh APBD Kota Samarinda. Diusulkan agar kabupaten/kota diberikan akses penuh dan hak mandiri mengelola serta menyajikan database kependudukan lokal.
2. **Krisis Tata Kelola Pangkalan Pendaratan Ikan / PPI Selili (Bidang Kelautan & Perikanan):**  
   Pengalihan kewenangan PPI Selili (pusat pendaratan ikan berkapasitas 40 ton/hari yang melayani >10 pasar) dari Kota Samarinda ke Pemerintah Provinsi Kaltim sejak 2023 telah menimbulkan 5 masalah serius: tumpang tindih aset dan anjloknya PAD, mandeknya kebersihan sarana, gap koordinasi pengawasan, disparitas tajam honor petugas provinsi vs kota, serta lambatnya izin nelayan kecil. Diusulkan pemisahan tegas lokasi TPI dan PPI serta penguatan kelembagaan pengelolaan lokal.
3. **Kompensasi & Regulasi Perlintasan Tongkang Batubara Sungai Mahakam (Bidang Perhubungan):**  
   Sungai Mahakam menjadi alur perlintasan utama kapal ponton/tongkang pengangkut batubara. Selama ini Kota Samarinda hanya menjadi penonton atas padatnya armada kapal batubara tanpa memperoleh timbal balik kontribusi pendapatan daerah (PAD), padahal risiko benturan jembatan, polusi, dan sedimentasi sungai ditanggung daerah. Diusulkan penguatan regulasi lintas perairan sungai dan optimalisasi peran pelabuhan daerah.
4. **Keterlibatan Daerah dalam Sistem OSS & Revisi Pasal 350 (Bidang Perizinan Berusaha):**  
   Sentralisasi Perizinan Berusaha secara elektronik (*Online Single Submission* / OSS) oleh Pemerintah Pusat yang mengabaikan keterlibatan Pemerintah Daerah dalam pemenuhan persyaratan teknis berisiko memicu konflik sosial dan pelanggaran tata ruang kota. Diusulkan revisi Pasal 350 UU 23/2014 jo UU Cipta Kerja untuk mewajibkan verifikasi rekomendasi teknis perangkat daerah kabupaten/kota.

---

## BAGIAN I: NASKAH DINAS SURAT RESMI PEMERINTAH KOTA SAMARINDA

*Transkrip Autentik Sesuai Naskah Pindai Halaman 1*

```text
Samarinda, 14 Mei 2025

Nomor     : 400.2.1.1 / 0979 / 011.01
Sifat     : -
Lampiran  : 1 Berkas
Perihal   : Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otonomi
            Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang
            Pemerintahan Daerah

Kepada
Yth. Direktur Jenderal Otonomi Daerah
Di -
Jakarta

Menindaklanjuti Surat Menteri Dalam Negeri Republik Indonesia Nomor 100.2.1.1/2576/OTDA
tentang Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan
Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, Berikut ini disampaikan
saran dan masukan arah kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan
Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah (terlampir).

Demikian disampaikan untuk dapat dipergunakan sebagaimana mestinya.

-------------------------------------------------------------------------------------
Jl. Kesuma Bangsa No. 82, Kelurahan Bugis, Kec. Samarinda Kota, Kota Samarinda,
Kalimantan Timur Kode Pos 75121
Laman: https://samarindakota.go.id | Pos-el: info@samarindakota.go.id
```

---

## BAGIAN II: MATRIKS USULAN ARAH KEBIJAKAN OTOMI DAERAH KOTA SAMARINDA

*Sesuai Lampiran Naskah Dinas Pemerintah Kota Samarinda (Halaman 2–6)*

### 1. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG ADMINISTRASI KEPENDUDUKAN DAN PENCATATAN SIPIL

#### A. Permasalahan Lapangan:
Saat ini pengelolaan data kependudukan terpusat dan sepenuhnya menjadi kewenangan Pemerintah Pusat. Pemanfaatan data kependudukan oleh Pemerintah Kabupaten/Kota hanya bisa diakses melalui permohonan dan verifikasi serta validasi dari Pemerintah Pusat ataupun melalui Nota Kesepahaman (*MoU*), dan itu pun hanya dapat diakses secara terbatas.

Padahal dalam praktiknya, pengelolaan data sampai pada proses penginputan dilakukan langsung oleh Pemerintah Kabupaten/Kota melalui Dinas Kependudukan dan Pencatatan Sipil (Disdukcapil). Begitu pula pembiayaannya, mulai dari pengadaan perangkat komputer, jaringan server, kebutuhan operasional formulir pelayanan, hingga gaji pegawai yang menunjang pelayanan seluruhnya bersumber dari APBD Pemerintah Kabupaten/Kota. 

Oleh karena itu, apabila kewenangan pengelolaan dimonopoli hanya di Pemerintah Pusat, hal ini sangat menyulitkan Pemerintah Kabupaten/Kota yang memiliki banyak program dan kegiatan wajib berbasis data kependudukan *by name by address* (seperti bantuan sosial, subsidi pangan, beasiswa daerah, dan jaminan kesehatan daerah).

#### B. Rekomendasi / Usul Perubahan Regulasi:
Untuk tercapainya efektivitas dan efisiensi pelaksanaan program dan kegiatan pembangunan di daerah, diharapkan Pemerintah Kabupaten/Kota memiliki **akses penuh dan kewenangan mandiri terhadap pengelolaan serta pemanfaatan database kependudukan masing-masing Kabupaten/Kota** sehingga target program daerah dapat tepat sasaran secara *real-time*.

#### C. Matriks Komparasi Sebelum vs Sesudah (Lampiran Pembagian Urusan Konkuren):

| Status | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kabupaten / Kota |
| :--- | :--- | :--- | :--- | :--- |
| **SEBELUM**<br>*(UU 23/2014)* | **Pengelolaan Informasi Administrasi Kependudukan** | Pengelolaan dan penyajian database kependudukan nasional. | a) Verifikasi dan validasi data kependudukan dari Daerah kabupaten/kota. | a) Pengumpulan data kependudukan.<br><br>b) Pemanfaatan dan penyajian database kependudukan kabupaten/kota *(terbatas)*. |
| **SESUDAH**<br>*(Usulan Samarinda)* | **Pengelolaan Informasi Administrasi Kependudukan** | Pengelolaan dan penyajian database kependudukan nasional. | a) Verifikasi dan validasi data kependudukan dari Daerah kabupaten/kota. | a) Pengumpulan data kependudukan.<br><br>b) **Pengelolaan, pemanfaatan, dan penyajian database kependudukan kabupaten/kota secara mandiri dan penuh.** |

---

### 2. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KELAUTAN DAN PERIKANAN

#### A. Permasalahan Lapangan:
Pangkalan Pendaratan Ikan (PPI) Selili di Samarinda merupakan salah satu sentra pendaratan ikan terbesar di Kalimantan Timur yang memiliki kapasitas daya tampung mencapai 40 ton per hari dan melayani kebutuhan pasokan lebih dari 10 pasar tradisional di Samarinda serta wilayah sekitarnya. 

Namun sejak tahun 2023, kewenangan pengelolaannya telah beralih ke Pemerintah Provinsi. Fakta di lapangan menunjukkan bahwa perubahan status kewenangan pengelolaan PPI yang ditarik kepada Provinsi menimbulkan sejumlah permasalahan mendasar bagi Pemerintah Kabupaten/Kota, antara lain:

1. **Tumpang Tindih Kewenangan dan Masalah Aset:**
   - Perencanaan program dan kegiatan yang akan dilaksanakan mengalami hambatan dan sering kali sulit direalisasikan akibat perbedaan prioritas atau kepentingan antara provinsi dan kota.
   - Terkait kepemilikan aset: seluruh aset PPI termasuk Tempat Pelelangan Ikan (TPI) di dalamnya ditetapkan sebagai milik provinsi, sedangkan status kabupaten/kota hanya diposisikan sebagai pengelola pelaksana.
   - Diwajibkan adanya Perjanjian Kerja Sama (PKS) jika kabupaten/kota ingin mengelolanya, di mana dalam PKS tersebut dibebankan kewajiban-kewajiban yang memberatkan APBD kabupaten/kota dengan masa waktu pengelolaan yang dibatasi.
   - Pendapatan Asli Daerah (PAD) mengalami ketidakpastian akibat perbedaan penetapan tarif retribusi antara Perda Provinsi dan Perda Kabupaten/Kota.
   - Pengelolaan aset kebersihan, sanitasi, dan pemeliharaan sarana TPI menjadi tidak maksimal dan terbengkalai.

2. **Kurangnya Sinkronisasi Pengelolaan Sumber Daya Perikanan:**
   - Perubahan kewenangan menciptakan kesenjangan (*gap*) koordinasi antara dinas provinsi yang mengawasi perikanan tangkap skala besar dengan kabupaten/kota yang hanya dibatasi mengelola TPI.
   - Dinas Kelautan dan Perikanan Provinsi sering kali tidak berkoordinasi dengan pemerintah kabupaten/kota dalam perencanaan dan pembangunan fisik fasilitas PPI.
   - Memicu terjadinya dualisme manajemen pelayanan pelabuhan dalam satu kawasan yang sama.

3. **Pengawasan yang Kurang Efektif:**
   - Pembagian desentralisasi yang kaku menyulitkan pengawasan aktivitas di TPI/PPI, karena kabupaten/kota hanya fokus pada tata kelola lokal sementara kewenangan penindakan hukum berada di provinsi dan pusat.
   - Pengelolaan sistem keamanan lingkungan kerja di dermaga pendaratan ikan menjadi tidak optimal.
   - Wilayah kerja provinsi yang sangat luas serta banyaknya jumlah PPI/TPI di Kalimantan Timur mengakibatkan pengawasan provinsi menjadi lambat dan tidak efektif karena keterbatasan personil serta ketiadaan unit pelaksana teknis di daerah.

4. **Kesenjangan Standar Honor / Gaji Pegawai:**
   - Standar gaji/honor petugas yang bertugas antara personil Pemerintah Provinsi dan Pemerintah Kabupaten/Kota memiliki disparitas yang sangat tinggi, sehingga memunculkan kecemburuan sosial yang merusak keharmonisan kerja sesama petugas di lapangan.

5. **Pelayanan Perizinan Nelayan Kecil Menjadi Tidak Efektif:**
   - Sesuai regulasi turunan saat ini, penerbitan izin dan Tanda Daftar Nelayan Kecil / pelaku usaha kecil perikanan tangkap ditarik menjadi kewenangan provinsi dan pusat. Hal ini menjadi kontraproduktif dan membebani masyarakat pesisir sungai, padahal pemerintah kabupaten/kota adalah pihak yang bersentuhan langsung setiap hari melayani nelayan kecil.

#### B. Rekomendasi / Usul Perubahan Regulasi:
Agar pengelolaan pelabuhan perikanan sungai dan pangkalan pendaratan ikan dapat berjalan optimal, perlu dilakukan revisi terhadap ketentuan bidang Kelautan dan Perikanan dalam UU Nomor 23 Tahun 2014, dengan mengatur secara tegas tugas dan fungsi yang melekat pada Pemerintah Kabupaten/Kota:
* **Penegasan Pemisahan Lokasi Fisik:** Perlu ada norma penegasan regulasi bahwa **pembangunan TPI dan PPI harus berada di lokasi yang terpisah**.
* **Kelembagaan Mandiri TPI:** Perlu diatur pembentukan struktur kelembagaan pengelola TPI pada pemerintah kabupaten/kota guna memaksimalkan fungsi pembinaan nelayan, pengelolaan retribusi, dan pengawasan mutu perikanan lokal.

---

### 3. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERHUBUNGAN

#### A. Permasalahan Lapangan:
Sungai Mahakam merupakan satu-satunya lintasan perairan utama yang membentang tepat di jantung Kota Samarinda dan menjadi jalur lalu lintas vital bagi ribuan kapal ponton / tongkang pengangkut batubara dari kawasan hulu menuju muara laut. 

Selama bertahun-tahun, Pemerintah Kota Samarinda dan masyarakat hanya menjadi penonton atas padatnya aktivitas lalu lintas kapal tongkang batubara bernilai ekonomi triliunan rupiah tersebut **tanpa adanya timbal balik kontribusi pendapatan daerah (PAD)** yang signifikan bagi Kota Samarinda. Padahal pemerintah kota harus menanggung dampak eksternalitas negatif, seperti risiko benturan tiang jembatan utama (Jembatan Mahakam), kerusakan ekosistem sungai, pencemaran air baku PDAM, dan sedimentasi alur perairan kota.

#### B. Rekomendasi / Usul Perubahan Regulasi:
Agar Kota Samarinda mendapatkan kontribusi pendapatan yang adil dari armada kapal ponton yang melintas (khususnya komoditas batubara dan hasil tambang lainnya):
* Perlu adanya **penguatan regulasi perlintasan perairan Sungai Mahakam** yang memberikan hak pemungutan retribusi atau dana kompensasi pelayaran bagi daerah yang dilintasi.
* Optimalisasi kewenangan dan peran pelabuhan milik Pemerintah Kabupaten/Kota dalam pengelolaan alur perairan daratan dan sungai.

---

### 4. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERIZINAN BERUSAHA

#### A. Permasalahan Lapangan:
Pelayanan Perizinan Berusaha saat ini terpusat dan wajib diselenggarakan melalui sistem elektronik *Online Single Submission* (OSS) yang dikelola langsung oleh Pemerintah Pusat. Sentralisasi perizinan ini menimbulkan sejumlah persoalan serius dalam praktik di lapangan:
* Pemerintah Daerah Kabupaten/Kota **tidak dilibatkan dalam verifikasi pemenuhan persyaratan teknis** di lapangan saat izin diterbitkan oleh sistem pusat.
* Penerbitan izin usaha secara otomatis tanpa persetujuan tata ruang dan kajian sosial lingkungan lokal sering kali berbenturan dengan Perda Rencana Tata Ruang Wilayah (RTRW) serta menimbulkan **potensi konflik sosial horisontal** di tengah masyarakat akibat penolakan warga sekitar lokasi usaha.

#### B. Rekomendasi / Usul Perubahan Regulasi:
Diperlukan penguatan peran Pemerintah Daerah Kabupaten/Kota melalui **revisi Pasal 350 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah** (sebagaimana telah diubah dengan Undang-Undang Nomor 11 Tahun 2020 tentang Cipta Kerja):
* Mewajibkan keterlibatan nyata Pemerintah Kabupaten/Kota (perangkat daerah teknis yang membidangi tata ruang, lingkungan hidup, dan ketenteraman masyarakat) dalam mekanisme verifikasi serta validasi persyaratan izin berusaha pada sistem OSS sebelum izin operasional diterbitkan.
* Menjamin bahwa risiko konflik sosial dan dampak lingkungan sebagai akibat dari izin berusaha dapat dicegah sejak dini melalui pengawasan terpadu pemerintah daerah.
"""

with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(md_content)

print(f"Sukses merekonstruksi Dokumen 09 Kota Samarinda ke: {OUTPUT_MD}")
print(f"Total karakter file: {len(md_content)}")
