---
name: nd-kaskade-pelaporan
description: Generator paket naskah dinas kaskade 3-tier (PUU -> Sesditjen -> Dirjen -> Menteri/Sekjen) tindak lanjut regulasi dan pelaporan Ditjen Bangda.
---
# 🏛️ SKILL: Kaskade 3-Tier Naskah Dinas Pelaporan & Tindak Lanjut Regulasi

> **Otoritas Hukum & Pedoman Teknis:**  
> 1. **Permendagri No. 1 Tahun 2023** tentang Tata Naskah Dinas di Lingkungan Pemerintah Daerah & Kemendagri.  
> 2. **Permendagri No. 83 Tahun 2022** tentang Kode Klasifikasi Arsip di Lingkungan Kemendagri dan Pemda.  
> 3. **Permendagri No. 9 Tahun 2025** tentang Organisasi dan Tata Kerja Kementerian Dalam Negeri (BAB VII Ditjen Bina Bangda).  
> 4. **Master Template Sistem:** `storage/templates/naskah_dinas/nota_dinas/master_nd_sesditjen_ke_dirjen.docx` dan `master_nd_pengantar_ke_sesditjen.docx`.

---

## 🎯 1. Filosofi & Arsitektur Kaskade 3-Tier

Dalam tata kelola birokrasi kementerian (khususnya Ditjen Bina Pembangunan Daerah), tindak lanjut atas surat edaran, mandat pimpinan, atau regulasi eksternal tidak diproses sebagai dokumen tunggal yang terisolasi, melainkan melalui **rantai pelaporan kaskade 3 tingkat (3-Tier Cascade)**:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ TIER 1: Nota Dinas Teknis Operasional (Internal Sub-Unit)                   │
│ Pengirim : Koordinator Bagian Perundang-undangan (Analis Hukum Madya / IV/b)│
│ Penerima : Sekretaris Direktorat Jenderal (JPT Pratama / IV/d)              │
│ Fokus    : Dapur kerja teknis, penelusuran arsip, verifikasi yuridis, data. │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ TIER 2: Nota Dinas Manajerial Eksekutif (Internal Eselon II -> Eselon I)    │
│ Pengirim : Sekretaris Direktorat Jenderal (JPT Pratama / IV/d)              │
│ Penerima : Direktur Jenderal Bina Pembangunan Daerah (JPT Madya / IV/e)     │
│ Fokus    : Akuisisi wewenang institusional, ringkasan eksekutif,            │
│            permohonan tanda tangan Dirjen atas naskah keluar.               │
│            *DILARANG menceritakan proses dapur/sub-bagian internal*.        │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ TIER 3: Surat Dinas Laporan Resmi (Vertikal / Eksternal Tingkat Kementerian)│
│ Pengirim : Direktur Jenderal Bina Pembangunan Daerah (JPT Madya / IV/e)     │
│ Penerima : Sekretaris Jenderal Kemendagri c.q. Kepala Biro Hukum            │
│            (atau Menteri / Pimpinan K/L Eksternal)                          │
│ Fokus    : Pertanggungjawaban komprehensif, kepatuhan regulasi kementerian, │
│            dan penyampaian matriks data resmi sebagai lampiran.             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📐 2. Spesifikasi Tipografi & Tata Letak Halaman (Page Setup Kanonik)

Seluruh dokumen yang dihasilkan wajib mematuhi parameter baku hasil standardisasi operasional:

| Parameter | Ukuran Baku Surat Inti (Hal 1) | Ukuran Baku Lampiran (Hal 2+) | Keterangan Implementasi |
| :--- | :---: | :---: | :--- |
| **Ukuran Kertas** | **A4** ($21.0\text{ cm} \times 29.7\text{ cm}$) | **A4** ($21.0\text{ cm} \times 29.7\text{ cm}$) | Standar seluruh naskah dinas pemerintahan |
| **Margin Atas (*Top*)** | **$4.0\text{ cm}$** ($113.4\text{ pt}$) | **$2.5\text{ cm}$** ($70.9\text{ pt}$) | Hal 1 mengakomodasi Kop Garuda Vektor; Hal 2+ untuk heading lampiran |
| **Margin Bawah (*Bottom*)**| **$1.0\text{ cm}$** ($28.35\text{ pt}$) | **$1.0\text{ cm}$** ($28.35\text{ pt}$) | Standar Ditjen Bangda untuk efisiensi blok tanda tangan & tembusan |
| **Margin Kiri (*Left*)** | **$2.5\text{ cm}$** ($70.9\text{ pt}$) | **$2.5\text{ cm}$** ($70.9\text{ pt}$) | Standar penjilidan/lubang binder arsip dinas |
| **Margin Kanan (*Right*)** | **$2.0\text{ cm}$** ($56.7\text{ pt}$) | **$2.0\text{ cm}$** ($56.7\text{ pt}$) | Standar tepi kanan naskah dinas |
| **Jenis Huruf (*Font*)** | **Arial** | **Arial** | Wajib seragam di seluruh paragraf dan tabel |
| **Ukuran Huruf (*Size*)** | **11 pt** (Isi, Heading, & Tabel) | **11 pt** (Isi & Tabel Matriks) | Ditjen Bangda Gold Standard 2026 |
| **Spasi Baris** | **1.06 ($254\text{ dxa}$)** | **Single (1.0)** untuk tabel | Proporsional, rapi, dan terkunci pas 1 halaman |
| **Indentasi Paragraf** | First line **$24.0\text{ pt}$** ($0.85\text{ cm}$) | First line **$24.0\text{ pt}$** | Format lekuk alinea baku |
| **Butir Daftar (*List*)** | Left **$23.8\text{ pt}$**, Hanging **$-23.8\text{ pt}$** | - | Format butir berpenomoran Word |
| **Jarak Paragraf (*Spacing*)**| Space after **$6.0\text{ pt}$** ($2.0\text{ pt}$ penutup) | Space after **$6.0\text{ pt}$** | Spasi antar alinea tanpa baris kosong berlebih |
| **Kop Surat Vektor** | Logo Garuda Emas + Garis Ganda | - | **Wajib dipertahankan** (`<w:drawing>`), dilarang dihapus |

---

## 🏛️ 3. Matriks Perbandingan Taksonomi Tiap Tier

| Elemen Anatomi | Tier 1: PUU $\to$ Sesditjen | Tier 2: Sesditjen $\to$ Dirjen | Tier 3: Dirjen $\to$ Sekjen / Biro Hukum |
| :--- | :--- | :--- | :--- |
| **Jenis Naskah** | Nota Dinas Intern | Nota Dinas Intern | Surat Dinas Resmi (Keluar) |
| **Kop Naskah** | Kop Ditjen Bina Bangda | Kop Ditjen Bina Bangda | Kop Ditjen Bina Bangda |
| **Kode Klasifikasi** | `{KODE}/      /PUU` | `{KODE}/      /Set/Bangda` | `{KODE}/      /Bangda` |
| **Pejabat Pengirim** | Analis Hukum Ahli Madya | Sekretaris Ditjen | Direktur Jenderal |
| **Pejabat Tujuan** | Sekretaris Ditjen | Dirjen Bina Bangda | Yth. Sekretaris Jenderal |
| **Tembusan** | `-` | `-` | 1. Menteri Dalam Negeri (sebagai laporan);<br>2. Direktur Jenderal Bina Pembangunan Daerah (sebagai pertinggal). |
| **Sifat Surat** | Segera / Sangat Segera | Segera / Sangat Segera | Biasa |
| **Lampiran** | Satu berkas | Satu berkas | Satu berkas |
| **Paragraf Pembuka** | Rujukan Disposisi Sesditjen atas surat pimpinan/Dirjen | Rujukan Disposisi Dirjen (No. Agenda) atas surat mandat/Biro Hukum | Rujukan Surat Edaran / Surat Permohonan Laporan dari Sekjen/Biro Hukum |
| **Substansi Isi** | Memaparkan detail teknis penelusuran arsip, verifikasi, dan penyusunan draf | Memaparkan hasil eksekutif atas nama wewenang Sekretariat Ditjen (*no internal kitchen*) | Memaparkan kepatuhan regulasi, ringkasan eksekutif, dan poin-poin naskah yang dilaporkan |
| **Permohonan Aksi** | Mohon perkenan tanda tangan ND Sesditjen ke Dirjen | Mohon perkenan tanda tangan Surat Dinas Dirjen ke Sekjen | Mohon perkenan penerimaan laporan dan arahan tindak lanjut |
| **Blok Tanda Tangan** | Analis Hukum Ahli Madya,<br>`Lady Diana Handayani, MH`<br>Pembina Tk. I (IV/b)<br>NIP ... | Sekretaris Ditjen Bina Bangda,<br>`Drs. Maddaremmeng, M.Si`<br>Pembina Utama Madya (IV/d)<br>NIP ... | Direktur Jenderal<br>Bina Pembangunan Daerah,<br><br>`Dr. Ir. Restuardy Daud, M.Sc.`<br>*(TANPA gelar CGRE, TANPA pangkat, TANPA NIP, Regular/No Bold)* |

