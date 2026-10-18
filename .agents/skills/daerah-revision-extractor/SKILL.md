---
name: daerah-revision-extractor
description: SOP dan engine ekstraksi berpresisi tinggi untuk dokumen saran dan masukan Pemerintah Daerah (Provinsi, Kabupaten, dan Kota) terhadap revisi UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah. Meliputi segmentasi 6 bagian kanonik, schema agility multi-OPD (5/6/7 kolom), fusi sel/baris terpotong antarhalaman (cross-boundary stitching), penanganan kajian yuridis sektoral, serta gate audit visual sebelum sinkronisasi pgvector.
---

# 🏛️ SKILL: Daerah Revision Document Extractor & Multi-Schema Synthesizer

> [!NOTE]
> **TERINTEGRASI KE DALAM STANDAR UNIVERSAL (TASK-198):**  
> Skill ini kini telah diharmonisasikan dan diserap ke dalam **[`universal-document-extractor`](../universal-document-extractor/SKILL.md)** sebagai profil implementasi *Arketipe II (Tabular Kompleks & Multi-Schema)* dan *Arketipe III (Kajian Yuridis Sektoral)*. Untuk tugas ekstraksi lintas dokumen (paparan, regulasi, laporan, spreadsheet, naskah dinas), prioritaskan rujukan kanonikal `universal-document-extractor`.

> **Otoritas Dokumen:** Korpus Saran & Masukan Pemerintah Daerah (38 Provinsi & Kab/Kota se-Indonesia)  
> **Unit Pengampu:** Ditjen Bina Pembangunan Daerah & Ditjen Otonomi Daerah Kemendagri  
> **Standar Rekonstruksi:** High-Fidelity Regional Hybrid Document & Multi-Schema Preservation  
> **Lokasi Rujukan:** `.agents/skills/daerah-revision-extractor/`  
> **Standar Induk:** `.agents/skills/universal-document-extractor/`

---

## 🎯 1. Tujuan & Filosofi Operasional

Skill ini digunakan oleh AI Agent saat melakukan audit, ekstraksi, penyusunan, dan rekonstruksi berkas saran/masukan perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah yang bersumber dari **Pemerintah Daerah (Provinsi, Kabupaten, atau Kota)**.

### Perbedaan Mendasar dengan Dokumen K/L:
Dokumen K/L umumnya disusun oleh 1 kementerian/lembaga dengan format tabel yang seragam dari awal hingga akhir. Sebaliknya, **dokumen daerah adalah dokumen hibrida multi-OPD (*composite multi-department document*)**:
1. Merupakan kompilasi usulan dari beragam Organisasi Perangkat Daerah (Dinas/Biro/Badan di daerah).
2. Jumlah kolom tabel berfluktuasi per dinas (skema 5, 6, hingga 7 kolom).
3. Tabel memuat isu sektoral spesifik (misal: perizinan kapal & TPI di Kelautan).
4. Menyisipkan naskah kajian yuridis murni (*legal analysis*) di bawah tabel atau di antara lampiran (misal: justifikasi Seni Budaya pada Dinas Pendidikan, kajian Bandara Regional pada Dinas Perhubungan).

---

## 🏗️ 2. Taksonomi 6 Zona Kanonik Dokumen Daerah

Setiap dokumen masukan daerah tebal (puluhan hingga ratusan halaman) **WAJIB** diurai ke dalam 6 zona arsitektur berikut:

```text
┌────────────────────────────────────────────────────────────────────────┐
│               ARSITEKTUR KANONIK DOKUMEN MASUKAN DAERAH                │
├────────────────────────────────────────────────────────────────────────┤
│ 1. BAGIAN I   : Surat Pengantar Resmi Kepala Daerah / Sekda            │
│ 2. BAGIAN II  : Matriks Batang Tubuh UU 23/2014 (Format 5 Kolom)       │
│ 3. BAGIAN III : Lampiran Urusan Konkuren Multi-Sektor (Multi-Schema)   │
│ 4. BAGIAN IV  : Matriks Sub-Sektor Khusus (Contoh: Pelayaran & Hubdat) │
│ 5. BAGIAN V   : Kajian Yuridis Sektoral & Preseden Daerah (Narasi)     │
│ 6. BAGIAN VI  : Matriks Sub-Sektor Penutup (Contoh: Koperasi & UMKM)   │
└────────────────────────────────────────────────────────────────────────┘
```

