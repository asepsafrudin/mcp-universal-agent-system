# Standar Baku Pattern Nota Dinas Laporan Hasil Rapat Ditjen Bina Bangda

> **Sumber Kebenaran Pola (Golden Pattern Standard):** `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\ND Laporan Rapat FGD Konsolidasi Obat RSUD 2027.docx`  
> **Ditetapkan:** 4 September 2026  
> **Klasifikasi:** Template Resmi Tata Naskah Dinas Kemendagri / Ditjen Bina Pembangunan Daerah

---

## 📐 1. Spesifikasi Pengaturan Halaman (Page Setup)

| Parameter | Ukuran Baku | Keterangan |
| :--- | :---: | :--- |
| **Ukuran Kertas** | **A4** ($21.0\text{ cm} \times 29.7\text{ cm}$) | Standar Naskah Dinas Pemerintahan |
| **Margin Atas (*Top*)** | **$2.0\text{ cm}$** | Disesuaikan dengan posisi Kop Surat Vektor |
| **Margin Bawah (*Bottom*)** | **$2.5\text{ cm}$** | Baku (kanon 3 Desember 2026). Dapat digeser menurun dalam rentang **$1.5\text{–}2.5\text{ cm}$** hanya untuk menjaga paragraf penutup tetap satu halaman dengan blok tanda tangan (§8) |
| **Margin Kiri (*Left*)** | **$2.5\text{ cm}$** | Standar jilid/arsip dinas |
| **Margin Kanan (*Right*)** | **$2.0\text{ cm}$** | Standar tepi kanan naskah dinas |

---

## 🏛️ 2. Kepala Naskah & Tabel Atribut (Header Block)

1. **Kop Surat (Letterhead)**:
   * Menggunakan grup objek vektor (`<w:drawing>`) resmi Kemendagri & Ditjen Bina Bangda (Logo Garuda, Teks Kementerian & Alamat Jl. TMP Kalibata No. 20, dan garis tebal pembatas kop).
   * **WAJIB DIPERTAHANKAN** secara utuh (*preserved in-place*) saat membuat file dari template.
2. **Judul Naskah**:
   * Teks: `NOTA DINAS`
   * Alignment: **Center (Rata Tengah)**
   * Spacing: *Before 6 pt, After 6 pt*
3. **Tabel Atribut Nota Dinas**:
   * Format: **8 Baris $\times$ 3 Kolom** (Kolom 1: Label, Kolom 2: Titik Dua `:`, Kolom 3: Nilai)
   * Border: **Tanpa Garis Luar/Dalam** (*Borderless*)
   * Alignment: **Center**
   * **Spasi Paragraf & Jarak Baris:** Spasi baris **$1.0$ (Single)**, dengan **Space Before = $0\text{ pt}$** dan **Space After = $0\text{ pt}$** (*remove space before/after paragraph*).
   * Field Wajib:
     * `Yth.` : Pejabat Tujuan (misal: *Direktur Sinkronisasi Urusan Pemerintahan Daerah IV*)
     * `Dari` : Pejabat Pembuat (misal: *Penanggung Jawab Tim Kerja Sinkronisasi Urusan Perpustakaan dan Kearsipan*)
     * `Tembusan` : Daftar Tembusan
     * `Nomor` : `000.1.5/        /SUPD IV` (atau kode naskah dinas terkait)
     * `Tanggal` : Tanggal penetapan (format Indonesia: *3 November 2026*)
     * `Sifat` : *Segera* / *Biasa*
     * `Lampiran` : `-` atau jumlah lembar
     * `Hal` : Judul perihal laporan (tanpa tebal; seluruh naskah normal — kanon 1 Desember 2026)

### 2.1 Konvensi Nomor Nota Dinas Internal SUPD II

Aturan khusus ini hanya berlaku untuk **Nota Dinas internal yang diterbitkan melalui SUPD II**. Aturan ini tidak menggantikan format nomor untuk PUU, SUPD I/III/IV, PEIPD, unit lain, atau surat eksternal. Contoh kode pada field `Nomor` di atas tetap mengikuti kode unit dan jenis naskah yang berwenang.

Pola yang digunakan:

```text
{kode surat}/{hari kerja ke}-{urutan surat pada hari itu}/{kode subdit}/{kode direktorat}/{tahun}
500.5/235-17/SD.III/SUPD.II/2026
```

Komponen nomor pada contoh:

1. `500.5` — kode surat.
2. `235` — indeks hari kerja ke-235 dalam tahun berjalan.
3. `17` — urutan surat ke-17 pada hari kerja tersebut.
4. `SD.III` — kode subdirektorat di dalam SUPD II; jangan ditafsirkan sebagai SUPD III.
5. `SUPD.II` — kode direktorat.
6. `2026` — tahun naskah.

**Aturan verifikasi:**

