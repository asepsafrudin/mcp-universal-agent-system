---
name: universal-document-extractor
description: SOP dan engine ekstraksi dokumen universal berpresisi tinggi (lossless, 100% verbatim, preservasi semantik visual tipografi, dan kelenturan multi-format). Mengekstraksi naskah dinas/korespondensi resmi, tabel matriks kompleks/DIM, dokumen regulasi/perundang-undangan, laporan evaluasi/naskah akademik, materi paparan/slide deck, serta lembar kerja spreadsheet dari sumber data manapun tanpa diskriminasi asal lembaga.
---

# 🌐 SKILL: Universal Document Extractor & High-Fidelity Synthesizer

> **Otoritas Dokumen:** Seluruh Dokumen Negara, Kebijakan, Regulasi, Laporan, Paparan, dan Data Sektoral  
> **Standar Rekonstruksi:** Lossless, 100% Verbatim, Rigid Grid Geometry, Visual Typography Preservation  
> **Lokasi Rujukan:** `.agents/skills/universal-document-extractor/`  
> **MCP Tool Reference:** `mcp-unified` → `universal_document_extract`, `universal_document_triage`

---

## 🎯 1. Filosofi & Visi Universalitas

Skill ini didesain untuk **menghilangkan dikotomi asal sumber data**. Sebelumnya, sistem memisahkan penanganan dokumen antara Pemerintah Daerah (`daerah-revision-extractor`) dan Kementerian/Lembaga (`kl-revision-extractor`). Di dunia nyata, batasan ini bersifat semu dan membatasi skalabilitas sistem. 

**Visi Inti Ekstraksi Universal:**
> *"Mengekstrak data dari dokumen manapun tanpa kehilangan makna, 100% verbatim, mempertahankan tata letak geometris/tabular, merekam semantik visual (merah/coret/tebal), serta menjaga integritas metadata sumber secara independen."*

Ekstraksi tidak ditentukan oleh *siapa yang membuat*, melainkan oleh **Arketipe Geometris & Semantis Dokumen**:
1. **Arketipe I:** Naskah Dinas & Korespondensi Resmi (Surat Pengantar, Nota Dinas, Keputusan, Disposisi).
2. **Arketipe II:** Tabular Kompleks & Matriks Kebijakan/DIM (Tabel 5, 6, 7, 8 kolom, komparasi norma, matriks aksi).
3. **Arketipe III:** Dokumen Naratif Regulasi, Kebijakan & Naskah Akademik (UU, PP, Perda, Naskah Akademik berbab, Policy Brief).
4. **Arketipe IV:** Dokumen Paparan & Presentasi Visual (Slide Deck PPTX, PDF Paparan Landscape 16:9 / 4:3, Card Visual).
5. **Arketipe V:** Lembar Kerja & Data Numerik (Spreadsheet XLSX/CSV multi-sheet, pagu anggaran, data statistik).

---

## ⚖️ 2. Tujuh Hukum Invarian Ekstraksi Universal (The 7 Invariant Laws)

Setiap proses ekstraksi oleh AI Agent **WAJIB** tunduk pada 7 hukum invarian berikut tanpa pengecualian:

### 1. Hukum Isolasi Batas Grid Mutlak (*Rigid Grid Boundary Isolation*)
- Batas koordinat horizontal kolom tabel adalah **mutlak**. Teks yang secara geometris berada di kolom $X$ (misal: kolom *Permasalahan*) **DILARANG KERAS** bocor atau dipindahkan ke kolom $Y$ (misal: kolom *Substansi*).
- **Anti Over-Editorializing:** Dilarang merombak susunan kalimat antar-kolom dengan dalih merapikan teks.
- **Larangan Label Fiktif:** DILARANG mengarang label buatan (seperti `**Materi:**`, `**Topik:**`, `**Ruang Lingkup:**`) yang tidak tertulis eksplisit di dokumen sumber.