### Rincian Tiap Zona:

1. **Bagian I: Surat Pengantar Resmi (*Cover Letter*)**
   - Wajib mengekstrak: Kop Lambang Daerah, Nomor Surat, Tanggal Surat, Perihal, Pejabat Penandatangan (Gubernur/Sekda), NIP, Pangkat/Golongan, serta Yth. Menteri Dalam Negeri c.q. Dirjen Otda / Dirjen Bangda.

2. **Bagian II: Matriks Inventarisasi Permasalahan Batang Tubuh**
   - Berisi pasal-pasal batang tubuh UU 23/2014 (misal: Pasal 1 s.d. Pasal 411).
   - Format standar 5 kolom:
     `| No | Substansi Undang-Undang | Permasalahan | Rekomendasi/Usul Perubahan | Keterangan |`

3. **Bagian III: Lampiran Pembagian Urusan Konkuren Multi-Sektor**
   - Dipilah per sektor dinas otonom (Sosial, Budaya, Pariwisata, Ekraf, Kehutanan, Kelautan/Perikanan, ESDM, Kominfo/Digital, Kesehatan, Pendidikan).
   - Mengikuti **Schema Agility**: jangan memaksakan skema kaku. Kolom bervariasi antara 5 kolom, 6 kolom, atau 7 kolom sesuai struktur dinas pengusul.

4. **Bagian IV: Matriks Sub-Sektor Perhubungan & Infrastruktur**
   - Menangani tabel komparasi teknis perhubungan darat, laut/pelayaran, dan udara.

5. **Bagian V: Kajian Yuridis Sektoral & Preseden Daerah**
   - Narasi hukum pembagian urusan konkuren, dasar hukum sektoral (misal UU Penerbangan, PP Kebandarudaraan), dan dasar historis/yuridis pengelolaan aset daerah (seperti PKS Bandara / Pelabuhan Regional).

6. **Bagian VI: Matriks Sektor Penutup**
   - Sub-urusan ekonomi kerakyatan/koperasi, penanaman modal, atau kepegawaian daerah.

---

## ⚡ 3. Empat Prinsip Rekonstruksi Hibrida

### 1. Prinsip *Rigid Grid Boundary Isolation* (Isolasi Batas Grid — Dilarang Geser Kolom)
- **Batas Horizontal Kolom Bersifat Mutlak:** Teks yang secara geometris berada di dalam kotak kolom X (misal: kolom *Permasalahan*) **WAJIB** tetap berada di kolom X pada tabel Markdown akhir.
- **Larangan Intervensi Editorial Berlebihan (*Over-Editorializing*):** DILARANG KERAS memindahkan potongan kalimat atau paragraf dari satu kolom ke kolom lain (misalnya memindahkan frasa *"Ruang lingkup permasalahan"* dari kolom Permasalahan ke kolom Substansi) dengan dalih mempercantik format.
- **Larangan Label Metadata Fiktif:** DILARANG mengarang label buatan (seperti `**Materi:**`, `**Topik:**`, atau `**Ruang Lingkup:**`) yang tidak tertulis secara eksplisit pada dokumen asli.

### 2. Prinsip *Schema Agility* (Kelenturan Skema Multi-OPD)
Dilarang memotong atau menambahkan kolom kosong secara acak ketika menemukan tabel dengan jumlah kolom berbeda di tengah dokumen.
- **Tabel 5 Kolom Standar:** `No | Sub Urusan | Pusat | Provinsi | Kab/Kota`
- **Tabel 6 Kolom:** `No | Sub Urusan | Pusat | Provinsi | Kab/Kota | Saran dan Masukan (Keterangan)`
- **Tabel 7 Kolom (Kasus Kominfo & Digital):**  
  `No | Sub Urusan (Eksisting) | Sub Urusan (Usulan) | Kewenangan Pusat (Eksisting) | Kewenangan Pusat (Usulan) | Kewenangan Provinsi (Eksisting) | Kewenangan Provinsi (Usulan)`

