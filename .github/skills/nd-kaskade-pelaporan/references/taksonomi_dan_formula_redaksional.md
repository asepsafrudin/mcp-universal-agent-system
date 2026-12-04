# 📋 Taksonomi Redaksional & Pola Frasa Baku Kaskade Naskah Dinas

Dokumen ini memuat formula kalimat baku dan panduan pemilihan kata (*diction*) untuk menjaga konsistensi tingkat tinggi dalam penyusunan naskah dinas berjenjang di Ditjen Bina Pembangunan Daerah.

---

## 1. Pemetaan Kode Klasifikasi Arsip Berbasis Database (Permendagri No. 83 Tahun 2022)

Kode klasifikasi naskah dinas **TIDAK BERSIFAT STATIS**, melainkan **WAJIB MENGIKUTI JENIS PRODUK HUKUM / SUBSTANSI KEBIJAKAN** yang sedang diproses sesuai pangkalan data resmi Permendagri No. 83 Tahun 2022 (`storage/admin_data/kodefikasi/kodefikasi_arsip_full.json` atau tool `lookup_kode_klasifikasi_surat`).

### A. Matriks Penentuan Kode Berdasarkan Jenis Produk Hukum

| Jenis Produk Hukum / Kebijakan yang Diproses | Kode Klasifikasi Database | Uraian Resmi Permendagri 83/2022 | Format Nomor Naskah Dinas Bangda |
| :--- | :---: | :--- | :--- |
| **Keputusan Menteri (Kepmendagri) / Peraturan Menteri (Permendagri)** | **`100.4.3`** | *Peraturan/Keputusan Menteri, termasuk rancangan awal sampai dengan rancangan akhir dan telaah hukum.* | • Tier 1 (PUU): `100.4.3/        /PUU`<br>• Tier 2 (Setditjen): `100.4.3/        /Set/Bangda`<br>• Surat Bangda: `100.4.3/        /Bangda`<br>• Registrasi: `100.4.3-[No. Reg] Thn [Tahun]` |
| **Rancangan Undang-Undang (RUU) / Perppu** | **`100.4.2.1`** | *Rancangan Undang-undang atau Perppu, termasuk naskah akademik, rancangan awal s.d. akhir & telaah hukum.* | • Tier 1 (PUU): `100.4.2.1/        /PUU`<br>• Tier 2 (Setditjen): `100.4.2.1/        /Set/Bangda`<br>• Surat Bangda: `100.4.2.1/        /Bangda` |
| **Rancangan Peraturan Pemerintah (RPP)** | **`100.4.2.2`** | *Rancangan Peraturan Pemerintah, termasuk naskah akademik, rancangan awal s.d. akhir & telaah hukum.* | • Tier 1 (PUU): `100.4.2.2/        /PUU`<br>• Tier 2 (Setditjen): `100.4.2.2/        /Set/Bangda`<br>• Surat Bangda: `100.4.2.2/        /Bangda` |
| **Rancangan Perpres / Keppres / Inpres** | **`100.4.2.3`** | *Rancangan Peraturan/Keputusan/Instruksi Presiden, termasuk naskah akademik, rancangan awal s.d. akhir & telaah hukum.* | • Tier 1 (PUU): `100.4.2.3/        /PUU`<br>• Tier 2 (Setditjen): `100.4.2.3/        /Set/Bangda`<br>• Surat Bangda: `100.4.2.3/        /Bangda` |
| **Rancangan Peraturan Daerah (Ranperda / Rapergub)** | **`100.4.2.4`** | *Rancangan Peraturan Daerah, termasuk naskah akademik, rancangan awal s.d. akhir & telaah hukum (evaluasi dokrenda).* | • Tier 1 (PUU): `100.4.2.4/        /PUU`<br>• Tier 2 (Setditjen): `100.4.2.4/        /Set/Bangda`<br>• Surat Bangda: `100.4.2.4/        /Bangda` |
| **Instruksi / Surat Edaran Menteri (Inmen / SE)** | **`100.4.4.1`** | *Instruksi/Surat Edaran Menteri.* | • Tier 1 (PUU): `100.4.4.1/        /PUU`<br>• Tier 2 (Setditjen): `100.4.4.1/        /Set/Bangda`<br>• Surat Bangda: `100.4.4.1/        /Bangda` |
| **Instruksi / Surat Edaran Eselon I & II** | **`100.4.4.2`** | *Instruksi/Surat Edaran Setingkat Eselon I dan II, termasuk rancangan awal s.d. akhir & telaah hukum.* | • Tier 1 (PUU): `100.4.4.2/        /PUU`<br>• Tier 2 (Setditjen): `100.4.4.2/        /Set/Bangda`<br>• Surat Bangda: `100.4.4.2/        /Bangda` |
| **Standar / Pedoman / Juklak / Juknis Non-Regulasi** | **`100.4.6`** | *Standar/Pedoman/Prosedur Kerja/Juklak/Juknis Nasional/Regional/Instansional.* | • Tier 1 (PUU): `100.4.6/        /PUU`<br>• Tier 2 (Setditjen): `100.4.6/        /Set/Bangda`<br>• Surat Bangda: `100.4.6/        /Bangda` |
| **Nota Kesepahaman / MoU / PKS Dalam Negeri** | **`100.4.7.1`** | *Nota kesepahaman / MoU / Kontrak / Perjanjian Kerjasama Dalam Negeri.* | • Tier 1 (PUU): `100.4.7.1/        /PUU`<br>• Tier 2 (Setditjen): `100.4.7.1/        /Set/Bangda`<br>• Surat Bangda: `100.4.7.1/        /Bangda` |
| **Rapat Pimpinan / Laporan Hasil Rapat** | **`000.1.5`** | *Rapat Pimpinan antara lain: Notula / Risalah Rapat / Laporan Rapat.* | • Tier 1 (PUU): `000.1.5/        /PUU`<br>• Tier 2 (Setditjen): `000.1.5/        /Set/Bangda`<br>• Surat Bangda: `000.1.5/        /Bangda` |