- Cocokkan kode surat, indeks hari kerja, nomor urut harian, kode subdirektorat, kode direktorat, dan tahun dengan register tata persuratan atau bukti penomoran resmi.
- Perlakukan indeks hari kerja dan urutan hariannya sebagai nilai register. Jangan menghitung, mengisi, atau mengoreksi nomor hanya dari tanggal pada naskah.
- Tanggal 25 November 2026 bertepatan dengan hari kerja Senin–Jumat ke-235 jika akhir pekan tidak dihitung. Kecocokan ini hanya pemeriksaan konsistensi contoh, bukan dasar untuk mengasumsikan apakah hari libur nasional atau cuti bersama mengubah hitungan; ikuti definisi pada register.
- Pertahankan titik, tanda hubung, garis miring, dan kode unit persis sebagaimana nomor resmi. Jika register tidak tersedia atau komponennya tidak cocok, tandai `perlu verifikasi` dan jangan mereka-reka nomor.

### 2.2 Penyesuaian Metadata untuk Permintaan dari SUPD II

Format umum pada dokumen ini menjadi **kerangka struktur dan tata letak**, bukan nilai pejabat yang otomatis berlaku untuk semua Nota Dinas. Untuk permintaan penyusunan Nota Dinas dari klien/tim SUPD II:

- Gunakan [`12-metadata-pejabat-tim-kerja-bangda.md`](./12-metadata-pejabat-tim-kerja-bangda.md) sebagai master data pejabat, nomenklatur, direktorat, dan tim kerja.
- Tentukan `Yth.`, `Dari`, `Tembusan`, dan penandatangan dari tujuan naskah, peran penyusun, materi/urusan, serta alur persetujuan yang dinyatakan. Pastikan pilihan tersebut cocok dengan master data SUPD II.
- Nilai contoh seperti Sekretaris Ditjen, Analis Hukum Ahli Madya, Direktur Jenderal, atau Direktur teknis bukan nilai bawaan. Jangan menyalin contoh PUU atau unit lain jika konteks permintaan SUPD II tidak mendukungnya.
- Pertahankan nama, jabatan, dan nomenklatur sebagaimana tercantum di master data. Jika penugasan atau tujuan Nota Dinas tidak dapat dipetakan secara unik, minta klarifikasi; jangan menebak pejabat, tim, atau tembusan.
- Nomor Nota Dinas mengikuti aturan khusus SUPD II pada §2.1 dan harus dicocokkan dengan register resmi; jangan membuat atau mengalokasikan nomor sendiri.

---

## 📝 3. Tipografi, Spasi & Pola Indentasi Naskah (Body Formatting)

* **Font Utama**: `Arial` (Konsisten di seluruh naskah).
* **Ukuran Font**:
  * Naskah isi & heading: `12 pt` (Standar baku terbaru per pembaruan November 2026)
  * Tabel data & matriks: `10 pt` - `11 pt`
* **Spasi Baris Naskah Isi**: `1.15 line spacing`.
* **Perataan Teks (*Alignment*)**: `Justify` (Rata Kiri-Kanan).

### Hierarki & Indentasi Paragraf (Karakteristik Kunci):
1. **Paragraf Pembuka**:
   * *First-Line Indent*: **$36.0\text{ pt}$** ($1.27\text{ cm}$ / 1 tab).
   * Spacing: *Before 8 pt, After 6 pt*.
   * Rumus Pembuka: *"Menindaklanjuti Surat Undangan [Instansi] Nomor [Nomor] tanggal [Tanggal] hal [Perihal], dengan hormat kami laporkan beberapa hal sebagai berikut:"*
2. **Heading Seksi Utama (bernomor otomatis, tanpa huruf tebal)**:
   * Menggunakan penomoran otomatis Word (field `w:numPr`) dengan format **angka Romawi kapital**: `I.`, `II.`, `III.` — nomor tidak diketik manual di dalam teks.
   * Teks judul: `Pelaksanaan Kegiatan`, `Hasil Pembahasan dan Pokok Pemaparan`, `Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah`.
   * Huruf **normal (tidak tebal)**; *Left Indent* **$18.0\text{ pt}$**; penanda nomor jatuh di batas margin kiri.
   * Spacing: *Before 6 pt, After 3 pt*; `keep_with_next`.