### 2. Hukum Kelenturan Skema (*Schema Agility & Multi-Schema Dynamism*)
- Dokumen tebal sering kali memuat beberapa tabel dengan struktur kolom yang berbeda (misal: Bab I memakai 5 kolom, Lampiran Perhubungan memakai 6 kolom, Lampiran Kominfo memakai 7 kolom, Lampiran KKP memakai 8 kolom).
- **Dilarang Memaksakan Skema Kaku:** Perlakukan setiap bagian tabel sesuai jumlah kolom aslinya. Jangan pernah memotong kolom atau menambahkan kolom kosong semu.
- **Larangan Mutlak Menghapus Kolom (*Zero Column Drop*):** Setiap nama kolom (*header*) pada tabel sumber **WAJIB hadir** pada output. Menghilangkan sebuah kolom (mis. kolom `NSPK/Aturan`) **dilarang keras** meskipun seluruh baris output "konsisten" tanpa kolom tersebut. Diverifikasi otomatis oleh *Column Inventory Parity* (§5).

### 3. Hukum Penyambungan Batas Halaman Vertikal (*Cross-Boundary Stitching & Continuity*)
- Batas fisik halaman (*page break*) sering membelah sel tabel atau paragraf naratif menjadi dua bagian.
- **Tabel:** Jika baris pertama di halaman baru tidak memiliki nomor urut dan konteksnya melanjutkan sel sebelumnya, teks tersebut **WAJIB digabungkan ke sel baris induk di atasnya** (*merge row continuity*). Header kolom berulang di setiap awal halaman baru wajib disaring dan dihapus agar tabel tetap menjadi satu kesatuan utuh.
- **Naratif:** Paragraf atau kalimat yang terbelah di dasar halaman wajib disambungkan secara mengalir (*continuous flow*) tanpa jeda tanda hubung patah (*hyphenation de-breaking*).

### 4. Hukum Semantik Visual & Tipografi Hukum (*Visual Typography Preservation*)
- Gaya visual bukan sekadar pemanis, melainkan **norma yuridis**:
  - Teks Merah (RGB `#FF0000` / `#C00000`) = Usulan norma baru $\rightarrow$ `<span style="color:red">usulan baru</span>`.
  - Teks Dicoret (*Strikethrough*) = Norma eksisting yang dihapus/dicabut $\rightarrow$ `~~klausul dicabut~~`.
  - Teks Tebal + Bergaris Bawah = Tajuk sub-klaster kewenangan $\rightarrow$ `**<u>Tajuk Klaster:</u>**`.
  - Teks Miring (*Italic*) = Istilah latin, asing, atau doktrin $\rightarrow$ `*de jure*`, `*lex specialis*`.
- DILARANG meratakan (*flattening*) warna font dan coretan menjadi teks polos biasa!

### 5. Hukum Pemisahan Asal Dokumen & Provenans (*Decoupled Provenance & Sovereign Metadata*)
- Metadata pencipta asli dokumen wajib diisolasi dari pihak perantara birokrasi.
- Contoh: Jika berkas usulan berasal dari *Kementerian Sosial* namun dikirimkan melalui disposisi *Dirjen Otda Kemendagri*, asal instansi sah adalah **Kementerian Sosial**, bukan Kemendagri. Disposisi dicatat terpisah sebagai riwayat transmisi.

### 6. Hukum Preservasi Verbatim & Koreksi Beranotasi (*Verbatim Typo Preservation*)
- Kesalahan ketik (*typo*) otentik dari naskah asli (contoh: *"perubaban"*, *"Pemeritah"*, *"yag"*, *"menjadika periksa"*) **WAJIB DIPERTAHANKAN APA ADANYA** di badan teks utama demi nilai pembuktian otentisitas dokumen negara.
- Koreksi hanya boleh diberikan pada catatan kaki (*footnotes*) atau metadata notes.

