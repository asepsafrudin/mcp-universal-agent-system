---
name: nd-laporan-generator
description: Generator dokumen nota dinas laporan hasil rapat di lingkungan Ditjen Bina Pembangunan Daerah Kemendagri.
---
# 📋 SKILL: Generator Nota Dinas Laporan Hasil Rapat Ditjen Bina Bangda

> **Golden Pattern Authority:** `docs/00-meta/05-pattern-nota-dinas-laporan.md`  
> **Master Metadata Pejabat & Tim Kerja:** `docs/00-meta/12-metadata-pejabat-tim-kerja-bangda.md` (dan `references/pejabat_dan_tim_kerja_bangda.md`)  
> **Master File Template:** `storage/templates/naskah_dinas/nota_dinas/master_nd_laporan_rapat_with_placeholders.docx` (kanonik, di dalam workspace). Jalur lama `C:\Users\aseps\OneDrive\PUU BANGDA\PUU 2026\master ND Laporan Rapat.docx` **sudah tidak ada** — jangan dipakai.  
> **Audit pra-serah:** `make naskah-check NASKAH=<berkas.docx>`  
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
* **Penyesuaian Margin Bawah:** baku $2.5\text{ cm}$. Boleh digeser menurun dalam rentang **$1.5\text{–}2.5\text{ cm}$** (langkah $0.1$ cm) **hanya** agar paragraf penutup ikut ke halaman blok tanda tangan; margin atas/kiri/kanan tidak diubah dan jumlah halaman tidak boleh bertambah (lihat `docs/00-meta/05-pattern-nota-dinas-laporan.md` §8).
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
  * `Yth.` : Pejabat tujuan sesuai konteks dan alur Nota Dinas
  * `Dari` : Pejabat/tim penyusun sesuai penugasan dan master data
  * `Tembusan` : Pejabat/unit yang relevan sesuai alur Nota Dinas
  * `Nomor` : `000.1.5/        /PUU` *(atau kode naskah dinas terkait)*
  * `Tanggal` : Tanggal laporan (*contoh: 4 September 2026*)
  * `Sifat` : `Segera`
  * `Lampiran` : `-`
  * `Hal` : Laporan Pelaksanaan [Judul Kegiatan Rapat] (**Cetak Tebal / Bold**)