3. **Poin Sub-Heading & Penjelasan (kanon 1 Desember 2026)**:
   * Paragraf pengantar di bawah heading: *Left Indent* **$18.0\text{ pt}$** + *First-Line Indent* **$36.0\text{ pt}$** (baris pertama $= 54\text{ pt}$ dari margin).
   * Butir bernomor (paparan) dan sub-butir (tanggapan): *Left Indent* **$36.0\text{ pt}$**, tanpa indentasi baris pertama pada paragraf; *hanging* **$18.0\text{ pt}$** berasal dari definisi numbering (`w:ind left="720" hanging="360"`), sehingga penanda `1.` berada $18\text{ pt}$ dari margin dan teks rata $36\text{ pt}$.
   * Butir paparan memakai numbering `decimal` (`1.`, `2.`, …); sub-butir tanggapan memakai numbering terpisah yang **restart di 1** (`lvlOverride startOverride=1`), bukan lanjutan penomoran paparan.
   * Isi sub-butir: *Left Indent* **$36.0\text{ pt}$**, tanpa indentasi baris pertama, sejajar dengan teks sub-judulnya.
4. **Paragraf Penutup**:
   * Teks: *"Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut."*
   * *First-Line Indent*: **$36.0\text{ pt}$**.
   * Spacing: *Before 8 pt, After 16 pt*.

---

## 📊 4. Format Tabel Data & Matriks Rekomendasi

* **Tabel Alignment**: **Center**.
* **Header Tabel**:
  * Shading / Latar: Abu-abu Muda (`#F2F2F2`).
  * Teks: **Bold**, Alignment **Center**, Ukuran **10 pt**.
  * Border Atas & Bawah: Garis solid tebal ($6\text{ sz}$).
* **Baris Isi Data**:
  * Teks: Alignment **Center** untuk Kolom No; Alignment **Justify** untuk Kolom Teks / Rekomendasi.
  * Border Antar Baris: Garis abu-abu tipis ($4\text{ sz}$, warna `#D3D3D3`).
  * Border Sisi Kiri & Kanan: **None** (Terbuka).

---

## ✍️ 5. Format Blok Tanda Tangan (Signature Block)

Blok tanda tangan **TIDAK MENGGUNAKAN TABEL**, melainkan menggunakan **Indentasi Kiri Paragraf (*Left Indent*)**:
* **Pengaturan Tabulasi / Indentasi Kiri**:
  * **Kanon 1 Desember 2026: *Left Indent* $306.0\text{ pt}$** ($10,8\text{ cm}$) untuk keempat baris (jabatan, nama, pangkat, NIP). Nilai lama $200.0\text{ pt} - 226.7\text{ pt}$ tidak dipakai lagi.
* **Jabatan Penandatangan**:
  * Teks: Jabatan fungsional penandatangan (contoh terautentikasi: `Analis Hukum Ahli Madya,`), bukan nama tim kerja.
  * Spacing: 3 baris paragraf kosong (*blank lines*) untuk ruang tanda tangan basah/elektronik.
* **Nama Pejabat**:
  * Format: **tanpa garis bawah (*no underline*) dan tanpa gelar akademik di luar gelar yang lazim pada naskah autentik** (contoh: `Lady Diana Handayani, MH`).
* **Pangkat / Golongan & NIP**:
  * Mengikuti indentasi kiri yang seragam dengan nama pejabat.

---

## 🛡️ 6. Protokol Preservasi Template & Manipulasi Aman (Anti-Corruption Engine)

> **Peringatan Kegagalan docxtpl:** Mesin template berbasis Jinja (`docxtpl`) sering mengalami kegagalan *unmatched tag error* atau merusak objek gambar kop naskah dinas (`<w:drawing>`) akibat terpecahnya string placeholder ke beberapa run XML (*split runs*).

### Standar Baku Eksekusi Agen:
1. **Preservasi Objek Vektor & Geometri Halaman:**
   * Jangan merekonstruksi dokumen dari berkas kosong (`Document()`). Muat file master template `master ND Laporan Rapat.docx` yang sudah menyimpan Kop Surat Kemendagri & Ditjen Bina Bangda.
2. **Manipulasi Presisi Node OpenXML:**
   * Lakukan text replacement langsung pada node run/paragraf dengan menyatukan token atau menargetkan run terkait.
   * Gunakan penataan teks sel tabel secara langsung tanpa menghapus elemen `<w:tcBorders>` atau `<w:shd>` tabel asli.
3. **Pembersihan Bersih (Zero-Placeholder Guarantee):**
   * Sebelum dokumen diserahkan, lakukan pemindaian seluruh tabel dan paragraf untuk memastikan tidak ada tag `{{...}}` yang tersisa.
4. **Audit Format Wajib (gate pra-serah):**
   * Jalankan `make naskah-check NASKAH=<berkas.docx>` — membungkus `scripts/ops/lint_naskah_docx.py` dengan profil `nota`.
   * Memeriksa: placeholder, kata sapaan, teks tebal/bergaris bawah, font di luar Arial, paragraf kosong pembawa page break, media tak terpakai, nomor yang diketik manual, dan kop Garuda.
   * Penanda nomor yang belum diisi dilaporkan sebagai **catatan** (tidak memblokir) karena statusnya menunggu keputusan pejabat; seluruh temuan lain memblokir pada mode `--strict`.