### 7. Hukum Kelengkapan Entitas Mutlak (*Zero Entity Loss*)
- Setiap **entitas bernomor** pada dokumen sumber (baris utama bermatriks, pasal, butir usulan) **WAJIB terwakili** minimal satu kali di output. Kehilangan satu entitas bernomor adalah kegagalan **CRITICAL**.
- **Aturan khusus Arketipe II (Matriks):** setiap baris yang memuat nomor pada kolom `No.` (mis. `1.`, `2.`, `3.`) **WAJIB menghasilkan minimal satu unit output** (baris tabel atau butir). DILARANG ada nomor sumber yang hilang total dari hasil.
- **Pengecualian restrukturisasi:** untuk transformasi yang memang mengubah bentuk (mis. atomisasi `md` ke butir `SARM-KL-xx-yyy`), kelengkapan entitas diverifikasi oleh **count-guard tingkat rekaman** (jumlah entitas bernomor sumber == jumlah rekaman output), bukan uji paritas baris mentah. Lihat [`references/atomization_quality_sop.md`](references/atomization_quality_sop.md).
- Diverifikasi otomatis oleh *Entity Completeness Audit* (§5).

---

## 🏛️ 3. Panduan Operasional per Arketipe Dokumen

### 📨 ARKETIPE I: Naskah Dinas & Korespondensi Resmi
- **Karakteristik:** Memuat Kop Lambang Garuda / Lambang Instansi, nomor dinas, sifat, lampiran, hal, tanggal, tujuan (Yth.), isi, dan penandatangan bertanda tangan/stempel.
- **Prosedur Ekstraksi:**
  1. Ekstrak metadata lengkap ke dalam YAML frontmatter:
     ```yaml
     ---
     jenis_dokumen: "Naskah Dinas / Surat Resmi"
     asal_instansi: "Pemerintah Provinsi Jawa Timur"
     nomor_surat: "100.2.1/1234/011.2/2026"
     tanggal_surat: "2026-03-15"
     perihal: "Usulan Perubahan UU 23 Tahun 2014"
     penandatangan:
       nama: "Dr. H. Adhy Karyono, A.Ks., M.AP."
       jabatan: "Penjabat Gubernur Jawa Timur"
       nip: "196704071988031001"
     relasi_berkas:
       lampiran: ["Lampiran_Matriks_Kewenangan.pdf"]
     ---
     ```
  2. Sajikan teks isi surat secara verbatim. Jika ada lembar disposisi, pisahkan di bawah heading terpisah: `## Lembar Disposisi Pimpinan`.

---

### 📊 ARKETIPE II: Tabular Kompleks & Matriks Kebijakan/DIM
- **Karakteristik:** Tabel berkolom banyak (5–8 kolom) yang mengalir puluhan hingga ratusan halaman, memuat komparasi norma atau inventarisasi isu sektoral.
- **Prosedur Ekstraksi:**
  1. **Tentukan Skema Kolom Aktif:** Deteksi lebar dan batas koordinat horizontal masing-masing kolom.
  2. **De-fragmentasi Token:** Satukan kata-kata yang terpecah per baris pada kolom sempit menjadi kalimat utuh.
  3. **Row Continuity Check:** Jika baris pembuka halaman berikutnya tidak memiliki nomor urut dan konteksnya melanjutkan sel sebelumnya, sambungkan ke baris atasnya.
  4. **Contoh Format Output Markdown Bersih:**
     ```markdown
     | No | Sub Urusan | Pemerintah Pusat | Daerah Provinsi | Daerah Kab/Kota | Usulan Perubahan / Catatan |
     |:---|:---|:---|:---|:---|:---|
     | 1. | **Pengelolaan Ruang Laut** | Penetapan NSPK ruang laut nasional. | Pengelolaan ruang laut sampai dengan 12 mil di luar minyak dan gas bumi. | Pemberdayaan masyarakat pesisir dan nelayan kecil. | <span style="color:red">Perlu penegasan kewenangan pengawasan perikanan skala kecil oleh Polsus PWP3K Daerah.</span> |
     ```