### B. Rumus Kaskade Penomoran Bersama (Cascade Numbering Chain)
Untuk setiap paket pelaporan kaskade, kode primer-sekunder-tersier ($KODE$) **wajib seragam** di ketiga tingkat (Tier 1, Tier 2, Tier 3) dengan menyesuaikan akhiran unit penerbit:
$$\text{Tier 1: } KODE/\qquad\text{/PUU} \quad\longrightarrow\quad \text{Tier 2: } KODE/\qquad\text{/Set/Bangda} \quad\longrightarrow\quad \text{Tier 3: } KODE/\qquad\text{/Bangda}$$

---

## 2. Pola Frasa Paragraf Pembuka (Legal Antecedents)

### A. Pola Disposisi 2-Tingkat (PUU ke Sesditjen)
> *"Menindaklanjuti lembar disposisi Sekretaris Ditjen tanggal {TANGGAL_DISPOSISI_SES} (Nomor Agenda: {AGENDA_SES}) atas arahan lembar disposisi Direktur Jenderal tanggal {TANGGAL_DISPOSISI_DIRJEN} (Nomor Agenda: {AGENDA_DIRJEN}) mengenai Surat Kepala Biro Hukum Kemendagri Nomor {NOMOR_SURAT} tanggal {TANGGAL_SURAT} hal {PERIHAL_SURAT}, dengan hormat kami laporkan hal-hal sebagai berikut:"*

### B. Pola Disposisi 1-Tingkat (Sesditjen ke Dirjen)
> *"Menindaklanjuti arahan Disposisi Direktur Jenderal tanggal {TANGGAL_DISPOSISI_DIRJEN} (Nomor Agenda: {AGENDA_DIRJEN}) atas Surat Kepala Biro Hukum Kementerian Dalam Negeri Nomor {NOMOR_SURAT} tanggal {TANGGAL_SURAT} perihal {PERIHAL_SURAT}, dengan hormat dilaporkan kepada Dirjen hal-hal sebagai berikut:"*

### C. Pola Surat Dinas Keluar (Dirjen ke Sekjen / K/L)
> *"Sehubungan dengan Surat Edaran Menteri Dalam Negeri Nomor {NOMOR_SE} tanggal {TANGGAL_SE} perihal {PERIHAL_SE} serta Surat Kepala Biro Hukum Nomor {NOMOR_SURAT} tanggal {TANGGAL_SURAT} hal dimaksud, dengan hormat dilaporkan beberapa hal sebagai berikut:"*