---

## 📝 4. Panduan Redaksional Baku per Tier

### A. Tier 1 (ND Koordinator Bagian PUU ke Sesditjen)
* **Tabel Header (8 Baris $\times$ 3 Kolom Borderless):**
  * `Yth.` : `Sekretaris Ditjen Bina Pembangunan Daerah`
  * `Dari` : `Analis Hukum Ahli Madya`
  * `Tembusan` : `-`
  * `Tanggal` : `[Tanggal Naskah]`
  * `Nomor` : `{KODE_DEFINITIF}/        /PUU` *(misal: `100.4.3/        /PUU` untuk Keputusan/Peraturan Menteri, `100.4.2.1` untuk RUU, `100.4.4.1` untuk SE Menteri)*
  * `Sifat` : `Segera`
  * `Lampiran` : `Satu berkas`
  * `Hal` : **Penyampaian Laporan Hasil Penelusuran dan Konsep Nota Dinas Sekretaris Ditjen kepada Direktur Jenderal perihal ...**
* **Paragraf Pembuka:**
  *"Menindaklanjuti lembar disposisi Sekretaris Ditjen tanggal ... (Nomor Agenda: ...) atas arahan disposisi Direktur Jenderal ..., dengan hormat kami laporkan hal-hal sebagai berikut:"*
* **Batang Tubuh:**
  Menyajikan rincian proses teknis penelusuran arsip, digitalisasi berkas, pengecekan keabsahan tanda tangan, dan rekapitulasi data.
* **Permohonan Perkenan:**
  *"Berkenan dengan hal tersebut, bersama ini kami sampaikan konsep Nota Dinas Sekretaris Ditjen yang ditujukan kepada Direktur Jenderal untuk mohon perkenan tanda tangan, serta konsep Surat Direktur Jenderal kepada Sekretaris Jenderal untuk paraf koordinasi."*

---

### B. Tier 2 (ND Sesditjen ke Dirjen)
* **Tabel Header (8 Baris $\times$ 3 Kolom Borderless):**
  * `Yth.` : `Dirjen Bina Pembangunan Daerah`
  * `Dari` : `Sekretaris Ditjen Bina Pembangunan Daerah`
  * `Tembusan` : `-`
  * `Tanggal` : `[Tanggal Naskah]`
  * `Nomor` : `{KODE_DEFINITIF}/        /Set/Bangda` *(mengikuti {KODE_DEFINITIF} produk hukum yang sama dengan Tier 1, misal: `100.4.3/        /Set/Bangda`)*
  * `Sifat` : `Segera`
  * `Lampiran` : `Satu berkas`
  * `Hal` : **Penyampaian Laporan Inventarisasi Produk Hukum/Kebijakan Pejabat Pimpinan Tinggi Madya dan Konsep Surat Direktur Jenderal kepada Sekretaris Jenderal Kementerian Dalam Negeri**
* **Paragraf Pembuka:**
  *"Menindaklanjuti arahan Disposisi Direktur Jenderal tanggal ... (Nomor Agenda: .../L) atas Surat Kepala Biro Hukum Kementerian Dalam Negeri Nomor ... perihal ..., dengan hormat dilaporkan kepada Dirjen beberapa hal sebagai berikut:"*
* **Batang Tubuh (Prinsip Wewenang Kelembagaan):**
  *"Sekretariat Direktorat Jenderal telah melakukan inventarisasi dan penataan terhadap seluruh produk hukum dan dokumen kebijakan yang diterbitkan oleh Pejabat Pimpinan Tinggi Madya di lingkungan Ditjen Bina Bangda kurun waktu ... s.d. ..., dengan ringkasan sebagai berikut: ..."*