---

### 📜 ARKETIPE III: Dokumen Naratif Regulasi, Kebijakan & Naskah Akademik
- **Karakteristik:** Dokumen hukum berstruktur formal (Bab, Bagian, Paragraf, Pasal, Ayat, Huruf, Angka) atau telaahan kebijakan (Naskah Akademik berbab 1–6).
- **Prosedur Ekstraksi:**
  1. Pertahankan struktur kanonik perundang-undangan:
     - `## KONSIDERANS` (Menimbang, Mengingat)
     - `## BATANG TUBUH` (Bab, Pasal, Ayat)
     - `## PENJELASAN` (Umum dan Pasal demi Pasal)
  2. Pertahankan kedalaman indentasi hingga 6 level:
     ```markdown
     1. **BAB I: KETENTUAN UMUM**
        
        **Pasal 1**
        Dalam Undang-Undang ini yang dimaksud dengan:
        1. Pemerintahan Daerah adalah...
        2. Urusan Pemerintahan Konkuren adalah...
           a. Urusan Pemerintahan Wajib:
              1) Pelayanan Dasar
              2) Non-Pelayanan Dasar
     ```
  3. Sambungkan kalimat yang menyeberang halaman tanpa jeda.

---

### 🖥️ ARKETIPE IV: Dokumen Paparan & Presentasi Visual
- **Karakteristik:** Slide deck (PPTX atau PDF landscape 16:9 / 4:3) dengan tata letak non-linier (kartu visual, callout box, perbandingan pilar berdampingan, speaker notes).
- **Prosedur Ekstraksi:**
  1. Strukturkan per halaman slide:
     ```markdown
     ---
     ## Slide 3: Desentralisasi Fiskal & Pembagian Kewenangan
     
     **Sub-Judul:** Arah Kebijakan Transfer ke Daerah (UU HKPD)
     
     ### [Pilar 1: Kewenangan Pusat]
     - Pengalokasian Dana Bagi Hasil (DBH) dan Dana Alokasi Khusus (DAK).
     - Standarisasi pelaporan keuangan berbasis SPBE.
     
     ### [Pilar 2: Kewenangan Daerah]
     - Optimalisasi Pendapatan Asli Daerah (PAD) melalui simplifikasi retribusi.
     - Penguatan belanja modal infrastruktur dasar.
     
     > **Speaker Notes:** Tekankan bahwa pengalihan kewenangan wajib disertai transfer pendanaan sesuai prinsip *money follows program*.
     ---
     ```

---

### 📈 ARKETIPE V: Lembar Kerja & Data Numerik (Spreadsheet)
- **Karakteristik:** Workbook multi-sheet (XLSX, CSV) memuat matriks kuantitatif, pagu alokasi anggaran, atau daftar inventarisasi aset.
- **Prosedur Ekstraksi:**
  1. Ekstrak per sheet dengan pemisah jelas: `## Sheet: {Nama_Sheet}`.
  2. Lakukan *Unmerge Cells*: Duplikasi nilai header gabungan ke semua sel yang terpengaruh agar data tabular tabular tidak kehilangan relasi kunci.
  3. Evaluasi komputasi formula: Gunakan nilai hasil hitung (*calculated value*), bukan rumus mentah (`=SUM(...)`).
  4. Preservasi angka desimal, format persen, dan tanda baca mata uang secara presisi.

---

## 🚦 4. Prosedur Baku Eksekusi 7 Tahap (The 7-Stage Autonomous Lifecycle)

Untuk memastikan proses ekstraksi dapat berjalan secara mandiri (*autonomous*) tanpa membutuhkan intervensi manual berkepanjangan, seluruh agen dan worker wajib mengeksekusi 7 tahap siklus hidup berikut:

```text
┌────────────────────────────────────────────────────────────────────────┐
│             SIKLUS HIDUP 7 TAHAP EKSTRAKSI OTONOM                      │
├────────────────────────────────────────────────────────────────────────┤
│ TAHAP 1: PRE-FLIGHT SANITY & RASTER TRIAGE                             │
│   • Verifikasi eksistensi file & izin baca (Zero Sudo)                 │
│   • Pemeriksaan integritas biner / magic bytes                         │
│   • Deteksi rasio vektor vs scan raster (>30 kata/hal = Vektor)        │
│   • Deteksi sudut rotasi OSD (0°, 90°, 180°, 270°)                     │
│                                                                        │
│ TAHAP 2: ARCHETYPE & SCHEMA FINGERPRINTING                             │
│   • Klasifikasi 5 Arketipe: Korespondensi, Tabular, Regulasi, Paparan, Sheet│
│   • Pemetaan batas koordinat horizontal kolom (x-bounds)               │
│   • Konfigurasi profil penanganan khusus                               │
│                                                                        │
│ TAHAP 3: EXTRACTION WITH VISUAL TYPOGRAPHY                             │
│   • Ekstraksi berbasis koordinat absolut (PyMuPDF / DOCX / PPTX / XLSX)│
│   • Deteksi RGB font merah (#FF0000 -> <span style="color:red">)       │
│   • Deteksi penanda norma dicabut (~~strikethrough~~)                  │
│   • Deteksi tajuk klaster (**<u>bold underline</u>**)                  │
│                                                                        │
│ TAHAP 4: DE-FRAGMENTATION & CROSS-BOUNDARY STITCHING                   │
│   • De-fragmentasi token kata terpotong per baris pada kolom sempit    │
│   • Fusi baris tabel vertikal antarhalaman (merge row continuity)      │
│   • Filter & eliminasi header kolom berulang                           │
│   • Penyambungan naratif menyeberang halaman tanpa hyphen patah        │
│                                                                        │
│ TAHAP 5: DECOUPLED PROVENANCE & SOVEREIGN METADATA                     │
│   • Isolasi pencipta naskah sejati dari birokrasi disposisi perantara  │
│   • Konstruksi Frontmatter YAML kanonikal                              │
│                                                                        │
│ TAHAP 6: AUTOMATED FORENSIC QUALITY GATE                               │
│   • Audit Broken Pipes (harus = 0)                                     │
│   • Audit Label Sintetis Fiktif (harus = 0)                            │
│   • Audit Konsistensi Kolom (harus = 0 drift)                          │
│   • Audit Verbatim Retention (harus >= 95.0%)                          │
│   • Penentuan Skor Mutu (Wajib >= 90% & Zero Critical)                 │
│                                                                        │
│ TAHAP 7: STORAGE ISOLATION & DOWNSTREAM INGESTION                      │
│   • Simpan berkas ke storage/reports/... (Code is Code, Data is Storage)│
│   • Update manifest_ekstraksi.json & INDEX.md                          │
│   • Vektorisasi pgvector (puu:regulasi:pencari / shared_legal)        │
│   • Sanity check pencarian semantik (RAG verification)                 │
└────────────────────────────────────────────────────────────────────────┘
```

> **Catatan Tahap 6:** Gerbang mutu forensik kini juga menjalankan **Entity Completeness Parity (Zero Entity Loss)** dan **Column Inventory Parity (Zero Column Drop)**, serta merekam **hash `sha256` berkas sumber**. Lihat §5 untuk ambang batas lengkap.

---

## 🛡️ 5. Forensic Quality Gate & Definition of Done (DoD)