---

## 3. Formulasi Frasa Permohonan Perkenan (Closing Action Formula)

| Tingkatan Naskah | Frasa Permohonan Aksi Baku |
| :--- | :--- |
| **Tier 1 (PUU $\to$ Sesditjen)** | *"Berkenan dengan hal tersebut, bersama ini kami sampaikan konsep Nota Dinas Sekretaris Ditjen yang ditujukan kepada Direktur Jenderal untuk **mohon perkenan tanda tangan**, serta konsep Surat Direktur Jenderal kepada Sekretaris Jenderal untuk **paraf koordinasi**."* |
| **Tier 2 (Sesditjen $\to$ Dirjen)** | *"Berkenaan dengan hal tersebut, terlampir kami sampaikan Konsep Surat Direktur Jenderal Bina Pembangunan Daerah yang ditujukan kepada Sekretaris Jenderal Kementerian Dalam Negeri perihal Laporan Inventarisasi Produk Hukum dan Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya beserta matriks lampirannya, untuk **mohon perkenan Dirjen menandatangani**."* |
| **Tier 3 (Dirjen $\to$ Sekjen)** | *"Berkenaan dengan hal tersebut, apabila Sekretaris Jenderal tidak berpendapat lain, terlampir disampaikan Laporan Inventarisasi dan Matriks Rekapitulasi 55 Berkas Produk Hukum/Dokumen Kebijakan Pejabat Pimpinan Tinggi Madya di Lingkungan Ditjen Bina Bangda untuk menjadi periksa.*<br><br>*Demikian dilaporkan dan mohon arahan Sekretaris Jenderal lebih lanjut."* |

---

## 4. Prinsip Eliminasi "Dapur Internal" pada Tier 2

* **DILARANG:**  
  * ❌ *"Bagian Perundang-undangan telah melakukan pencarian di Google Drive dan menemukan 55 berkas..."*  
  * ❌ *"Substansi PUU telah membentuk database SQLite dan memverifikasi dokumen..."*
* **DIANJURKAN (Institusional):**  
  *  *"Sekretariat Direktorat Jenderal telah melakukan inventarisasi dan penataan terhadap seluruh produk hukum dan dokumen kebijakan yang diterbitkan oleh Pejabat Pimpinan Tinggi Madya..."*  
  *  *"Berdasarkan hasil penataan dan verifikasi terhadap arsip kurun waktu 2020 s.d. 2026, teridentifikasi sebanyak 55 dokumen kebijakan yang telah tersusun secara tertib dalam pangkalan data naskah dinas..."*

---

## 5. Kaidah Perumusan Butir & Eliminasi Tanda Kurung Berlebihan

### A. Larangan Pointer Berpola "Frasa: Kalimat"
Di lingkungan Ditjen Bina Pembangunan Daerah, setiap butir narasi/pointer wajib dirumuskan sebagai **kalimat birokrasi utuh yang mengalir, predikatif, dan taat tata bahasa**, bukan berupa label kamus yang dipisahkan titik dua:
* ❌ *Salah:* `Diktum KESATU: Menetapkan pemberlakuan Indeks Perencanaan...`
* ✔️ *Benar:* `Diktum KESATU menetapkan pemberlakuan Indeks Perencanaan...`
* ❌ *Salah:* `Dimensi Keselarasan Dokumen Perencanaan (Bobot 40%): Menilai keterpaduan...`
* ✔️ *Benar:* `Dimensi keselarasan dokumen perencanaan dengan bobot 40 persen menilai keterpaduan...`
* ❌ *Salah:* `Pendelegasian Kewenangan: Rancangan keputusan dirumuskan...`
* ✔️ *Benar:* `Rancangan keputusan dirumuskan untuk ditandatangani oleh Direktur Jenderal Bina Pembangunan Daerah atas nama Menteri Dalam Negeri...`