### 3. Prinsip *Cross-Boundary Stitching* (Penyambungan Lintas Halaman Vertikal)
Batas halaman fisik PDF (*page break*) sering membelah sel tabel atau paragraf hukum:
- **Teks Sel Terbelah Vertikal:** Jika baris pertama halaman berikutnya tidak memiliki nomor urut dan konteksnya melanjutkan sel sebelumnya (misal: *"Usaha Perikanan yang sangat besar dan semua harus dijaga..."*), teks tersebut **WAJIB** digabungkan ke baris atasnya (*merge cell rows*) pada kolom yang bersesuaian.
- **Paragraf Narasi Terpotong:** Jika kalimat terpotong di akhir halaman (misal di akhir Halaman Cetak 63: *"Ayat (4): Kegiatan tersebut dapat dilakukan atas inisiatif instansi Pemerintah..."*), baris pembuka halaman berikutnya (*"Perubahan ini menunjukkan secara eksplisit..."*) harus disambung mengalir tanpa header tabel palsu.
- **Kalimat Menyeberang Bab:** Jika kalimat penutup suatu kajian menyeberang ke halaman berikutnya sebelum judul bab baru, kembalikan kalimat tersebut ke bab asalnya (jangan biarkan bercampur dengan header bab baru).

### 4. Prinsip Preservasi Kesalahan Ketik (*Typo Preservation with Notes*)
- Kesalahan ketik dari dokumen asli birokrasi (misal: *"perubaban"*, *"Pemerintah kewenangan"*, *"yag"*, *"menjadika periksa"*, *"Pemeirintah"*) dipertahankan di dalam teks utama demi keabsahan otentisitas dokumen negara.
- Catatan pembetulan diberikan pada catatan kaki (*footnotes*) atau *metadata notes*.

---

## 🔬 4. Standar Operasional Baku (SOP) Ekstraksi PDF Digital Bertabel Kompleks

Khusus untuk dokumen daerah yang bertipe **PDF Digital Murni** (*native vector PDF*, bukan hasil scan):

### 1. Triage Dini: Digital Vector vs Scanned Raster
- Lakukan inspeksi layer teks dengan PyMuPDF (`len(page.get_text()) >= 40`).
- **Larangan Keras OCR:** Jika dokumen memiliki layer teks digital dan garis batas vektor, **DILARANG menggunakan OCR** (RunPod OCR / Tesseract). OCR akan menurunkan akurasi kata, lambat, dan merusak koordinat tabular.

### 2. Deterministic Coordinate Extraction (Batas Kolom Eksplisit)
- Jangan bergantung pada auto-detection garis default yang mudah terkecoh oleh sub-header atau teks bergaris bawah.
- Ekstrak koordinat garis vertikal dominan menggunakan `pdfplumber` (`explicit_vertical_lines`):
  - **Matriks Batang Tubuh (5 Kolom):** Kunci koordinat X untuk `No`, `Substansi`, `Permasalahan`, `Rekomendasi/Usul`, dan `Keterangan`.
  - **Matriks Urusan Konkuren (5 Kolom):** Kunci koordinat X untuk `No`, `Sub Urusan`, `Pusat`, `Provinsi`, dan `Kabupaten/Kota`.
- Atur parameter `snap_tolerance=3` dan `join_tolerance=3` agar garis terhubung dengan sempurna.

### 3. Penanganan Sel Multi-Baris & Cross-Page Stitching
- Ubah karakter `\n` internal di dalam sel menjadi `<br>` agar seluruh isi sel tetap berada dalam satu baris tabel Markdown (`| ... | ... |`).
- Sambungkan baris terpotong antarhalaman fisik (*page break*): jika baris pertama pada halaman berikutnya tidak memiliki nomor urut dan bukan judul bab/pasal baru, sambungkan (*merge*) teksnya ke baris sebelumnya pada kolom yang bersesuaian.

### 4. Pemisahan Cerdas Matriks vs Narasi/Kajian Sektoral
- Untuk bidang urusan yang tidak memiliki usulan matriks melainkan berupa narasi/kajian hukum (*Catatan Umum Permasalahan*, *Saran*, *Masukan*):
  - **DILARANG** memaksakan teks narasi panjang ke dalam sel tabel sempit yang berakibat pada table bleed / grid collapse.
  - Sajikan naskah tersebut sebagai **Catatan Permasalahan & Kajian Sektoral** berbutir dan berparagraf rapi di bawah judul bidang terkait.

