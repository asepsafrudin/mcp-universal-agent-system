---
name: nd-laporan-generator
description: Standar Operasional Baku (SOP) dan Generator Otomatis Penyusunan Dokumen Nota Dinas Laporan Hasil Rapat di Lingkungan Ditjen Bina Pembangunan Daerah Kemendagri berbasis Golden Pattern Standard 2026.
---

# 📋 SKILL: Generator Nota Dinas Laporan Hasil Rapat Ditjen Bina Bangda

> **Golden Pattern Authority:** `docs/00-meta/05-pattern-nota-dinas-laporan.md`  
> **Master Metadata Pejabat & Tim Kerja:** `docs/00-meta/12-metadata-pejabat-tim-kerja-bangda.md` (dan `references/pejabat_dan_tim_kerja_bangda.md`)  
> **Master File Template:** `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\master ND Laporan Rapat.docx`  
> **Klasifikasi:** Tata Naskah Dinas Kementerian Dalam Negeri Republik Indonesia

---

## 🎯 1. Tujuan & Lingkup Penggunaan
Skill ini digunakan oleh AI Agent saat pengguna meminta penyusunan laporan hasil rapat dinas (FGD, Rapat Koordinasi, Sosialisasi, Konsolidasi, Pembahasan RUU/Ranperpres/Ranpermendagri) dari dokumen sumber (Surat Undangan, Paparan Materi/Notula, dan Catatan/Rekomendasi Kemendagri).

---

## 📐 2. Spesifikasi Tata Letak & Tipografi Wajib

### A. Pengaturan Halaman (*Page Setup*)
* **Ukuran Kertas:** **A4** ($21.0\text{ cm} \times 29.7\text{ cm}$)
* **Margin Atas (*Top*):** **$2.0\text{ cm}$**
* **Margin Bawah (*Bottom*):** **$1.5\text{ cm}$**
* **Margin Kiri (*Left*):** **$2.5\text{ cm}$**
* **Margin Kanan (*Right*):** **$2.0\text{ cm}$**

### B. Tipografi & Spasi
* **Jenis Huruf (*Font Family*):** **Arial** (seragam seluruh dokumen).
* **Ukuran Huruf (*Font Size*):**
  * Naskah isi & heading: **`12 pt`** (Keseragaman standar naskah dinas).
  * Judul naskah `NOTA DINAS`: **`14 pt`** (Center, Bold)
  * Tabel matriks/isu: **`10 pt` - `11 pt`**
* **Spasi Baris (*Line Spacing*):** **`1.15 line spacing`** untuk isi dokumen.
* **Tabel Metadata (*Header Block* Yth s.d. Hal):** Jarak baris **`1.0` (Single)**, dengan **`Space Before = 0 pt`** dan **`Space After = 0 pt`** (*remove space before/after*).
* **Perataan Teks (*Alignment*):** **`Justify`** (Rata Kiri-Kanan).

---

## 🏛️ 3. Struktur Naskah & Aturan Format Paragraf

### 1. Kepala Naskah & Tabel Atribut
* **Kop Surat:** Menggunakan grup objek vektor (`<w:drawing>`) resmi Kemendagri & Ditjen Bina Bangda. **DILARANG MENGHAPUS** Kop Surat saat manipulasi DOCX.
* **Tabel Atribut (Header Table):** Tabel 8 Baris $\times$ 3 Kolom *borderless*:
  * `Yth.` : Sekretaris Ditjen Bina Pembangunan Daerah
  * `Dari` : Analis Hukum Ahli Madya
  * `Tembusan` : 1. Direktur Jenderal Bina Pembangunan Daerah; 2. Direktur SUPD Terkait
  * `Nomor` : `000.1.5/        /PUU` *(atau kode naskah dinas terkait)*
  * `Tanggal` : Tanggal laporan (*contoh: 4 September 2026*)
  * `Sifat` : `Segera`
  * `Lampiran` : `-`
  * `Hal` : Laporan Pelaksanaan [Judul Kegiatan Rapat] (**Cetak Tebal / Bold**)

### 2. Paragraf Pembuka
* **Indentasi:** *First Line Indent* **$36.0\text{ pt}$** ($1.27\text{ cm}$ / 1 tab).
* **Format:** *"Menindaklanjuti Surat Undangan [Instansi Pengundang] Nomor [Nomor Surat] tanggal [Tanggal Surat] hal [Perihal], dengan hormat kami laporkan beberapa hal sebagai berikut:"*

### 3. Judul Seksi Pokok (*Clean Bold Heading*)
* **ATURAN WAJIB:** Judul seksi utama ditulis **TEBAL BERSIH TANPA ANGKA NOMOR BAB**:
  * `Pelaksanaan Kegiatan`
  * `Hasil Pembahasan dan Pokok Pemaparan`
  * `Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah Kemendagri`
* **Spacing:** *Before 6 pt, After 3 pt*.

