# 🛡️ SOP Autonomous Document Processing & Senior Data Analyst Quality Lifecycle

> **Prosedur Operasional Baku (SOP) Pemrosesan Dokumen Negara Menuju Otonomi Penuh (Autonomous Operation)**  
> **Prinsip Utama:** Kehati-hatian Senior Data Analyst, Zero Data Loss, Anti-Halusinasi, Verbatim Preservation, and Storage Isolation.  
> **Bagian dari Skill:** `.agents/skills/universal-document-extractor/`

---

## 🎯 1. Filosofi Kehati-hatian Senior Data Analyst

Sebagai sistem data analis dan perancang kecerdasan dokumen tingkat lanjut, **sebuah proses ekstraksi hanya boleh dijalankan secara mandiri (*autonomous*) jika seluruh pagar pengaman (*guardrails*) dan metrik audit deterministik telah terpenuhi**.

Tiga pilar kehati-hatian data:
1. **Integritas Otentisitas:** Data hasil rekonstruksi wajib 100% merefleksikan naskah asli tanpa penambahan label imajiner AI (*anti-hallucination*), tanpa perubahan kata (*verbatim*), dan tanpa menggeser kolom (*rigid grid geometry*).
2. **Resiliensi Kontinuitas:** Batas fisik halaman (*page break*) dan orientasi miring (*rotated scan*) adalah tantangan geometri visual yang wajib diselesaikan oleh algoritma fusi, bukan dengan membiarkan tabel terfragmentasi.
3. **Pemisahan Peran & Asal (*Decoupled Provenance*):** Instansi pencipta dokumen primer tidak boleh tertukar dengan instansi perantara administrasi atau disposisi.

---

## 🚦 2. Siklus Hidup Ekstraksi 7 Tahap (The 7-Stage Autonomous Lifecycle)

Berikut adalah urutan baku pemrosesan dokumen dari awal masuk hingga dinyatakan selesai 100%:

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

---

## 🔍 3. Rincian Eksekusi Tiap Tahap

### Tahap 1: Pre-Flight Sanity & Raster Triage
- **Check 1.1:** Pastikan file berada di path yang diizinkan dan dapat dibaca tanpa `sudo`.
- **Check 1.2:** Lakukan triage apakah PDF bertipe Vektor atau Gambar Pindaian (*Scanned Raster*).
- **Check 1.3:** Jika raster scan, periksa orientasi sudut (0, 90, 180, 270 derajat). Dokumen lanskap yang tertidur wajib diputar sebelum OCR dipanggil guna mencegah teks sampah (*gibberish characters*).
- **Check 1.4:** Terapkan Cloud-First: Jika pindaian berat, arahkan ke endpoint RunPod OCR GPU sesuai Protokol §13 AGENTS.md.

### Tahap 2: Archetype & Schema Fingerprinting
- **Check 2.1:** Jalankan `ArchetypeClassifier.classify(file_path)` untuk mendeteksi tipe dokumen.
- **Check 2.2:** Jangan memaksakan struktur kaku (*Schema Agility*). Jika dokumen adalah kompilasi multi-bagian (seperti dokumen daerah multi-OPD), identifikasi titik peralihan skema kolom (5 kolom $\rightarrow$ 6 kolom $\rightarrow$ 7 kolom).

### Tahap 3: Extraction with Visual Typography
- **Check 3.1:** Terapkan isolasi batas grid (*Rigid Grid Isolation*). Teks di kolom $X$ tidak boleh tumpah ke kolom $Y$.
- **Check 3.2:** Setiap usulan norma baru bertinta merah di naskah asli wajib dikonversi menjadi tag `<span style="color:red">...</span>`.
- **Check 3.3:** Setiap frasa yang dicoret wajib dikonversi menjadi `~~...~~`.

### Tahap 4: De-fragmentation & Cross-Boundary Stitching
- **Check 4.1:** Kolom tabel sempit sering memecah satu kalimat menjadi 1 kata per baris. Satukan menjadi kalimat utuh dengan mendeteksi penanda sub-butir (`a.`, `b.`, `1.`, `2.`) yang dipisahkan dengan tag `<br>`.
- **Check 4.2:** Jika baris pembuka halaman berikutnya tidak memiliki nomor urut dan konteksnya melanjutkan sel di halaman sebelumnya, fusi baris tersebut ke baris induk di atasnya.
- **Check 4.3:** Buang header berulang yang muncul di awal setiap halaman tabel berlanjut.

### Tahap 5: Decoupled Provenance & Sovereign Metadata
- **Check 5.1:** Tentukan instansi pencipta naskah sejati (`asal_instansi`).
- **Check 5.2:** Jangan memasukkan lembar disposisi internal penerima sebagai bagian dari isi pokok surat pengusul.

### Tahap 6: Automated Forensic Quality Gate
- **Check 6.1:** Jalankan `ForensicQualityGate.audit_markdown_content()`.
- **Check 6.2 (Ambang Batas Kelulusan):**
  - Broken Pipes: 0
  - Synthetic Labels: 0
  - Column Drift: 0
  - Verbatim Retention: $\ge 95.0\%$
  - Quality Score: $\ge 90.0\%$
- **Check 6.3 (Self-Remediation Loop):**
  - Jika audit mendeteksi broken pipe atau ketidakselarasan kolom, engine secara otomatis melakukan 1 kali linting/perapian pass (*auto-linting pass*).
  - Jika skor tetap di bawah ambang batas, dokumen ditandai `REMEDIATION_REQUIRED` dan dilarang masuk ke tahap ingesti final.

### Tahap 7: Storage Isolation & Downstream Ingestion
- **Check 7.1:** Simpan file output di taksonomi `storage/reports/...` (Dilarang menyimpan di root atau direktori source code!).
- **Check 7.2:** Perbarui berkas `manifest_ekstraksi.json` dan `INDEX.md`.
- **Check 7.3:** Ingesti ke pgvector tabel `knowledge_documents` menggunakan model embedding 768-dim `nomic-embed-text` di bawah namespace resmi (`puu:regulasi:pencari` atau `shared_legal`). Dilarang menggunakan namespace `default`!

---

## ✅ 4. Definition of Done (DoD) Checklist

Sebuah dokumen ekstraksi **HANYA DAPAT DIANGGAP SELESAI 100%** jika seluruh checklist berikut terpenuhi:

- [ ] **File Output Persisten:** Berkas Markdown tersimpan di `storage/reports/{kategori}_extracted/{nama_berkas}.md`.
- [ ] **Frontmatter Sah:** Memuat YAML frontmatter lengkap dengan atribut institusi, nomor, tanggal, perihal, dan arketipe.
- [ ] **Lolos Quality Gate:** Menghasilkan status `PASSED` dengan skor audit $\ge 90.0\%$ dan 0 temuan tingkat *CRITICAL*.
- [ ] **Struktur Grid Terjaga:** 0 broken pipes, 0 pergeseran kolom sembarang, tabel tersambung tanpa jeda header berulang palsu.
- [ ] **Tipografi Yuridis Utuh:** Teks usulan baru bertinta merah dan coretan pencabutan norma tertandai dengan benar.
- [ ] **Manifest Terintegrasi:** Berkas tercatat di `manifest_ekstraksi.json` dan terdaftar di katalog `INDEX.md`.
- [ ] **RAG Terindeks:** Chunk vektor tersimpan di PostgreSQL 16 pgvector dengan embedding 768-dim di namespace resmi.
- [ ] **Verifikasi Temu-Balik:** Uji query semantik (`knowledge_search`) mampu mengembalikan pasal/usulan dari dokumen terkait secara presisi.