### 5. Penanganan Halaman Bersama (*Shared Page Boundary*)
- Jika dua bidang berbagi satu halaman fisik (misal: akhir tabel Bidang EE di bagian atas dan awal Bidang FF di bagian bawah):
  - Gunakan koordinat vertikal $y$ judul bidang baru ($y_{\text{title}}$) sebagai pembatas.
  - Baris tabel dengan $y < y_{\text{title}}$ dialokasikan ke bidang sebelumnya, sedangkan konten dengan $y \ge y_{\text{title}}$ dialokasikan ke bidang baru.

### 6. Isolasi Blok Penutup & Sertifikat Elektronik BSrE
- Tanda tangan kepala daerah/sekda dan watermark/catatan sertifikasi BSrE ditarik keluar dari tabel/catatan dan ditempatkan secara terhormat di **BAGIAN V: PENUTUP RESMI & OTENTIKASI SERTIFIKAT ELEKTRONIK**.

### 7. Heuristic Cell-Length Header Gate (Anti-False-Positive Header Drop)
- **Anomali Halaman Lanjutan:** Banyak halaman sambungan tabel di PDF digital (seperti halaman tengah multi-halaman urusan Kehutanan, Ekraf, Kelautan) **TIDAK memiliki baris header fisik**, melainkan langsung dibuka oleh baris data di indeks `row_index == 0`.
- **Jebakan Filter Naive:** Jika skrip memakai filter kata kunci naive (`if "PEMERINTAH PUSAT" in row or "SUB URUSAN" in row: drop`), baris data substantif yang kebetulan membahas kewenangan pemerintah pusat atau menyebut sub-urusan akan terbuang secara salah (*silent data drop*).
- **Aturan Emas:** Baris header tabel yang sah HANYA berisi judul kolom pendek.
  ```python
  def is_real_table_header(row_index, row):
      # Jika ADA satu sel saja yang panjang teksnya > 35 karakter,
      # 100% ini adalah BARIS DATA SUBSTANTIF, BUKAN HEADER!
      if any(len(clean_cell(c)) > 35 for c in row):
          return False
      if row_index == 0 and any(kw in clean_cell(row[0]).upper() for kw in ["NO", "SUB URUSAN", "MATERI"]):
          return True
      return False
  ```

### 8. Stream Forensics Verbatim Validation (Audit Aliran Karakter Murni)
- Menghitung baris atau token kata sering menipu karena perbedaan whitespace, bullet, atau format markdown.
- **Standar Uji Verbatim 100.00%:** Konversi seluruh naskah Markdown menjadi aliran string alfanumerik kontinu (`re.sub(r'[^a-z0-9]', '', text.lower())`). Uji setiap baris substantif dari seluruh halaman PDF sumber. Seluruh naskah wajib mencapai skor transfer **100.00%** sebelum dinyatakan selesai.

### 9. Pencegahan Catastrophic Regex Backtracking pada Berkas Raksasa
- Pada berkas Markdown hasil ekstraksi berukuran besar (> 100 KB / 70+ halaman), hindari regex tabel bersarang dengan flag `re.DOTALL` (seperti `r'(\|.+?\|\n(?:\|.+?\|\n?)+)'`) karena akan memicu *catastrophic backtracking* yang membuat proses CPU membeku (*freeze*).
- Gunakan pendekatan *line-by-line state machine* deterministik berbasis batas baris tegas (`^\|.*\|$`).

---

## 🎯 5. Hirarki 5 Prioritas Rekonstruksi Naskah

Saat terjadi keraguan antara estetika tampilan dan kepatuhan dokumen, agen **WAJIB** mematuhi urutan prioritas berikut:

$$\text{Prioritas 1 (Grid Geometry)} \longrightarrow \text{Prioritas 2 (Cross-Page Stitching)} \longrightarrow \text{Prioritas 3 (Literal Typo Preservation)} \longrightarrow \text{Prioritas 4 (Markdown Styling)} \longrightarrow \text{Prioritas 5 (Quality Gate)}$$

1. **Prioritas 1: Geometri Grid & Batas Sel (Grid-Fidelity)**  
   Menjamin bahwa posisi horizontal teks tidak pernah melompat keluar dari kolom aslinya.
2. **Prioritas 2: Rekonsiliasi Vertikal Antarhalaman (Cross-Boundary Stitching)**  
   Menyambungkan baris sel tabel dan narasi yang terbelah batas halaman fisik menjadi satu kesatuan utuh.
