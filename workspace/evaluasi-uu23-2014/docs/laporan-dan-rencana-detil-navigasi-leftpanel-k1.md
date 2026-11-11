# Laporan Analisis Kelayakan dan Rencana Kerja: Detil Navigasi Left Panel Bagian K1 (dan Bagian I)

**Dokumen:** Laporan Audit & Rencana Aksi Teknis  
**Lokasi Berkas:** `workspace/evaluasi-uu23-2014/docs/laporan-dan-rencana-detil-navigasi-leftpanel-k1.md`  
**Target Komparasi:** [arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html](file:///home/aseps/MCP/storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html)  
**Anchor Sasaran:** `#bagian-k1-kajian-naratif-pertimbangan-akademik-lampiran-urusan`  
**Tanggal:** 2026-11-05  
**Status:** Rencana Siap Eksekusi (Menunggu Konfirmasi Persetujuan)

---

## 1. Latar Belakang & Analisis Masalah

Pada tampilan publik naskah persandingan regulasi (`/arsip/matriks-komparasi-perubahan-uu23-redline.html`), panel navigasi kiri (`nav#toc` sticky sidebar) berfungsi sebagai penuntun navigasi interaktif (*table of contents* dengan integrasi *scroll-spy* otomatis).

Namun, saat ini terdapat diskrepansi pengalaman pengguna antarbagian:

1. **Bagian II (Persandingan Pembagian Urusan Pemerintahan - 32 Urusan Konkuren):**
   - Memiliki hierarki navigasi kiri yang sangat detail dan nyaman:
     - `lvl3` (Klaster 1 s.d. 3)
     - `lvl4` (Huruf A s.d. Huruf FF untuk masing-masing urusan)
   - Setiap bidang urusan memiliki tabel terpisah, judul anchor mandiri, dan jumlah butir usulan.
2. **Bagian K1 (Kajian Naratif & Pertimbangan Akademik Lampiran Urusan):**
   - Di panel navigasi kiri hanya tampil **1 baris tunggal level 2**:
     `🔎 BAGIAN K1 — KAJIAN NARATIF & PERTIMBANGAN AKADEMIK (LAMPIRAN URUSAN)`
   - Di dokumen utama, seluruh **75 butir usulan** disajikan dalam satu tabel HTML raksasa tanpa pembatas urusan. Pembaca kesulitan melompat ke bidang urusan tertentu (seperti ESDM, Kesehatan, atau Tenaga Kerja).
3. **Bagian I (Persandingan Norma Batang Tubuh):**
   - Serupa dengan K1, saat ini juga hanya memiliki **1 baris tunggal level 2** di panel kiri, memuat 157 butir pasal Batang Tubuh dalam satu tabel utuh tanpa perincian per BAB.

---

## 2. Hasil Audit Data & Kelayakan Teknis (Feasibility)

### 2.1 Kelayakan Teknis: SANGAT MEMUNGKINKAN (100% Feasible)

Arsitektur rendering HTML ([render_matriks_html.py](file:///home/aseps/MCP/scripts/render_matriks_html.py)) menggunakan pustaka Python-Markdown dengan ekstensi `toc`:
- Secara bawaan, parser telah dikonfigurasi untuk menangkap heading markdown level 2 (`##`), level 3 (`###`), dan level 4 (`####`).
- Komponen CSS (`#toc a.lvl2`, `#toc a.lvl3`, `#toc a.lvl4`) serta pustaka JavaScript (`IntersectionObserver` scroll-spy) **sudah aktif dan siap pakai**.
- Penambahan sub-navigasi di panel kiri **tidak memerlukan perombakan CSS atau JavaScript**, melainkan cukup dengan menstrukturkan berkas Markdown sumber ([matriks-komparasi-perubahan-uu23-redline.md](file:///home/aseps/MCP/workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md)) menggunakan heading bertingkat.

### 2.2 Distribusi Data 75 Butir Bagian K1 (Zero-Entity-Loss)

Seluruh 75 butir pada Bagian K1 telah terpetakan secara presisi dan dapat dikelompokkan persis mengikuti taksonomi Bagian II:

```text
🔎 BAGIAN K1 — KAJIAN NARATIF & PERTIMBANGAN AKADEMIK (LAMPIRAN URUSAN) [75 Butir]
│
├── 🏛️ KLASTER 1: Urusan Pemerintahan Wajib Pelayanan Dasar (21 Butir)
│   ├── Huruf A. Bidang Pendidikan (2 butir)
│   ├── Huruf B. Bidang Kesehatan (6 butir)
│   ├── Huruf C. Bidang Pekerjaan Umum dan Penataan Ruang (4 butir)
│   ├── Huruf D. Bidang Perumahan Rakyat dan Kawasan Permukiman (6 butir)
│   ├── Huruf E. Bidang Ketenteraman, Ketertiban Umum, dan Pelindungan Masyarakat (2 butir)
│   └── Huruf F. Bidang Sosial (1 butir)
│
├── 🏢 KLASTER 2: Urusan Pemerintahan Wajib Non-Pelayanan Dasar (31 Butir)
│   ├── Huruf G. Bidang Tenaga Kerja (10 butir)
│   ├── Huruf H. Bidang Pemberdayaan Perempuan dan Perlindungan Anak (3 butir)
│   ├── Huruf K. Bidang Lingkungan Hidup (6 butir)
│   ├── Huruf L. Bidang Administrasi Kependudukan dan Pencatatan Sipil (4 butir)
│   ├── Huruf M. Bidang Pemberdayaan Masyarakat dan Desa (3 butir)
│   ├── Huruf O. Bidang Perhubungan (1 butir)
│   ├── Huruf P. Bidang Komunikasi dan Informatika (2 butir)
│   ├── Huruf R. Bidang Penanaman Modal (1 butir)
│   └── Huruf T. Bidang Statistik (1 butir)
│
├── 🏬 KLASTER 3: Urusan Pemerintahan Pilihan (21 Butir)
│   ├── Huruf Y. Bidang Kelautan dan Perikanan (4 butir)
│   ├── Huruf Z. Bidang Pariwisata (2 butir)
│   ├── Huruf AA. Bidang Pertanian (2 butir)
│   ├── Huruf BB. Bidang Kehutanan (5 butir)
│   └── Huruf CC. Bidang Energi dan Sumber Daya Mineral (8 butir)
│
└── 🌐 KLASTER LINTAS URUSAN & KETERKAITAN REGULASI (2 Butir)
    ├── Keterkaitan Batang Tubuh & Lampiran (Pasal 11, 12, 24) (1 butir) [SARM-KL-26-003]
    └── Lintas Bidang / Tanpa Lokus Tunggal (1 butir) [SARM-DAERAH-06-059]
```

> **Verifikasi Integritas:** 21 + 31 + 21 + 2 = **75 butir**. Tidak ada entitas yang hilang (*zero-entity-loss*), rekonsiliasi strict tetap terjaga pada angka $778 = 778$.

### 2.3 Peluang Peningkatan untuk Bagian I (Batang Tubuh)

Jika diinginkan agar Bagian I juga memiliki sub-navigasi detil di left panel:
- Sebanyak 157 butir pasal Batang Tubuh dapat dikelompokkan berdasarkan **BAB UU 23/2014**:
  - `BAB I Ketentuan Umum` (3 butir)
  - `BAB III Pembentukan Daerah` (2 butir)
  - `BAB IV Pembagian Urusan Pemerintahan` (44 butir)
  - `BAB V Penyelenggaraan Urusan Pemerintahan` (10 butir)
  - `BAB VI Penataan Daerah` (2 butir)
  - `BAB VII Perangkat Daerah` (23 butir)
  - `BAB VIII Forkopimda` (9 butir)
  - `BAB IX Keuangan Daerah` (11 butir)
  - `BAB X Peraturan Daerah & Peraturan Kepala Daerah` (10 butir)
  - `BAB XI Kepegawaian Perangkat Daerah` (16 butir)
  - `BAB XII s.d. BAB XXVII` (27 butir terdistribusi)
- Pengelompokan BAB ini akan menjadikan navigasi Batang Tubuh jauh lebih terstruktur dibandingkan daftar panjang 157 baris.

---

## 3. Rantai Pipeline & Titik Intervensi Kode

Perubahan dilakukan secara hulu (*upstream-first*), bukan dengan mengedit berkas HTML statis secara manual:

```mermaid
flowchart TD
    A["Peta Data Strict<br/><code>strict-presentasi.jsonl</code>"] --> B["Generator Markdown<br/><code>workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py</code>"]
    B --> C["Dokumen Markdown<br/><code>workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md</code>"]
    C --> D["Renderer HTML Publik<br/><code>scripts/render_matriks_html.py</code>"]
    D --> E["Laporan HTML Staging<br/><code>storage/reports/matriks-komparasi-perubahan-uu23-redline.html</code>"]
    E --> F["Sinkronisasi Publik & Netralisasi<br/><code>scripts/publish_public.py</code> & <code>build_arsip_uu23.py</code>"]
    F --> G["Kanal Publik Disajikan (/arsip/)<br/><code>storage/reports/arsip_html_publik/...</code>"]
```

### Titik Perubahan Spesifik:
1. **Berkas Target:** [workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py](file:///home/aseps/MCP/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py)
   - Fungsi `k1_table()` diperluas: alih-alih merender 1 elemen `<table>`, fungsi ini akan mengelompokkan `k1_rows` per Klaster dan Huruf Urusan.
   - Menghasilkan markup:
     ```markdown
     ### 🏛️ KLASTER 1: URUSAN PEMERINTAHAN WAJIB PELAYANAN DASAR (KAJIAN AKADEMIK)

     #### <a id='k1-huruf-a'></a>Huruf A. Urusan Pemerintahan Bidang Pendidikan `(2 Butir Usulan)`
     <table class="k1-table">...</table>
     ```
   - Anchor `id='k1-huruf-{x}'` memastikan tautan TOC unik dan tidak bertabrakan dengan anchor Bagian II (`id='huruf-{x}'`).
2. **Berkas Uji Regresi:** [workspace/evaluasi-uu23-2014/tests/test_strict_presentation.py](file:///home/aseps/MCP/workspace/evaluasi-uu23-2014/tests/test_strict_presentation.py)
   - Memperbarui asersi pada `test_k1_matriks_5_kolom` agar memeriksa keberadaan tabel per sub-urusan (multiple table) dengan total baris tetap 75 baris `tr id="k1-"`.

---

## 4. Rencana Aksi Bertahap (Fase Pelaksanaan)

Pekerjaan akan dilaksanakan dalam 4 fase terstruktur:

### Fase 1: Pembaruan Logika Generator Markdown (Upstream)
- Modifikasi fungsi `k1_table()` pada `generate_matriks_komparasi_redline_v4.py`.
- Tambahkan sub-navigasi cepat di awal Bagian K1 (seperti *Quick Links* di Bagian II).
- Kelompokkan 75 butir ke dalam:
  - 3 Klaster Urusan Konkuren (Klaster 1: 6 huruf, Klaster 2: 9 huruf, Klaster 3: 5 huruf)
  - 1 Klaster Khusus Lintas Urusan & Keterkaitan Regulasi (2 butir).
- *(Opsional)* Jika disetujui, kelompokkan pula Bagian I per BAB UU 23/2014.

### Fase 2: Penyesuaian Pengujian & Validasi Strict
- Perbarui tes `tests/test_strict_presentation.py`.
- Jalankan test suite dengan pytest virtual environment:
  ```bash
  /home/aseps/MCP/.venv/bin/pytest workspace/evaluasi-uu23-2014/tests/test_strict_presentation.py
  ```
- Pastikan seluruh asersi zero-entity-loss (`778 = 778`) tetap valid.

### Fase 3: Kompilasi Dokumen & Penerbitan HTML
- Eksekusi kompilasi Markdown:
  ```bash
  /home/aseps/MCP/.venv/bin/python workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py
  ```
- Eksekusi rendering HTML:
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/render_matriks_html.py
  ```
- Eksekusi sinkronisasi dan netralisasi kanal publik `/arsip/`:
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/publish_public.py
  /home/aseps/MCP/.venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py
  ```

### Fase 4: Audit Visual & Verifikasi Browser
- Buka dan verifikasi panel kiri (`nav#toc`) pada:
  - Anchor K1: `#bagian-k1-kajian-naratif-pertimbangan-akademik-lampiran-urusan`
  - Sub-link Klaster 1, 2, 3 dan Huruf A s.d. CC.
- Verifikasi bahwa klik pada navigasi kiri langsung menggulir halaman ke tabel urusan yang relevan.
- Verifikasi ScrollSpy: sorotan aktif (`.active`) berpindah otomatis saat halaman digulir.

---

## 5. Ringkasan Manfaat Pengguna (UX & Analisis Yuridis)

1. **Efisiensi Temu Kembali Dokumen:** Analis hukum atau perancang peraturan perundang-undangan (Ditjen PUU / Bangda) dapat langsung melompat ke kajian bidang spesifik (misal: kajian Urusan ESDM atau Kesehatan) dalam 1 klik tanpa harus menyusuri puluhan halaman secara manual.
2. **Kesesuaian Tata Letak:** Konsistensi visual antara Bagian II (normatif lampiran) dan Bagian K1 (kajian akademik lampiran) menjadi selaras 100%.
3. **Preservasi Data:** Tetap mempertahankan 5 kolom baku K1, badge non-normatif, teks pertimbangan utuh, dan tautan naskah dinas tanpa pemotongan teks.