* **Permohonan Perkenan:**
  *"Berkenaan dengan hal tersebut, terlampir kami sampaikan Konsep Surat Direktur Jenderal Bina Pembangunan Daerah yang ditujukan kepada Sekretaris Jenderal Kementerian Dalam Negeri perihal Laporan Inventarisasi Produk Hukum dan Kebijakan Pejabat Pimpinan Tinggi Madya beserta matriks lampirannya, untuk mohon perkenan Dirjen menandatangani."*

---

### C. Tier 3 (Surat Dinas Resmi Dirjen ke Sekjen / Biro Hukum - Gold Standard)
* **Tabel Header (5 Baris $\times$ 4 Kolom Borderless):**
  * Baris 0: `Nomor` | `:` | `{KODE_DEFINITIF}/        /Bangda` | `Jakarta,   November 2026` (rata kanan)
  * Baris 1: `Sifat` | `:` | `Biasa` | *(kosong)*
  * Baris 2: `Lampiran` | `:` | `Satu berkas` | *(kosong)*
  * Baris 3: `Hal` | `:` | *(Merge Col 2 & 3)*: **Penyampaian Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Ditjen Bina Bangda**
  * Baris 4: *(Merge Col 0, 1, 2)*: `Yth. Sekretaris Jenderal` | *(kosong)*
* **Paragraf Pembuka:**
  *"Sehubungan dengan Surat Edaran Menteri Dalam Negeri Nomor 100.4/8038/SJ tanggal 15 Oktober 2026 perihal Tertib Pembentukan Peraturan Menteri Dalam Negeri, Keputusan Menteri Dalam Negeri, Surat Edaran Menteri Dalam Negeri, dan Naskah Dinas Lainnya di Lingkungan Kementerian Dalam Negeri serta Surat Kepala Biro Hukum Nomor 100.4/8365/SJ tanggal 20 Oktober 2026 hal dimaksud, dengan hormat dilaporkan beberapa hal sebagai berikut:"*
* **Batang Tubuh (Pola Butir Terindentasi Baku):**
  * **Butir 1:** *"Direktorat Jenderal Bina Pembangunan Daerah berkomitmen penuh menegakkan tertib tata naskah dinas dan standardisasi bentuk produk hukum sesuai ketentuan Permendagri Nomor 1 Tahun 2023, serta telah melakukan penelusuran, inventarisasi, dan penataan menyeluruh terhadap seluruh dokumen kebijakan dan produk hukum yang diterbitkan oleh Pejabat Pimpinan Tinggi Madya kurun waktu tahun 2020 sampai dengan tahun 2026."*
  * **Butir 2:** *"Hasil inventarisasi sebagaimana dimaksud pada angka 1 (satu), telah diidentifikasi dan diverifikasi keabsahannya sebanyak 55 (lima puluh lima) dokumen kebijakan yang telah tertata ke dalam pangkalan data naskah dinas Ditjen Bina Pembangunan Daerah, dengan rincian: Tahun 2026 (34 dokumen), Tahun 2025 (1 dokumen), Tahun 2022 (2 dokumen), Tahun 2021 (2 dokumen), dan Tahun 2020 (16 dokumen)."*
* **Paragraf Penghubung:**
  *"Berkenaan dengan hal tersebut, apabila Sekretaris Jenderal tidak berpendapat lain, terlampir disampaikan Laporan Inventarisasi dan Matriks Rekapitulasi 55 Berkas Produk Hukum/Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Ditjen Bina Bangda untuk menjadi periksa."*
* **Paragraf Penutup:**
  *"Demikian dilaporkan dan mohon arahan Sekretaris Jenderal lebih lanjut."*
* **Blok Tanda Tangan Dirjen (Halaman 1):**
  * Posisi: Indentasi kiri $3.8\text{ inci}$ ($273.6\text{ pt}$ / $5472\text{ dxa}$), rata kiri.
  * Jabatan: `Direktur Jenderal\nBina Pembangunan Daerah,` (Regular / Tidak Bold).
  * Jarak tanda tangan: Space after $28\text{ pt}$ ($560\text{ dxa}$).
  * Nama: `Dr. Ir. Restuardy Daud, M.Sc.` (Regular / Tidak Bold, TANPA `, CGRE`, TANPA pangkat, TANPA NIP).