### B. Hindari Tanda Kurung "(Kata-kata)" Berlebihan
Naskah dinas resmi menghindari kesan penuh tanda kurung yang mengganggu kelancaran membaca:
1. **Ejaan Angka Ganda:** Dilarang menulis `angka 2 (dua)` atau `5 (lima) Diktum`. Tulis langsung `angka 2` atau `lima Diktum`.
2. **Akronim Berulang:** Hindari singkatan terkurung yang tidak esensial seperti `(IPPD)`, `(Binwas)`, `(outcome)`, `(APBN)`, `(a.n. Menteri Dalam Negeri)`. Ungkapkan secara wajar dalam teks naratif.
3. **Bobot & Jadwal:** Tulis mengalir `dengan bobot 15 persen` (bukan `(bobot sub 15%)`) dan `paling lambat tanggal 30 Juni tahun sebelumnya` (bukan `(paling lambat 30 Juni tahun n-1)`).
4. **Tipografi & Indentasi:** Gunakan font **Arial 12 pt seragam** untuk seluruh dokumen (Tabel Atribut, Body Nota Dinas, Blok Autentikasi Tanda Tangan, dan Isi Lampiran), multilevel list native MS Word, dan buang huruf tebal (bold) pada teks narasi. Master patokan tersimpan pada:
   `storage/templates/naskah_dinas/nota_dinas/master_nd_telaahan_gold_standard_2026.docx`.
5. **Tabel Metadata/Atribut Nota Dinas:**
   * Pertahankan jarak baris **1.0 (single)**.
   * Tanpa spasi sebelum dan sesudah paragraf (**Space Before 0 pt, Space After 0 pt**).
6. **Indentasi Body Surat untuk Point Numbering 1 Digit (di bawah angka 10):**
   * Gunakan pengaturan **Hanging Indent 0.59 cm** (`left_indent = 0.59 cm`, `first_line_indent = -0.59 cm`).
   * Memberikan kerapian visual di mana digit nomor berada di batas margin kiri dan seluruh baris lanjutan lurus rata pada posisi 0.59 cm.

### C. Tiga Pilar Integritas Redaksi dan Etika Birokrasi Bangda
1. **Wajib Menggunakan Padanan Bahasa Indonesia Formal (Anti Bahasa Asing):**
   * *Core Business* $\to$ Tugas dan fungsi utama / Mandat utama kelembagaan.
   * *Single Source of Truth* $\to$ Pangkalan data rujukan tunggal / Sumber data tunggal yang sah.
   * *Enforceability* $\to$ Daya laku dan daya ikat.
   * *Strategic Foresight* $\to$ Pencermatan strategis jangka panjang.
   * *Timeline / Milestone* $\to$ Jadwal pelaksanaan / Tahapan capaian.
   * *Outcome / Output* $\to$ Sasaran hasil / Keluaran.
2. **Bahasa Birokrasi Formal yang Lugas dan Predikatif:**
   * Setiap butir disusun sebagai kalimat utuh (S-P-O-K) tanpa konstruksi kamus titik dua dan tanpa tanda kurung berkepanjangan.
3. **Etika Kesantunan Berjenjang (Anti-Mendikte Pimpinan):**
   * Subordinat dilarang keras menggunakan kata *"Disarankan kepada [Pimpinan]"*, *"Diusulkan agar [Pimpinan]"*, atau *"Hendaknya [Pimpinan]"*.
   * Gunakan formula penghormatan kedinasan: *"Sebagai bahan pertimbangan, mohon perkenan petunjuk dan arahan [Pimpinan] lebih lanjut..."* atau *"Kiranya [Pimpinan] berkenan menugaskan..."*.

### D. Protokol Layout Dua Skenario (Skenario A vs Skenario B)
1. **Skenario A (Naskah Muat 1 Halaman):**
   * Prioritas utama jika substansi memungkinkan.
   * Spasi baris efisien (1.02–1.06), space after 2–3.5 pt, space before 0 pt.
   * Terkunci pas 1 halaman penuh.
2. **Skenario B (Naskah Terpaksa Multi-Halaman / 2 Halaman):**
   * Jika dengan terpaksa tanda tangan tumpah ke halaman berikutnya, line spacing boleh dinaikkan menjadi **1.15**.
   * Jarak antar-paragraf diatur menjadi: **Space Before 6 pt dan Space After 2 pt**.
   * **[INVARIANT WAJIB] Anti Tanda Tangan Yatim:** Dilarang membiarkan blok tanda tangan berdiri sendiri di halaman kedua. **Wajib menyertakan minimal Paragraf Penutup** mendampingi blok tanda tangan di Halaman 2. Lampiran dimulai pada halaman berikutnya.