### 4. Hierarki Indentasi Butir Isi
* **Sub-Heading Materi:** *Left Indent* **$21.3\text{ pt}$** ($0.75\text{ cm}$).
* **Butir Rincian Materi:** *Left Indent* **$35.45\text{ pt} - 42.55\text{ pt}$** ($1.25\text{ cm} - 1.5\text{ cm}$).
* **Poin Dukungan Kebijakan (Aspek Positif):** Judul `a.` (*Left Indent $0\text{ pt}$*), butir di bawahnya *Left Indent* **$32.9\text{ pt}$** ($1.16\text{ cm}$).
* **Posisi Strategis Bangda:** Judul & pengantar *Left Indent $18.0\text{ pt}$*, butir penjabaran *Left Indent $28.35\text{ pt}$* dengan *Hanging Indent $-17.85\text{ pt}$*.

### 5. Format Tabel Matriks Isu & Rekomendasi
* **Alignment:** Center.
* **Header:** Shading Abu-abu Muda (`#F2F2F2`), Font Bold 10 pt, Alignment Center.
* **Borders:** Garis atas dan bawah header $6\text{ sz}$, garis pemisah antar-baris $4\text{ sz}$ warna `#D3D3D3`, samping terbuka (*no vertical borders*).

### 6. Paragraf Penutup
* **Format:** *"Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut."*
* **Indentasi:** *First Line Indent* **$36.0\text{ pt}$**, Spacing *Before 8 pt, After 16 pt*.

### 7. Blok Tanda Tangan (*Signature Block*)
* **ATURAN WAJIB:** Blok tanda tangan **TIDAK MENGGUNAKAN TABEL**, melainkan menggunakan **Paragraph Left Indent**:
  * Tabulasi / *Left Indent* diatur proporsional (**$200.0\text{ pt} - 226.7\text{ pt}$**) agar baris teks penugasan terpanjang (misal: *"Penanggung Jawab Tim Kerja Sinkronisasi"*) termuat rapi dalam satu baris tanpa terpotong.
  * Teks jabatan (misal: *Penanggung Jawab Tim Kerja Sinkronisasi Urusan Perpustakaan dan Kearsipan,*)
  * 3 baris kosong (*space for signature*)
  * Nama Pejabat (**Underline**)
  * Pangkat / Golongan
  * NIP Pejabat

---

## 🛡️ 4. Protokol Eksekusi & Preservasi Dokumen (Anti-Corruption Engine)

> **Latar Belakang:** Template Microsoft Word resmi (`.docx`) menyimpan elemen grafis kop surat resmi (burung Garuda, teks kementerian, garis ganda) dalam bentuk objek vektor `<w:drawing>`. Mesin template Jinja/docxtpl standar rentan gagal (*unmatched tag* atau *corrupted drawing XML*) jika tag placeholder terpotong menjadi beberapa `<w:r>` (*split runs*) akibat histori pengetikan di Word.

### Protokol Wajib bagi Agen:
1. **Dilarang Rekonstruksi Ulang Dokumen dari Kosong (*Never Build from Scratch*):**
   * Agen **WAJIB** selalu memuat berkas template master kanonik: `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\master ND Laporan Rapat.docx`.
   * Struktur XML dan objek drawing vektor **DILARANG DIHAPUS ATAU DITIMPA**.
2. **Arsitektur Preservasi Manipulasi Presisi (OpenXML / python-docx):**
   * Gunakan pembacaan dan pembersihan fragmen run (*defragmentasi runs*) sebelum penggantian string.
   * Lakukan text replacement secara langsung pada tingkat node run/paragraph atau manipulasi XML sel tabel.
3. **Pengisian Tabel Atribut (Tabel 0):**
   * Pertahankan struktur 8 baris × 3 kolom *borderless*. Nilai perihal (`Hal`) wajib dicetak **Tebal (Bold)**.
4. **Pengisian Tabel Matriks Isu & Rekomendasi (Tabel 1):**
   * Isi baris data dengan mempertahankan properti asli sel: border atas/bawah header tebal ($6\text{ sz}$), garis pemisah baris abu-abu tipis ($4\text{ sz}$, warna `#D3D3D3`), tanpa border samping, dan shading `#F2F2F2`.
   * Teks kolom nomor: alignment **Center**, font Arial 10 pt.
   * Teks kolom isu & rekomendasi: alignment **Justify**, font Arial 10 pt.
5. **Verifikasi Integritas Pasca-Eksekusi:**
   * Sebelum menyerahkan hasil ke pengguna, lakukan scan otomatis terhadap seluruh teks paragraf dan sel tabel untuk memastikan **NOL placeholder tersisa (`{{...}} = 0`)**.
   * Pastikan berkas hasil dapat dibuka sempurna tanpa dialog perbaikan (repair prompt) di Microsoft Word.


> **ATURAN WAJIB SAPAAN:** DILARANG menggunakan kata sapaan `"Bapak"`, `"Ibu"`, atau `"Saudara"` baik pada tabel atribut (`Yth.`, `Dari`, `Tembusan`) maupun di seluruh batang tubuh dan penutup Nota Dinas/Surat Dinas. Gunakan langsung nama jabatan secara lugas.