* **Tembusan Resmi (Halaman 1):**
  * `Tembusan:` (Bold, Arial 10 pt)
  * `1. Menteri Dalam Negeri (sebagai laporan);` (Indent kiri 12 pt)
  * `2. Direktur Jenderal Bina Pembangunan Daerah (sebagai pertinggal).` (Indent kiri 12 pt)
* **Lampiran Matriks Rekapitulasi (Halaman 2 s.d. 6):**
  * Skema: **5 Kolom** (`No.`, `Nomor Naskah`, `Tanggal`, `Perihal Kebijakan`, `Tautan`).
  * Style: `TableGridLight` dengan `cantSplit`.
  * Tautan: Native Word Hyperlink aktif `Buka Berkas` berwarna biru bergaris bawah.
  * Tanda Tangan Penutup: Identik dengan tanda tangan surat di akhir Halaman 6.

---

## 🛠️ 5. Prosedur Pembuatan File DOCX Melalui Script

Untuk mempertahankan keutuhan kop surat vektor dan format tabel borderless, gunakan utilitas Python berbasis `python-docx`:
1. **Load Template Master:** Gunakan `storage/templates/naskah_dinas/nota_dinas/master_nd_sesditjen_ke_dirjen.docx` sebagai basis objek drawing.
2. **Pengisian Tabel Atribut:** Ganti nilai cell pada baris ke-0 s.d. ke-7 tanpa menghapus struktur cell XML.
3. **Penyisipan Paragraf:** Tambahkan paragraf batang tubuh dengan style Arial 12pt, 1.15 spacing, justify, dan first-line indent 36pt.
4. **Penyusunan Tabel Lampiran (Tier 3):** Gunakan tabel bergaris tepi tipis dengan header abu-abu `#F2F2F2` font Arial 10pt.
5. **Output Path:** Selalu simpan file luaran ke direktori terisolasi: `storage/naskah_dinas_output/`.