* **Konvensi nomor khusus Nota Dinas internal SUPD II:** gunakan pola `{kode surat}/{hari kerja ke}-{urutan surat pada hari itu}/{kode subdit}/{kode direktorat}/{tahun}`. Contoh: `500.5/235-17/SD.III/SUPD.II/2026`. `SD.III` adalah kode subdirektorat di dalam SUPD II, bukan SUPD III. Indeks hari kerja dan urutan harian wajib dicocokkan ke register resmi; jangan dihitung atau dikarang dari tanggal. Rincian verifikasi dan batas cakupan ada di [`docs/00-meta/05-pattern-nota-dinas-laporan.md`](../../../docs/00-meta/05-pattern-nota-dinas-laporan.md#21-konvensi-nomor-nota-dinas-internal-supd-ii).
* **Permintaan dari klien/tim SUPD II:** gunakan pola umum sebagai struktur, lalu isi `Yth.`, `Dari`, `Tembusan`, dan penandatangan dari master data [`12-metadata-pejabat-tim-kerja-bangda.md`](../../../docs/00-meta/12-metadata-pejabat-tim-kerja-bangda.md) sesuai konteks dan alur persetujuan. Nilai contoh PUU/unit lain bukan default. Jika pemetaan tugas atau tujuan tidak unik, minta klarifikasi dan jangan menebak. Pedoman lengkap ada di [`05-pattern-nota-dinas-laporan.md`](../../../docs/00-meta/05-pattern-nota-dinas-laporan.md#22-penyesuaian-metadata-untuk-permintaan-dari-supd-ii).

### 2. Paragraf Pembuka
* **Indentasi:** *First Line Indent* **$36.0\text{ pt}$** ($1.27\text{ cm}$ / 1 tab).
* **Format:** *"Menindaklanjuti Surat Undangan [Instansi Pengundang] Nomor [Nomor Surat] tanggal [Tanggal Surat] hal [Perihal], dengan hormat kami laporkan beberapa hal sebagai berikut:"*

### 3. Judul Seksi Pokok (*bernomor otomatis, tanpa tebal*)
* **ATURAN WAJIB (kanon 1 Desember 2026):** Judul seksi memakai **penomoran otomatis Word** (`w:numPr`, format `upperRoman`) sehingga tampil `I.`, `II.`, `III.` — nomor **tidak diketik** di dalam teks.
  * `Pelaksanaan Kegiatan`
  * `Hasil Pembahasan dan Pokok Pemaparan`
  * `Tanggapan dan Rekomendasi Ditjen Bina Pembangunan Daerah`
* **Huruf:** normal (**tidak tebal**).
* **Indentasi:** *Left Indent* **$18.0\text{ pt}$**; penanda nomor jatuh di batas margin.
* **Spacing:** *Before 6 pt, After 3 pt*; `keep_with_next`.

### 4. Hierarki Indentasi Butir Isi (kanon 1 Desember 2026)
* **Paragraf pengantar seksi:** *Left Indent* **$18.0\text{ pt}$** + *First Line Indent* **$36.0\text{ pt}$** (baris pertama $54\text{ pt}$ dari margin).
* **Butir bernomor (paparan):** *Left Indent* **$36.0\text{ pt}$** dengan numbering `decimal` (`1.`, `2.`, …). *Hanging* **$18.0\text{ pt}$** berasal dari definisi numbering, bukan indentasi paragraf.
* **Sub-butir (tanggapan):** numbering `decimal` terpisah dengan `lvlOverride startOverride="1"` (mulai ulang dari 1), *Left Indent* **$36.0\text{ pt}$**.
* **Isi sub-butir:** *Left Indent* **$36.0\text{ pt}$**, tanpa indentasi baris pertama, sejajar teks sub-judulnya.
* Nilai lama ($21.3$, $35.45$, $32.9$, $28.35\text{ pt}$) **tidak dipakai lagi**.

### 5. Format Tabel Matriks Isu & Rekomendasi
* **Alignment:** Center.
* **Header:** Shading Abu-abu Muda (`#F2F2F2`), Font Bold 10 pt, Alignment Center.
* **Borders:** Garis atas dan bawah header $6\text{ sz}$, garis pemisah antar-baris $4\text{ sz}$ warna `#D3D3D3`, samping terbuka (*no vertical borders*).

### 6. Paragraf Penutup
* **Format:** *"Demikian kami laporkan dan mohon arahan Sekretaris Ditjen lebih lanjut."*
* **Indentasi:** *First Line Indent* **$36.0\text{ pt}$**, Spacing *Before 8 pt, After 16 pt*.

### 7. Blok Tanda Tangan (*Signature Block*)
* **ATURAN WAJIB:** Blok tanda tangan **TIDAK MENGGUNAKAN TABEL**, melainkan menggunakan **Paragraph Left Indent**:
  * **Kanon 1 Desember 2026:** *Left Indent* **$306.0\text{ pt}$** ($10,8\text{ cm}$) untuk keempat baris. Nilai lama $200.0 - 226.7\text{ pt}$ tidak dipakai lagi.
  * Teks jabatan: **jabatan fungsional** penandatangan (contoh autentik: *Analis Hukum Ahli Madya,*), bukan nama tim kerja
  * 3 baris kosong (*space for signature*)
  * Nama Pejabat (**tanpa underline**, tanpa gelar tambahan di luar kebiasaan naskah autentik; contoh: `Lady Diana Handayani, MH`)
  * Pangkat / Golongan
  * NIP Pejabat
* **Tidak ada huruf tebal** di blok ini maupun di seluruh batang tubuh.

---

## 🛡️ 4. Protokol Eksekusi & Preservasi Dokumen (Anti-Corruption Engine)

> **Latar Belakang:** Template Microsoft Word resmi (`.docx`) menyimpan elemen grafis kop surat resmi (burung Garuda, teks kementerian, garis ganda) dalam bentuk objek vektor `<w:drawing>`. Mesin template Jinja/docxtpl standar rentan gagal (*unmatched tag* atau *corrupted drawing XML*) jika tag placeholder terpotong menjadi beberapa `<w:r>` (*split runs*) akibat histori pengetikan di Word.

### Protokol Wajib bagi Agen:
1. **Dilarang Rekonstruksi Ulang Dokumen dari Kosong (*Never Build from Scratch*):**
   * Agen **WAJIB** selalu memuat berkas template master kanonik: `storage/templates/naskah_dinas/nota_dinas/master_nd_laporan_rapat_with_placeholders.docx`. Jalur Windows lama sudah tidak valid.
   * Struktur XML dan objek drawing vektor **DILARANG DIHAPUS ATAU DITIMPA**.
2. **Arsitektur Preservasi Manipulasi Presisi (OpenXML / python-docx):**
   * Gunakan pembacaan dan pembersihan fragmen run (*defragmentasi runs*) sebelum penggantian string.
   * Lakukan text replacement secara langsung pada tingkat node run/paragraph atau manipulasi XML sel tabel.
3. **Pengisian Tabel Atribut (Tabel 0):**
   * Pertahankan struktur 8 baris × 3 kolom *borderless*. Seluruh sel dicetak normal (tanpa tebal), termasuk perihal (`Hal`).
4. **Pengisian Tabel Matriks Isu & Rekomendasi (Tabel 1):**
   * Isi baris data dengan mempertahankan properti asli sel: border atas/bawah header tebal ($6\text{ sz}$), garis pemisah baris abu-abu tipis ($4\text{ sz}$, warna `#D3D3D3`), tanpa border samping, dan shading `#F2F2F2`.
   * Teks kolom nomor: alignment **Center**, font Arial 10 pt.
   * Teks kolom isu & rekomendasi: alignment **Justify**, font Arial 10 pt.
5. **Penjagaan Blok Autentikasi (wajib):** setelah DOCX dibangun, jalankan `.venv/bin/python scripts/ops/fit_autentikasi_nota.py NASKAH.docx` atau `make naskah-fit NASKAH=...`. Alat memeriksa apakah paragraf penutup dan blok tanda tangan berada pada halaman terakhir yang sama; bila terpisah, margin bawah digeser bertahap dari baku 2,5 cm menuju 1,5 cm. Keluaran `exit 1` berarti tidak ada margin yang memenuhi — padatkan naskah, jangan memaksakan margin.
6. **Verifikasi Integritas Pasca-Eksekusi:**
   * Sebelum menyerahkan hasil ke pengguna, jalankan **`make naskah-check NASKAH=<berkas.docx>`** (pembungkus `scripts/ops/lint_naskah_docx.py`). Gate ini memeriksa placeholder, sapaan, tebal/garis bawah, font non-Arial, page break yatim, media tak terpakai, nomor manual, dan penanda nomor kosong. Lewat MCP, tool **`docx_inspect`** (`profile="nota"`) memberi hasil yang sama.
   * Pastikan berkas hasil dapat dibuka sempurna tanpa dialog perbaikan (repair prompt) di Microsoft Word.

---

## 📦 5. Pembelahan Deliverable: Fungsi, Bukan Volume

Ketika satu kegiatan menuntut dua audiens, pisahkan berdasarkan **fungsi dokumen**, bukan banyaknya data:

| | Naskah resmi (ke pimpinan) | Dokumen kerja (ke pelaksana) |
|---|---|---|
| Isi | Keputusan, komitmen, jadwal yang mengikat unit | Rincian indikator, matriks data dukung, daftar periksa |
| Bentuk | Nota Dinas DOCX + PDF, ringkas 1–2 halaman | Laporan HTML satu berkas, boleh panjang |
| Sumber | Satu konstanta fakta yang sama | Konstanta fakta yang sama |

**Larangan:** menulis ulang nilai (nama, jabatan, tanggal, tautan) di templat HTML/DOCX secara literal. Ambil dari sumber fakta yang sama agar dua keluaran tidak menyimpang. Keputusan dan komitmen **wajib** berada di naskah resmi; detail data tidak boleh menyeret komitmen ke dokumen kerja.

## 🔍 6. Protokol Verifikasi Kanon (Geometri, Bukan Kesan Visual)

1. Ambil naskah **bertanda tangan terakhir** sebagai acuan, bukan template lama.
2. Ukur posisi objek pada PDF acuan dengan tool MCP **`pdf_geometry`** (kapabilitas `office_arsip_internal`): kirim `file_path` dan `kata_kunci` (mis. `["Pelaksanaan Kegiatan", "Lady Diana"]`), lalu baca `x` pada `cocok`. Margin kiri A4 = 70,9 pt. Cadangan CLI: `pdftotext -bbox`.
3. Bandingkan dengan PDF hasil generator untuk objek kunci: penanda judul, teks judul, penanda butir, teks butir, dan blok tanda tangan.
4. Toleransi kanon: **≤ 0,1 pt**. Jika meleset, perbaiki generator — jangan menambal DOCX hasil.
5. Catat hasil ukur di laporan QA; jangan menyatakan "sudah sesuai" tanpa angka.
6. Bila pemilik data menyunting DOCX langsung di Word, baca perubahannya dengan tool **`docx_diff`** (`path_a` = hasil generator, `path_b` = berkas suntingan). Selisih `left_pt`, `num_id`, `tebal`, atau `first_pt` adalah kanon baru yang harus masuk generator, bukan ditambal manual.
7. Jalankan audit struktur dengan tool **`docx_inspect`** (`profile="nota"`, `include_paragraphs=true`) atau `make naskah-check`; keduanya memakai logika yang sama.

**Jebakan yang sudah terbukti:** Word menyimpan ulang dokumen (ukuran berkas berubah drastis, media tak terpakai dibuang, nomor manual dikonversi menjadi numbering). Karena itu bandingkan **properti paragraf dan geometri**, bukan hash berkas — DOCX tidak byte-deterministik.

**Catatan operasional:** tool baru hanya muncul setelah server office di-restart (`make restart` atau restart unit office).

## 🧾 7. Jejak Audit Wajib

- Simpan manifest SHA-256 berkas bukti di `storage/arsip_korespondensi/<kegiatan>/SHA256SUMS.txt` dan verifikasi dengan `sha256sum -c`.
- Perbarui laporan QA (`storage/reports/…qa…md`) setiap kali artefak diregenerasi: hash, ukuran, jumlah halaman, dan daftar bagian yang **tidak** terverifikasi.


> **ATURAN WAJIB SAPAAN:** DILARANG menggunakan kata sapaan `"Bapak"`, `"Ibu"`, atau `"Saudara"` baik pada tabel atribut (`Yth.`, `Dari`, `Tembusan`) maupun di seluruh batang tubuh dan penutup Nota Dinas/Surat Dinas. Gunakan langsung nama jabatan secara lugas.
