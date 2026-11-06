---
name: nd-kaskade-pelaporan
description: >-
  Standar Operasional Prosedur (SOP) dan Generator Paket Naskah Dinas Kaskade 3-Tier
  (Tier 1 PUU ke Sesditjen, Tier 2 Sesditjen ke Dirjen, Tier 3 Dirjen ke Sekjen/Menteri/KL)
  dalam rangka tindak lanjut regulasi, inventarisasi produk hukum, dan pelaporan eksekutif
  di lingkungan Ditjen Bina Pembangunan Daerah Kemendagri. Gunakan saat pengguna meminta
  "buat kaskade nota dinas", "paket 3 naskah dinas", "tindak lanjut SE menteri",
  "laporan inventarisasi ke sekjen", "nd sesditjen ke dirjen", "surat dirjen ke sekjen",
  atau penugasan pelaporan berjenjang internal ke eksternal.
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

## 📐 2. Spesifikasi Tipografi & Tata Letak Halaman (Page Setup)

Seluruh dokumen yang dihasilkan wajib mematuhi parameter baku:

| Parameter | Ukuran Baku Permendagri 1/2023 | Keterangan Implementasi |
| :--- | :---: | :--- |
| **Ukuran Kertas** | **A4** ($21.0\text{ cm} \times 29.7\text{ cm}$) | Standar seluruh naskah dinas pemerintahan |
| **Margin Atas (*Top*)** | **$2.0\text{ cm}$** | Berjarak 2 spasi di bawah garis penutup kop dinas |
| **Margin Bawah (*Bottom*)**| **$1.5\text{ cm}$** | Standar Ditjen Bangda untuk efisiensi blok tanda tangan |
| **Margin Kiri (*Left*)** | **$2.5\text{ cm}$** | Standar penjilidan/lubang binder arsip dinas |
| **Margin Kanan (*Right*)** | **$2.0\text{ cm}$** | Standar tepi kanan naskah dinas |
| **Jenis Huruf (*Font*)** | **Arial** | Wajib seragam di seluruh paragraf dan tabel |
| **Ukuran Huruf (*Size*)** | **12 pt** (Isi & Heading), **14 pt** (Judul ND/Surat), **10-11 pt** (Tabel) |
| **Spasi Baris** | **1.15 line spacing** untuk isi; **Single (1.0)** untuk tabel header |
| **Kop Surat Vektor** | Logo Garuda Emas + Garis Ganda | **Wajib dipertahankan** (`<w:drawing>`), dilarang dihapus |

---

## 🏛️ 3. Matriks Perbandingan Taksonomi Tiap Tier

| Elemen Anatomi | Tier 1: PUU $\to$ Sesditjen | Tier 2: Sesditjen $\to$ Dirjen | Tier 3: Dirjen $\to$ Sekjen / Biro Hukum |
| :--- | :--- | :--- | :--- |
| **Jenis Naskah** | Nota Dinas Intern | Nota Dinas Intern | Surat Dinas Resmi (Keluar) |
| **Kop Naskah** | Kop Ditjen Bina Bangda | Kop Ditjen Bina Bangda | Kop Ditjen Bina Bangda |
| **Kode Klasifikasi** | `100.4.4.1/      /PUU` | `100.4.2/      /Set/Bangda` | `100.4/      /Bangda` |
| **Pejabat Pengirim** | Analis Hukum Ahli Madya | Sekretaris Ditjen | Direktur Jenderal |
| **Pejabat Tujuan** | Bapak Sekretaris Ditjen | Bapak Dirjen Bina Bangda | Bapak Sekretaris Jenderal Kemendagri c.q. Kepala Biro Hukum |
| **Tembusan** | `-` | `-` | 1. Bapak Menteri Dalam Negeri (sebagai laporan);<br>2. Bapak Dirjen Bina Bangda. |
| **Sifat Surat** | Segera / Sangat Segera | Segera / Sangat Segera | Segera |
| **Lampiran** | Satu berkas | Satu berkas | Satu berkas |
| **Paragraf Pembuka** | Rujukan Disposisi Sesditjen atas surat pimpinan/Dirjen | Rujukan Disposisi Dirjen (No. Agenda) atas surat mandat/Biro Hukum | Rujukan Surat Edaran / Surat Permohonan Laporan dari Sekjen/Biro Hukum |
| **Substansi Isi** | Memaparkan detail teknis penelusuran arsip, verifikasi, dan penyusunan draf | Memaparkan hasil eksekutif atas nama wewenang Sekretariat Ditjen (*no internal kitchen*) | Memaparkan kepatuhan regulasi, ringkasan eksekutif, dan poin-poin naskah yang dilaporkan |
| **Permohonan Aksi** | Mohon perkenan tanda tangan ND Sesditjen ke Dirjen | Mohon perkenan tanda tangan Surat Dinas Dirjen ke Sekjen | Mohon perkenan penerimaan laporan dan arahan tindak lanjut |
| **Blok Tanda Tangan** | Analis Hukum Ahli Madya,<br>`Lady Diana Handayani, MH`<br>Pembina Tk. I (IV/b) | Sekretaris Ditjen Bina Bangda,<br>`Drs. Maddaremmeng, M.Si`<br>Pembina Utama Madya (IV/d) | Direktur Jenderal Bina Bangda,<br>`Dr. Ir. Restuardy Daud, M.Sc., CGRE`<br>Pembina Utama (IV/e) |