---

## 🔢 7. Kanon Penomoran Otomatis dan Geometri Terukur (1 Desember 2026)

Kanon ini divalidasi terhadap naskah yang disunting pemilik data (`rapat IRH/ND_Laporan_Rapat_IRH_2027_20261201.docx`) dan direproduksi oleh `scripts/generate_nd_irh_bundle.py`.

**Prinsip:** nomor **tidak diketik di dalam teks**, melainkan dihasilkan field `w:numPr` Word. Saat naskah digeser atau butir ditambah, penomoran menyesuaikan sendiri.

| Blok | Format numbering | Definisi level 0 | Left Indent paragraf |
| :--- | :--- | :--- | :---: |
| Judul seksi | `upperRoman` → `I.`, `II.`, `III.` | `w:ind left="720" hanging="360"` | 18 pt |
| Butir paparan | `decimal` → `1.`, `2.`, … | `w:ind left="720" hanging="360"` | 36 pt |
| Sub-butir tanggapan | `decimal`, restart per blok via `lvlOverride startOverride="1"` | `w:ind left="720" hanging="360"` | 36 pt |

**Geometri terukur pada A4 dengan margin kiri 70,9 pt:**

| Objek | Posisi dari margin | Absolut |
| :--- | ---: | ---: |
| Penanda judul `I.`/`II.`/`III.` | 0 pt | 70,9 pt |
| Teks judul seksi | 18 pt | 88,9 pt |
| Baris pertama paragraf pengantar seksi | 54 pt | 124,9 pt |
| Penanda butir / sub-butir | 18 pt | 88,9 pt |
| Teks butir / sub-butir | 36 pt | 106,9 pt |
| Isi sub-butir | 36 pt | 106,9 pt |
| Blok tanda tangan (4 baris) | 306 pt | 376,9 pt |

**Ketentuan tambahan:** tidak ada huruf tebal maupun garis bawah di seluruh naskah (termasuk `Hal`, judul seksi, dan nama penandatangan); sub-butir tanggapan **tidak** memakai huruf `a./b./c.`, melainkan angka yang dimulai ulang dari 1.

---

## 📄 8. Penjagaan Blok Autentikasi (Penutup Satu Halaman dengan Tanda Tangan)

**Masalah.** Bila naskah berakhir tepat di batas halaman, blok tanda tangan dapat terdorong ke halaman baru sehingga paragraf penutup tertinggal sendiri di halaman sebelumnya, atau blok tanda tangan terpecah antarhalaman. Keduanya cacat tata letak naskah dinas.

**Aturan.**

1. Paragraf penutup (`Demikian kami laporkan …`) dan seluruh blok tanda tangan (jabatan, nama, pangkat, NIP) **wajib** berada pada satu halaman, yaitu halaman terakhir.
2. Instrumen pertama adalah `keep_with_next` pada paragraf penutup sampai baris nama penandatangan (sudah diterapkan generator).
3. Bila tetap terpisah, **margin bawah boleh digeser** dalam rentang **1,5–2,5 cm** (langkah 0,1 cm) sampai paragraf penutup ikut ke halaman tanda tangan. Karena baku berada di batas atas, arah penyesuaian efektif adalah **menurun** (2,4 · 2,3 · … · 1,5). Margin atas, kiri, dan kanan **tidak** boleh diubah.
4. Jumlah halaman **tidak boleh bertambah** akibat pergeseran margin.
5. Bila tidak ada nilai margin dalam rentang yang memenuhi, **jangan** memaksakan. Perbaiki sumbernya: padatkan kalimat, kurangi ruang tanda tangan, atau pecah lampiran. Laporkan sebagai temuan terbuka.
6. Efektivitas tuas margin terbatas: hanya mampu menggeser paragraf yang berada dalam jarak sekitar **1 cm** dari batas bawah halaman. Jarak lebih besar tidak dapat ditutup dengan margin.

**Alat.**

```bash
.venv/bin/python scripts/ops/fit_autentikasi_nota.py NASKAH.docx        # ubah di tempat
make naskah-fit NASKAH=NASKAH.docx                                      # + unit test
generator --fit-autentikasi                                            # saat membangun naskah
```

Keluaran alat: status awal, daftar margin yang dicoba, margin terpilih, dan kode keluar `0` (sesuai) / `1` (tidak dapat dipenuhi). Naskah **tidak** ditulis ulang bila status awal sudah sesuai atau tidak ada kandidat yang memenuhi.

**Batas kewenangan.** Pergeseran margin bawah **tidak** mengubah geometri horizontal (margin kiri 70,9 pt, penanda butir 88,9 pt, teks butir 106,9 pt, blok tanda tangan 376,9 pt) sehingga hasil ukur `pdf_geometry` tetap sahih.