> **ATURAN WAJIB SAPAAN:** DILARANG menggunakan kata sapaan `"Bapak"`, `"Ibu"`, atau `"Saudara"` baik pada tabel atribut (`Yth.`, `Dari`, `Tembusan`) maupun di seluruh batang tubuh dan penutup Nota Dinas/Surat Dinas. Gunakan langsung nama jabatan secara lugas.
>
> **PRINSIP PROGRESI SUBSTANSI ANTAR-TIER (ANTI-DUPLIKASI):**
> DILARANG menyalin ulang (*copy-paste* identik) butir latar belakang teknis dari Nota Dinas unit pengusul ke Tier 1 dan Tier 2. Setiap tier wajib memiliki kemajuan logika substansi (*progressive value-add*):
> - **Tier 1 (`Analis Hukum Ahli Madya` $\to$ `Sekretaris Ditjen`)**: Memaparkan **hasil telaah hukum dan verifikasi *legal drafting*** atas disposisi pimpinan (ketepatan dasar pengusulan, struktur konsiderans *Menimbang*/*Mengingat*, rumusan batang tubuh diktum/pasal, keselarasan lampiran/notasi, serta pendelegasian kewenangan penandatanganan).
> - **Tier 2 (`Sekretaris Ditjen` $\to$ `Direktur Jenderal`)**: Memaparkan **ringkasan eksekutif kebijakan dan *Quality Assurance* kelembagaan Sekretariat Ditjen** (urgensi strategis & cakupan penetapan, pokok-pokok muatan pengaturan produk hukum, serta pernyataan bahwa naskah telah dicermati/diharmonisasi bersama unit pengusul dan dibubuhkan paraf koordinasi).
>
> **ATURAN WAJIB KODEFIKASI PENOMORAN BERBASIS DATABASE (PERMENDAGRI 83/2022):**
> 1. **Dilarang Menetapkan Kodefikasi Statis**: Kode klasifikasi nomor surat (`{KODE}`) **TIDAK BOLEH** diasumsikan statis untuk suatu unit kerja (misal: Bagian PUU bukan selamanya satu kode tetap), melainkan **WAJIB MENGIKUTI JENIS PRODUK HUKUM ATAU SUBSTANSI TRANSAKSI YANG SEDANG DIBUAT**.
> 2. **Otoritas Database**: Setiap agen penyusun naskah dinas wajib memverifikasi kode pada database resmi Permendagri No. 83 Tahun 2022 (`storage/admin_data/kodefikasi/kodefikasi_arsip_full.json` atau tool `lookup_kode_klasifikasi_surat`).
> 3. **Logika Kodefikasi Produk Hukum Utama**:
>    - **`100.4.3`** : Peraturan / Keputusan Menteri (Kepmendagri / Permendagri), termasuk rancangan, telaahan hukum, dan naskah dinas pengantar/kaskadenya.
>    - **`100.4.2.1`** : Rancangan Undang-Undang (RUU) / Perppu.
>    - **`100.4.2.2`** : Rancangan Peraturan Pemerintah (RPP).
>    - **`100.4.2.3`** : Rancangan Peraturan / Keputusan / Instruksi Presiden (RPerpres / RKeppres / RInpres).
>    - **`100.4.2.4`** : Rancangan Peraturan Daerah (Ranperda / Rapergub / evaluasi Perda).
>    - **`100.4.4.1`** : Instruksi / Surat Edaran Menteri (Inmen / SE Menteri).
>    - **`100.4.4.2`** : Instruksi / Surat Edaran Eselon I / II.
>    - **`100.4.6`** : Standar / Pedoman / Prosedur Kerja / Petunjuk Teknis.
>    - **`100.4.7.1`** : Nota Kesepahaman (MoU) / Perjanjian Kerja Sama (PKS) Dalam Negeri.
>    - **`000.1.5`** : Rapat Pimpinan / Laporan Hasil Rapat / Notula.
> 4. **Keseragaman Rantai Kaskade**: Kode klasifikasi hasil penelusuran database diterapkan seragam ke seluruh tingkatan kaskade (`{KODE}/        /PUU` $\to$ `{KODE}/        /Set/Bangda` $\to$ `{KODE}/        /Bangda`).
>
> **TIGA PILAR INTEGRITAS REDAKSI DAN ETIKA BIROKRASI BANGDA (LOGIKA MCP TERVALIDASI):**
> 1. **Eliminasi Istilah Asing (Wajib Padanan Bahasa Indonesia Formal):**
>    - Dilarang keras menggunakan istilah bahasa asing (bahasa Inggris) dalam naskah dinas jika terdapat padanan bahasa Indonesia resmi.
>    - Contoh wajib:
>      * ❌ *Core Business* $\to$ ✔️ **Tugas dan fungsi utama** / **Mandat utama kelembagaan**
>      * ❌ *Single Source of Truth* $\to$ ✔️ **Pangkalan data rujukan tunggal** / **Sumber data tunggal yang sah**
>      * ❌ *Enforceability* $\to$ ✔️ **Daya laku dan daya ikat**
>      * ❌ *Strategic Foresight* $\to$ ✔️ **Pencermatan strategis jangka panjang**
>      * ❌ *Timeline / Milestone* $\to$ ✔️ **Jadwal pelaksanaan / Tahapan capaian**
>      * ❌ *Outcome / Output* $\to$ ✔️ **Sasaran hasil / Keluaran**
> 2. **Bahasa Birokrasi Formal yang Lugas, Predikatif, dan Bebas Tanda Kurung:**
>    - Kalimat wajib disusun mengalir, predikatif, dan taat tata bahasa Indonesia baku (S-P-O-K).
>    - Dilarang membuat judul/pointer berpola kamus *"Frasa/Label: Kalimat Penjelasan"*.
>    - Dilarang menggunakan tanda kurung untuk penjelas yang bukan singkatan resmi atau ejaan angka berulang (`2 (dua)`).
> 3. **Etika Kesantunan Berjenjang Kedinasan (Anti-Mendikte Pimpinan):**
>    - Hubungan naskah dari pejabat subordinat/fungsional (Tier 1) kepada pimpinan (Sekretaris Ditjen / Direktur Jenderal) wajib menjunjung tinggi etika kedinasan aparatur sipil negara.
>    - ❌ *DILARANG KERAS:* Menggunakan formula bernada mendikte atasan, seperti *"Disarankan kepada Sekretaris Direktorat Jenderal..."*, *"Diusulkan agar Direktur Jenderal..."*, atau *"Hendaknya pimpinan menindaklanjuti..."*.
>    - ✔️ *WAJIB:* Menggunakan formula permohonan arahan dan penghormatan kedinasan:
>      * *"Sebagai bahan pertimbangan, mohon perkenan petunjuk dan arahan Sekretaris Direktorat Jenderal lebih lanjut..."*
>      * *"Kiranya Sekretaris Direktorat Jenderal berkenan memberikan arahan kepada Bagian Perencanaan untuk..."*
>      * *"Disampaikan untuk menjadi periksa dan mohon perkenan tanda tangan Direktur Jenderal."*
>
> **LARANGAN POINTER BERKONSEP "FRASA: KALIMAT" (ANTI TITIK DUA PSEUDO-LABEL):**
> Di lingkungan Ditjen Bina Pembangunan Daerah, penulisan butir/pointer naratif **TIDAK MENGENAL** konstruksi kamus *"Frasa/Label: Kalimat Penjelasan"*.
> - ❌ *DILARANG:* `Diktum KESATU: Menetapkan pemberlakuan...`
> - ✔️ *WAJIB:* `Diktum KESATU menetapkan pemberlakuan...`
> - ❌ *DILARANG:* `Dimensi Keselarasan Dokumen Perencanaan (Bobot 40%): Menilai keterpaduan...`
> - ✔️ *WAJIB:* `Dimensi keselarasan dokumen perencanaan dengan bobot 40 persen menilai keterpaduan...`
> - ❌ *DILARANG:* `Pendelegasian Kewenangan: Rancangan keputusan dirumuskan untuk ditandatangani...`
> - ✔️ *WAJIB:* `Rancangan keputusan dirumuskan untuk ditandatangani oleh Direktur Jenderal Bina Pembangunan Daerah atas nama Menteri Dalam Negeri...`
> Setiap pointer wajib dirumuskan sebagai kalimat birokrasi utuh yang mengalir, predikatif, dan taat kaidah bahasa Indonesia yang baik dan benar.
>
> **HINDARI PENGGUNAAN TANDA KURUNG "(KATA-KATA)" BERLEBIHAN:**
> Naskah dinas Ditjen Bina Bangda menghindari penumpukan tanda kurung yang tidak perlu:
> 1. **Dilarang Ejaan Angka Ganda Berkurung**: Jangan menulis `angka 2 (dua)` atau `5 (lima) Diktum`. Tulis langsung `angka 2` atau `lima Diktum`.
> 2. **Hindari Kurung Singkatan Berulang**: Hindari menulis singkatan dalam tanda kurung berulang-ulang seperti `(IPPD)`, `(ITKPDN)`, `(Binwas)`, `(outcome)`, `(APBN)`, `(a.n. Menteri Dalam Negeri)`. Ungkapkan secara wajar dalam teks naratif (misal: `atas nama Menteri Dalam Negeri`, `sasaran hasil`, `Anggaran Pendapatan dan Belanja Negara`).
> 3. **Hindari Kurung Bobot/Waktu**: Jangan menulis `(bobot sub 15%)` atau `(paling lambat 30 Juni tahun n-1)`. Tulis mengalir: `dengan bobot 15 persen` atau `paling lambat tanggal 30 Juni tahun sebelumnya`.
>
> **PATOKAN MASTER TEMPLATE TELAAHAN RESMI (GOLD STANDARD 2026):**
> Template kanonik untuk nota dinas dan lampiran telaahan adalah:
> `storage/templates/naskah_dinas/nota_dinas/master_nd_telaahan_gold_standard_2026.docx`
> Menggunakan font **Arial 12 pt seragam** untuk seluruh bagian (Tabel Atribut, Body Nota Dinas, Blok Autentikasi Tanda Tangan, dan Isi Lampiran), format multilevel list Word native (`w:numPr`), margin kiri 2.5 cm, kanan 2.0 cm, atas 2.54 cm, bawah 1.0 cm, serta membuang huruf tebal (bold) pada isi narasi dan butir pointer.
>
> **STANDAR INDENTASI & TABEL METADATA (ATURAN KHUSUS):**
> 1. **Tabel Metadata/Atribut Nota Dinas:**
>    - Jarak baris wajib dipertahankan **1.0 (single spacing)**.
>    - Spasi sebelum dan sesudah paragraf wajib **0 pt** (`space_before = 0 pt`, `space_after = 0 pt`).
> 2. **Body Surat Point Numbering 1 Digit (di bawah angka 10):**
>    - Pengaturan indentasi wajib menggunakan **Hanging Indent 0.59 cm** (`left_indent = 0.59 cm`, `first_line_indent = -0.59 cm`).
>    - Angka numbering (1., 2., dst.) berada rata kiri pada batas margin, dan baris teks berikutnya berjejer sejajar pada posisi 0.59 cm.
>
> **PROTOKOL LAYOUT DUA SKENARIO (SKENARIO A VS SKENARIO B):**
> 1. **Skenario A (Naskah Muat 1 Halaman):**
>    - Diprioritaskan jika substansi naskah memungkinkan termuat penuh dalam 1 halaman.
>    - Spasi baris efisien (1.02 – 1.06) dengan space after 2–3.5 pt dan space before 0 pt.
>    - Seluruh naskah, penutup, dan blok tanda tangan terkunci pas di Halaman 1.
> 2. **Skenario B (Naskah Terpaksa Multi-Halaman / 2 Halaman):**
>    - Digunakan jika dengan terpaksa teks/tanda tangan tumpah ke halaman berikutnya.
>    - Line spacing direlaksasi menjadi **1.15**.
>    - Jarak antar-paragraf diatur menjadi: **Space Before 6 pt dan Space After 2 pt**.
>    - **[INVARIANT WAJIB] Dilarang Tanda Tangan Yatim (*Anti-Orphan Signature*):** Blok tanda tangan **DILARANG BERDIRI SENDIRI** di halaman kedua. **Wajib menyertakan minimal Paragraf Penutup** (*"Demikian dilaporkan, mohon petunjuk dan arahan lebih lanjut."*) atau paragraf permohonan ke Halaman 2 mendampingi tanda tangan. Halaman lampiran telaahan dimulai pada halaman berikutnya setelah naskah dinas selesai.
>
> **KALIBRASI REDAKSIONAL ADMIN PERSURATAN SEKRETARIS DITJEN & QA SURAT KEPUTUSAN (19 NOV 2026):**
> 1. **Gaya Kalimat Aktif Hormat & Sapaan Dirjen:**
>    - Gunakan `dengan hormat kami laporkan hal-hal sebagai berikut:` dan `Demikian kami laporkan dan mohon arahan ... lebih lanjut.`.
>    - Pada Nota Dinas Tier 2 (`Sekretaris -> Direktur Jenderal`), gunakan `Yth. : Bapak Direktur Jenderal Bina Pembangunan Daerah` dan `...mohon arahan Bapak Direktur Jenderal lebih lanjut.`.
> 2. **Ekspansi Singkatan & Bahasa Indonesia Didahulukan:**
>    - Perluas singkatan teknis di naskah pimpinan (misal: `SSK` → `Strategi Sanitasi Kabupaten/Kota`, `Pokja` → `Kelompok Kerja`, `Sekretariat Direktorat Jenderal` → `Sekretariat Direktorat Jenderal Bina Pembangunan Daerah`).
>    - Istilah asing/singkatan teknis didahulukan padanan Bahasa Indonesia-nya, misal: `Studi Penilaian Risiko Kesehatan Lingkungan (Environmental Health Risk Assessment)`.
>    - Hilangkan notasi teknis lampiran (`(*)`, `(**)`, dst.) dari ringkasan Nota Dinas ke pimpinan.
>    - Sertakan `Hal ...` secara lengkap saat merujuk surat eksternal, dan gunakan huruf kecil `kabupaten/kota` jika tidak diikuti nama daerah tertentu.
> 3. **Checklist QA Surat Keputusan (SK):**
>    - Pastikan urutan Diktum berurut tanpa loncatan (`KESATU`, `KEDUA`, `KETIGA`, `KEEMPAT`, `KELIMA`).
>    - Rapikan tanda titik dua tanpa spasi sebelumnya (`NOMOR:`, `tahapan:`, `tugas:`).
>    - Pastikan konsistensi tanda baca konsiderans (`;`, `; dan` pada butir kedua terakhir, `.` pada butir terakhir) dan ejaan baku (`Undang-Undang`, `sebagai`, `di kemudian hari`, `Eselon I`, `Direktorat Jenderal`).
>    - Pastikan judul Lampiran identik dengan judul SK dan daftar keanggotaan diurutkan berdasarkan senioritas pangkat/golongan.