---

## 📝 4. Panduan Redaksional Baku per Tier

### A. Tier 1 (ND Koordinator Bagian PUU ke Sesditjen)
* **Tabel Header (8 Baris $\times$ 3 Kolom Borderless):**
  * `Yth.` : `Bapak Sekretaris Ditjen Bina Pembangunan Daerah`
  * `Dari` : `Analis Hukum Ahli Madya`
  * `Tembusan` : `-`
  * `Tanggal` : `[Tanggal Naskah]`
  * `Nomor` : `100.4.4.1/        /PUU`
  * `Sifat` : `Segera`
  * `Lampiran` : `Satu berkas`
  * `Hal` : **Penyampaian Laporan Hasil Penelusuran dan Konsep Nota Dinas Sekretaris Ditjen kepada Direktur Jenderal perihal ...**
* **Paragraf Pembuka:**
  *"Menindaklanjuti lembar disposisi Bapak Sekretaris Ditjen tanggal ... (Nomor Agenda: ...) atas arahan disposisi Bapak Direktur Jenderal ..., dengan hormat kami laporkan hal-hal sebagai berikut:"*
* **Batang Tubuh:**
  Menyajikan rincian proses teknis penelusuran arsip, digitalisasi berkas, pengecekan keabsahan tanda tangan, dan rekapitulasi data.
* **Permohonan Perkenan:**
  *"Berkenan dengan hal tersebut, bersama ini kami sampaikan konsep Nota Dinas Bapak Sekretaris Ditjen yang ditujukan kepada Bapak Direktur Jenderal untuk mohon perkenan tanda tangan, serta konsep Surat Direktur Jenderal kepada Sekretaris Jenderal untuk paraf koordinasi."*

---

### B. Tier 2 (ND Sesditjen ke Dirjen)
* **Tabel Header (8 Baris $\times$ 3 Kolom Borderless):**
  * `Yth.` : `Bapak Dirjen Bina Pembangunan Daerah`
  * `Dari` : `Sekretaris Ditjen Bina Pembangunan Daerah`
  * `Tembusan` : `-`
  * `Tanggal` : `[Tanggal Naskah]`
  * `Nomor` : `100.4.2/        /Set/Bangda`
  * `Sifat` : `Segera`
  * `Lampiran` : `Satu berkas`
  * `Hal` : **Penyampaian Laporan Inventarisasi Produk Hukum/Kebijakan Pejabat Pimpinan Tinggi Madya dan Konsep Surat Direktur Jenderal kepada Sekretaris Jenderal Kementerian Dalam Negeri**
* **Paragraf Pembuka:**
  *"Menindaklanjuti arahan Disposisi Bapak Direktur Jenderal tanggal ... (Nomor Agenda: .../L) atas Surat Kepala Biro Hukum Kementerian Dalam Negeri Nomor ... perihal ..., dengan hormat dilaporkan kepada Bapak Dirjen beberapa hal sebagai berikut:"*
