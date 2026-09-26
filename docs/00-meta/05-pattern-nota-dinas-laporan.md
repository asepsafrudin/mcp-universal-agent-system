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
| **Margin Bawah (*Bottom*)** | **$1.5\text{ cm}$** | Memaksimalkan ruang tanda tangan di lembar akhir |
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
   * Field Wajib:
     * `Yth.` : Pejabat Tujuan (misal: *Bapak Sekretaris Ditjen Bina Pembangunan Daerah*)
     * `Dari` : Pejabat Pembuat (misal: *Analis Hukum Ahli Madya*)
     * `Tembusan` : Daftar Tembusan
     * `Nomor` : `000.1.5/        /PUU` (atau kode naskah dinas terkait)
     * `Tanggal` : Tanggal penetapan (format Indonesia: *4 September 2026*)
     * `Sifat` : *Segera* / *Biasa*
     * `Lampiran` : `-` atau jumlah lembar
     * `Hal` : Judul perihal laporan (Tercetak **Bold**)

---

## 📝 3. Tipografi, Spasi & Pola Indentasi Naskah (Body Formatting)

* **Font Utama**: `Arial` (Konsisten di seluruh naskah).
* **Ukuran Font**:
  * Naskah isi & heading: `11 pt`
  * Tabel data & matriks: `10 pt`
* **Spasi Baris**: `1.15 line spacing`.
* **Perataan Teks (*Alignment*)**: `Justify` (Rata Kiri-Kanan).

### Hierarki & Indentasi Paragraf (Karakteristik Kunci):
1. **Paragraf Pembuka**:
   * *First-Line Indent*: **$36.0\text{ pt}$** ($1.27\text{ cm}$ / 1 tab).
   * Spacing: *Before 8 pt, After 6 pt*.
   * Rumus Pembuka: *"Menindaklanjuti Surat Undangan [Instansi] Nomor [Nomor] tanggal [Tanggal] hal [Perihal], dengan hormat kami laporkan beberapa hal sebagai berikut:"*
2. **Heading Seksi Utama (Clean Bold Heading - Tanpa Angka Nomor Bab)**:
   * Menggunakan judul bersih tebal (**Bold**) tanpa penomoran `1.`, `2.`, `3.` di depannya:
     * `Pelaksanaan Kegiatan`
     * `Hasil Pembahasan dan Pokok Pemaparan`
     * `Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah Kemendagri`
   * Spacing: *Before 6 pt, After 3 pt*.
3. **Poin Sub-Heading & Penjelasan**:
   * Sub-heading pengantar materi: *Left Indent* **$21.3\text{ pt}$** ($0.75\text{ cm}$).
   * Butir-butir penjabaran naskah: *Left Indent* **$35.45\text{ pt} - 42.55\text{ pt}$** ($1.25\text{ cm} - 1.5\text{ cm}$).
   * Poin Dukungan Kebijakan: Sub-judul huruf `a.` (*Left Indent $0\text{ pt}$*), butir di bawahnya *Left Indent* **$32.9\text{ pt}$** ($1.16\text{ cm}$).
   * Poin Posisi Strategis: Teks pengantar *Left Indent $18.0\text{ pt}$*, butir penjabaran *Left Indent $28.35\text{ pt}$* dengan *Hanging Indent $-17.85\text{ pt}$*.
4. **Paragraf Penutup**:
   * Teks: *"Demikian kami laporkan dan mohon arahan Bapak Sekretaris Ditjen lebih lanjut."*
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
* **Jabatan Penandatangan**:
  * Teks: `Analis Hukum Ahli Madya,`
  * *Left Indent*: **$288.0\text{ pt}$** ($10.16\text{ cm}$).
  * Spacing: 3 baris paragraf kosong (*blank lines*) untuk ruang tanda tangan basah/elektronik.
* **Nama Pejabat**:
  * Teks: `Lady Diana Handayani, MH`
  * *Left Indent*: **$288.0\text{ pt}$**.
  * Format: **Underline (Garis Bawah)**.
* **Pangkat / Golongan & NIP**:
  * Teks: `Pembina Tk.I (IV/b)` dan `NIP 19830306 200812 2 001`.
  * *Left Indent*: **$252.0\text{ pt}$** ($8.89\text{ cm}$) + *First Line Indent* **$36.0\text{ pt}$** ($1.27\text{ cm}$) = **$288.0\text{ pt}$**.