3. **Prioritas 3: Preservasi Karakter Asli & Typo (Literal Accuracy)**  
   Mempertahankan redaksional asli tanpa menambahkan frasa atau label meta fiktif.
4. **Prioritas 4: Penataan Keterbacaan Semantik (Markdown Styling)**  
   Memberikan format cetak tebal (`**`), garis baru (`<br>`), dan daftar berbutir (*bullet/numbering*) untuk memudahkan pembaca manusia tanpa merusak batas kolom.
5. **Prioritas 5: Validasi Silang & Persetujuan Pengguna (Quality Gate)**  
   Audit mandiri visual dan konfirmasi eksplisit dari pengguna sebelum data disinkronisasi ke memori persisten.

---

## 🛡️ 6. Guardrail Integritas Database & RAG (Zero-Naive-Vectorization)

Sebelum memasukkan data dokumen daerah ke dalam memori jangka panjang (LTM / PostgreSQL pgvector):
1. **DILARANG KERAS Menjalankan Vektorisasi Otomatis (Naive Chunking)** langsung dari berkas PDF mentah.
2. Vektorisasi hanya diizinkan jika berkas telah berhasil direkonstruksi menjadi berkas Markdown Kanonik di:
   `storage/reports/saran_masukan_daerah_extracted/<nomor>_<nama_daerah>.md`
3. Berkas Markdown tersebut harus:
   - Bersih dari nomor halaman mengambang (*isolated page numbers*).
   - Bersih dari pengulangan header tabel di setiap halaman.
   - Memiliki metadata YAML frontmatter lengkap.
   - **Telah disetujui secara visual oleh pengguna (*Human-in-the-Loop Approval*)**.

### Protokol Clean Refresh & Anti-Orphan Chunks:
- Rekonstruksi dokumen yang disempurnakan (misal dari unstitched ke stitched) mengubah jumlah baris chunk secara drastis.
- Perintah `INSERT ... ON CONFLICT (id) DO UPDATE` **TIDAK MENGHAPUS** chunk lama yang ID-nya sudah tidak diproduksi lagi.
- Agen **WAJIB** menjalankan pembersihan scoped (`DELETE FROM knowledge_documents WHERE id LIKE 'daerah_sarmak_<nomor>_%'`) sebelum meng-insert chunk baru agar database tidak tercemar oleh data usang (*orphan / zombie chunks*).

### Structure-Aware Chunking Multi-Tier:
Pembagian chunk hukum daerah wajib mengikuti taksonomi 3-Tier:
- **Tier 1 (Overview Chunk):** Kop dinas, nomor surat, perihal, dan penandatangan untuk temu-balik kelembagaan.
- **Tier 2 (Matriks Kewenangan Chunk):** 1 baris sub-urusan per chunk lengkap dengan komparasi kewenangan Pusat, Provinsi, dan Kabupaten/Kota.
- **Tier 3 (Kajian Yuridis / Sub-Bab Chunk):** Narasi telaah pertimbangan hukum, rujukan regulasi sektoral, dan preseden daerah.

---

## 📋 7. Checklist Verifikasi Visual Sebelum Selesai

Setiap agen wajib melakukan audit mandiri (*self-check*) terhadap dokumen yang direkonstruksi:
- [ ] Surat pengantar memiliki kop, nomor surat, perihal, tanggal, dan tanda tangan lengkap.
- [ ] Bagian Batang Tubuh memuat pasal-pasal secara kronologis tanpa lompatan halaman kosong.
- [ ] **Isolasi Batas Grid Terjaga:** Tidak ada kalimat/frasa dari kolom Permasalahan yang melompat ke kolom Substansi, dan tidak ada penambahan label fiktif (`**Materi:**`, dll).
- [ ] **Bebas False-Positive Header Drop:** Tabel lanjutan tanpa header fisik tidak membuang baris data substantif (dilindungi oleh Heuristic Cell-Length Gate).
- [ ] **Uji Verbatim Stream 100.00%:** Seluruh teks substantif dari PDF sumber terbukti hadir utuh di berkas Markdown tanpa klausa yang hilang.
- [ ] Setiap bidang urusan memiliki header dan jumlah kolom yang sesuai dengan konten dinasnya.
- [ ] Seluruh sel tabel yang terpotong antarhalaman telah tersambung utuh di baris yang sama (menggunakan `<br>` untuk baris bertingkat).
- [ ] Naskah narasi justifikasi hukum tidak terpotong atau tercampur dengan baris tabel.
- [ ] Tidak ada baris tabel nyasar ke bidang lain pada halaman yang berbagi dua bidang (*shared page*).
- [ ] Kesalahan ketik asli birokrasi dipertahankan dengan setia.
- [ ] Tanda tangan pejabat dan sertifikat BSrE berada di Bagian V Penutup resmi.
- [ ] **Vektorisasi Bersih (*Clean Refresh*):** Ingesti ke PostgreSQL pgvector telah membersihkan sisa chunk lama agar bebas dari orphan/zombie chunks.
- [ ] Tidak ada kode Mermaid mentah di chat (patuhi Protokol 10).
- [ ] Tidak ada penggunaan perintah `sudo` di dalam workspace (patuhi Protokol 7).