* **Batang Tubuh (Prinsip Wewenang Kelembagaan):**
  *"Sekretariat Direktorat Jenderal telah melakukan inventarisasi dan penataan terhadap seluruh produk hukum dan dokumen kebijakan yang diterbitkan oleh Pejabat Pimpinan Tinggi Madya di lingkungan Ditjen Bina Bangda kurun waktu ... s.d. ..., dengan ringkasan sebagai berikut: ..."*
* **Permohonan Perkenan:**
  *"Berkenaan dengan hal tersebut, terlampir kami sampaikan Konsep Surat Direktur Jenderal Bina Pembangunan Daerah yang ditujukan kepada Sekretaris Jenderal Kementerian Dalam Negeri perihal Laporan Inventarisasi Produk Hukum dan Kebijakan Pejabat Pimpinan Tinggi Madya beserta matriks lampirannya, untuk mohon perkenan Bapak Dirjen menandatangani."*

---

### C. Tier 3 (Surat Dinas Resmi Dirjen ke Sekjen / Biro Hukum)
* **Kepala Surat Dinas Resmi:**
  * Sisi Kiri:
    * `Nomor` : `100.4/        /Bangda`
    * `Sifat` : `Segera`
    * `Lampiran` : `Satu berkas`
    * `Hal` : **Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Direktorat Jenderal Bina Pembangunan Daerah**
  * Sisi Kanan:
    * Tanggal surat: `Jakarta,    November 2026`
    * Alamat Tujuan:
      ```text
      Yth.
      Sekretaris Jenderal Kementerian Dalam Negeri
      c.q. Kepala Biro Hukum
      di
          Jakarta
      ```
* **Paragraf Pembuka:**
  *"Berkenaan dengan Surat Edaran Menteri Dalam Negeri Nomor 100.4/8038/SJ tanggal 15 Oktober 2026 perihal Tertib Pembentukan Peraturan Menteri Dalam Negeri, Keputusan Menteri Dalam Negeri, Surat Edaran Menteri Dalam Negeri, dan Naskah Dinas Lainnya di Lingkungan Kementerian Dalam Negeri, serta menindaklanjuti Surat Kepala Biro Hukum Nomor 100.4/8365/SJ tanggal 20 Oktober 2026, bersama ini dengan hormat disampaikan laporan inventarisasi produk hukum dan dokumen kebijakan di lingkungan Direktorat Jenderal Bina Pembangunan Daerah sebagai berikut:"*
* **Batang Tubuh:**
  1. Komitmen Ditjen Bina Bangda dalam menegakkan tertib tata naskah dinas sesuai Permendagri No. 1 Tahun 2023.
  2. Rekapitulasi jumlah dokumen yang telah diidentifikasi dan ditata ke dalam database (menyebutkan total dokumen dan sebaran tahun).
  3. Klasifikasi bentuk naskah (Surat Edaran, Keputusan, Surat Dinas Pengaturan Kebijakan).
  4. Penyampaian Matriks Lampiran resmi.
* **Paragraf Penutup:**
  *"Demikian disampaikan untuk menjadi periksa dan bahan kebijakan lebih lanjut. Atas perhatian dan kerja sama yang baik, diucapkan terima kasih."*
* **Tembusan Resmi:**
  1. Menteri Dalam Negeri (sebagai laporan);
  2. Direktur Jenderal Bina Pembangunan Daerah (sebagai pertinggal).

---

## 🛠️ 5. Prosedur Pembuatan File DOCX Melalui Script

Untuk mempertahankan keutuhan kop surat vektor dan format tabel borderless, gunakan utilitas Python berbasis `python-docx`:
1. **Load Template Master:** Gunakan `storage/templates/naskah_dinas/nota_dinas/master_nd_sesditjen_ke_dirjen.docx` sebagai basis objek drawing.
2. **Pengisian Tabel Atribut:** Ganti nilai cell pada baris ke-0 s.d. ke-7 tanpa menghapus struktur cell XML.
3. **Penyisipan Paragraf:** Tambahkan paragraf batang tubuh dengan style Arial 12pt, 1.15 spacing, justify, dan first-line indent 36pt.
4. **Penyusunan Tabel Lampiran (Tier 3):** Gunakan tabel bergaris tepi tipis dengan header abu-abu `#F2F2F2` font Arial 10pt.
5. **Output Path:** Selalu simpan file luaran ke direktori terisolasi: `storage/naskah_dinas_output/`.