### 1. Metrik Ambang Batas Kelulusan (Pass/Fail Thresholds)
Sebelum dokumen disimpan ke `storage/` atau di-ingest ke `pgvector`, dokumen **WAJIB** dievaluasi oleh modul `ForensicQualityGate`:
1. **Broken Pipe Count = 0:** Tidak ada baris tabel Markdown yang rusak akibat karakter `|` mentah tanpa escape.
2. **Zero Synthetic Labels = 0:** Tidak ada label rekaan AI (`**Materi:**`, `**Topik:**`, `**Analisis AI:**`).
3. **Column Count Drift = 0:** Setiap baris pada tabel Markdown memiliki jumlah kolom yang tepat sama dengan headernya.
4. **Verbatim Lexical Retention $\ge 95.0\%$:** Tidak ada kata atau frasa substansial yang hilang dari dokumen sumber.
5. **Quality Score $\ge 90.0\%$:** Nilai mutu agregat berbobot wajib memenuhi standar produksi tinggi.
6. **Entity Completeness Parity (Zero Entity Loss) = 0 hilang:** Setiap baris/entitas bernomor pada tabel sumber wajib terwakili di output. Entitas hilang = temuan *CRITICAL*. Diuji hanya saat membandingkan representasi struktural (paritas md-ke-md).
7. **Column Inventory Parity (Zero Column Drop) = 0 hilang:** Setiap nama kolom tabel sumber wajib hadir di output. Kolom hilang = temuan *CRITICAL*.
8. **Source Provenance Hash:** Berkas sumber wajib direkam `sha256`-nya pada field frontmatter `sha256_sumber` demi reproduktibilitas audit (audit wajib dapat diulang pada artefak yang identik).

### 2. Self-Remediation Loop (Loop Perbaikan Mandiri)
- Jika terdeteksi broken pipes atau ketidakselarasan kolom akibat pergantian halaman fisik, engine secara otomatis memicu linting mandiri (*auto-linting & row stitching pass*).
- Jika dokumen tetap gagal (status `REMEDIATION_REQUIRED`), dokumen dilarang masuk ke tahap ingesti final dan dialihkan ke antrean audit inspeksi.

### 3. Kriteria Selesai Dokumen (Definition of Done - DoD Checklist)
Dokumen hanya boleh dilaporkan **SELESAI 100%** oleh Agen jika seluruh butir berikut terpenuhi secara faktual:
- [x] File Markdown tersimpan di taksonomi `storage/reports/{kategori}_extracted/{nama_berkas}.md` (Storage Isolation).
- [x] Memuat Sovereign Frontmatter YAML lengkap (`quality_gate_status: PASSED`).
- [x] Lolos evaluasi `ForensicQualityGate` dengan skor $\ge 90.0\%$ dan 0 temuan *CRITICAL*.
- [x] Nol entitas bernomor dan nol kolom sumber yang hilang (Entity Completeness & Column Inventory Parity terbukti), serta `sha256_sumber` tercatat di frontmatter.
- [x] Nilai semantik visual (merah/coret/tebal/underline) tercatat secara presisi.
- [x] Berkas terdaftar di `manifest_ekstraksi.json` dan tercantum di katalog `INDEX.md`.
- [x] Chunk terindeks di PostgreSQL 16 pgvector tabel `knowledge_documents` pada namespace resmi (`puu:regulasi:pencari` atau `shared_legal`) dengan embedding 768 dimensi `nomic-embed-text`.
- [x] Uji temu-balik semantik RAG (`knowledge_search`) terverifikasi berhasil mengembalikan cuplikan dokumen.

---

## 📚 6. Harmonisasi & Hubungan dengan Skill Terdahulu

Skill ini merupakan **pengganti dan payung kanonikal universal** dari:
- `.agents/skills/daerah-revision-extractor/` (tetap valid sebagai profil implementasi Arketipe II & III untuk dokumen daerah multi-OPD).
- `.agents/skills/kl-revision-extractor/` (tetap valid sebagai profil implementasi Arketipe I & II untuk berkas kementerian/lembaga).

Kedua skill tersebut kini beroperasi di bawah prinsip, engine, dan quality gate `universal-document-extractor`.
Rincian tata kelola eksekusi terdokumentasi lengkap pada [`references/autonomous_processing_sop.md`](references/autonomous_processing_sop.md).