---

## 🛠️ 8. Tooling & Script Suite Reference

Skill ini didukung oleh modul Python production-grade siap pakai di `.agents/skills/daerah-revision-extractor/scripts/`:

```text
.agents/skills/daerah-revision-extractor/scripts/
├── __init__.py                   # Package exports & public API
├── heuristic_header_filter.py    # HeuristicHeaderFilter (is_real_table_header, cell > 35 rule)
├── cross_boundary_stitcher.py    # CrossBoundaryRowStitcher (stitch_table_rows, format_cells_to_markdown)
├── stream_forensics_validator.py # StreamForensicsValidator (validate_document, 100% continuous stream match)
├── daerah_extractor_engine.py    # DaerahRevisionExtractor (triage digital vs scan, multi-zone extractor)
└── daerah_pgvector_ingester.py   # DaerahPgvectorIngester (clean-refresh & 3-tier structure-aware chunking)
```

### 1. Penggunaan via Python API:

```python
import sys
sys.path.insert(0, ".agents/skills/daerah-revision-extractor")

from scripts import (
    DaerahRevisionExtractor,
    StreamForensicsValidator,
    DaerahPgvectorIngester
)

# 1. Ekstraksi dengan proteksi header heuristik & cross-boundary stitching
extractor = DaerahRevisionExtractor("path/to/dokumen_daerah.pdf")
rows = extractor.extract_tables_with_stitching(start_page=2, end_page=26, num_cols=5)

# 2. Uji Verbatim 100.00% Stream Forensics
audit_result = StreamForensicsValidator.validate_document("path/to/dokumen.pdf", "path/to/hasil.md")
print(f"Skor Verbatim: {audit_result['accuracy_pct']}% | Sempurna: {audit_result['is_perfect']}")

# 3. Ingesti Bersih ke PostgreSQL pgvector
ingester = DaerahPgvectorIngester(db_url="postgresql://...", ollama_url="http://127.0.0.1:11434")
summary = ingester.ingest_folder("storage/reports/saran_masukan_daerah_extracted", clean_refresh=True)
print(f"Terindeks: {summary['success']} chunks | Orphan lama dibersihkan: {summary['deleted_stale']}")
```

### 2. Penggunaan via Command Line Interface (CLI):

```bash
# 1. Cek info dan layer dokumen PDF (Digital Text Native vs Scan OCR)
python .agents/skills/daerah-revision-extractor/scripts/daerah_extractor_engine.py <pdf_path> --info

# 2. Ekstraksi tabel rentang halaman tertentu dengan proteksi header & stitching
python .agents/skills/daerah-revision-extractor/scripts/daerah_extractor_engine.py <pdf_path> --pages 2-26 --cols 5 --out output_tabel.md

# 3. Validasi forensik stream kontinu 100.00% verbatim transfer
python .agents/skills/daerah-revision-extractor/scripts/stream_forensics_validator.py <pdf_path> <md_path> --threshold 99.0

# 4. Uji parsing chunk sebelum masuk database (Dry-Run Mode)
python .agents/skills/daerah-revision-extractor/scripts/daerah_pgvector_ingester.py --dir storage/reports/saran_masukan_daerah_extracted --dry-run

# 5. Eksekusi ingesti penuh dengan pembersihan chunk usang (Clean-Refresh)
python .agents/skills/daerah-revision-extractor/scripts/daerah_pgvector_ingester.py --dir storage/reports/saran_masukan_daerah_extracted --clean-refresh
```

