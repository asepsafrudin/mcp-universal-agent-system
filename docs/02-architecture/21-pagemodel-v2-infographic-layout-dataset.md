# 21 — Dataset & Arsitektur Pengenalan Layout PageModel v2 (Timeline & Kuadran 2x2)

> **Status:** ARSITEKTUR AKTIF (TASK-289)  
> **Tanggal:** 2026-10-27  
> **Sumber Awal:** Dokumen Pengkayaan Pengguna (`Dataset untuk Pengenalan Layout PageModel v2.md`)  
> **Konteks:** Penyempurnaan PageModel v2 & Universal Document Extractor untuk menangani infografis non-linear pada slide paparan regulasi & kebijakan daerah.

---

## 1. Ringkasan Eksekutif & Identifikasi Celah

Dataset publik siap pakai berskala besar (*DocLayNet*, *PubLayNet*, *DocBank*) dirancang untuk dokumen korporat, formulir, atau artikel ilmiah. Dataset-dataset tersebut memiliki bias tinggi pada teks berbasis kolom vertikal dan tabel baris-kolom standar. 

**Celah Kritis:** Tidak ada dataset publik yang secara khusus memberikan label kelas granular untuk arketipe presentasi modern seperti:
1. **`HORIZONTAL_TIMELINE`**: Alur linier horizontal dengan penanda sekuensial waktu/fase.
2. **`MATRIX_2X2` / `QUADRANT_2X2`**: Struktur 4 kuadran simetris dengan alur baca Z-flow (kiri-atas → kanan-atas → kiri-bawah → kanan-bawah).
3. **`CENTRAL_RIBBON` / `HUB_AND_SPOKE`**: Diagram berpusat pada satu elemen dengan node penjelas di sekitarnya.

Akibat celah ini, algoritma pembaca teks standar (termasuk PageModel awal) salah menginterpretasikan perpindahan spasial horizontal antar-elemen sebagai "lompatan kolom" (*column jump warning*) atau hilangnya urutan baca.

---

## 2. Inventarisasi Dataset Global Siap Pakai (Fondasi)

### A. Layout Halaman Dokumen (Digital + Citra)
- **DocLayNet (IBM):** ~80.000 halaman, 11 kelas (*Picture, Table, Text, Title, Section-header, List-item, Caption, Footnote, Formula, Page-header, Page-footer*). Pilihan terbaik untuk fondasi dokumen dunia nyata berlisensi permisif.
- **PubLayNet & DocBank:** Skala jutaan dokumen, berbasis artikel ilmiah PubMed/arXiv (bias ke layout akademik 2-kolom teks).
- **M6Doc & D4LA:** Ragam dokumen skala masif (slide, formulir, kuitansi, majalah), cocok untuk generalisasi pra-pelatihan.

### B. Chart dan Diagram
- **ICDAR CHART-Infographics (2019/2020):** Klasifikasi tipe chart, ekstraksi teks, dan peran elemen grafis.
- **PlotQA, ChartQA, DVQA, FigureQA:** Evaluasi chart kuantitatif (bar, line, pie), struktur data angka.
- **AI2D & TQA:** Diagram sains dengan relasi panah-node dan siklus berlabel.
- **Dataset Flowchart (FC_A, FC_B, OHFCD):** Diagram alur proses dan pohon hierarki.

### C. Infografis & Slide
- **SlideVQA (Google Research / Hugging Face):** >52.000 slide PPTX/PDF nyata dari berbagai domain bisnis dan kebijakan publik. Sangat kaya akan layout timeline dan kuadran.
- **InfographicVQA:** ~5.000 infografis nyata dengan anotasi teks dan hubungan spasial.
- **MASSVIS:** ~5.000 visualisasi komprehensif dengan taksonomi tipe visual.

---

## 3. Strategi Penyelesaian Celah (3-Tier Approach)

### Lapis 1 — Penyaring Aturan Geometris (Zero-Data Heuristic Filter)
Sebelum model machine learning dilatih, false warning dapat ditekan hingga 90% melalui aturan geometris deterministik di `scripts/layout_model.py`:
- **Horizontal Timeline:** Deteksi simpul-simpul berjarak Y seragam ($\Delta y \le 15\%$ tinggi canvas) yang berderet di sepanjang sumbu X secara teratur + adanya token kronologis (regex tahun `\b(?:19|20)\d{2}\b`, fase/tahap, tanda panah `→`). Mode urutan: `linear-horizontal`.
- **Kuadran 2x2:** Pengelompokan 4 kartu/blok yang posisinya simetris terhadap titik pusat $(W/2, H/2)$. Mode urutan: `row-major` (Z-flow: Q1 Kiri-Atas → Q2 Kanan-Atas → Q3 Kiri-Bawah → Q4 Kanan-Bawah).
- **Unknown Infographic:** Label pelindung untuk halaman dengan densitas vektor tinggi yang tidak cocok dengan tabel/paragraf reguler, mencegah peringatan "lompatan kolom" palsu.

### Lapis 2 — Generasi Data Sintetis Lokal (Procedural SVG/HTML Generator)
- Generator Python (`scripts/generate_synthetic_layout.py`) berbasis Jinja2 + SVG/CSS.
- **Slot-filling teks nyata:** Menggunakan frasa dan istilah asli dari korpus regulasi UU 23/2014, urusan konkuren, SPM, dan fiskal daerah agar teks realistis.
- **Anotasi Otomatis (Ground Truth 100% Akurat):** Karena koordinat elemen $(x, y, w, h)$ ditentukan oleh skrip desain, bounding box dan label kelas langsung diperoleh tanpa pelabelan manual.
- **Augmentasi:** Menambahkan noise simulasi scan, rotasi mikro (skew 0.5–1.5°), dan kompresi JPEG.

### Lapis 3 — Mining Slide Nyata & Detektor Ringan (DocLayout-YOLO)
- Kurasi 200–500 slide nyata dari repositori internal (17 dokumen paparan regulasi) dan subset SlideVQA sebagai *Evaluation Benchmark Set*.
- Pra-pelatihan detektor berbasis `DocLayout-YOLO` yang di-fine-tune dengan kombinasi data sintetis (Fase 2) dan data nyata.
- Eksekusi inferensi berat didelegasikan ke worker serverless RunPod GPU (mengikuti protokol AGENTS.md §13).

---

## 4. Metrik Keberhasilan & Target Evaluasi

1. **False Warning Reduction:** Penurunan *false column-jump warning* pada 17 dokumen paparan regulasi hingga 0%.
2. **Reading Order Fidelity:** 100% konsistensi urutan baca Z-flow pada slide bertipe 4-kuadran.
3. **Synthetic Dataset Scale:** Generator mampu memproduksi >1.000 sampel slide berlabel dalam waktu <5 menit.
