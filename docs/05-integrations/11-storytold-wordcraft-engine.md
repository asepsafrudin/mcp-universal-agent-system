# 11 - Integrasi Engine Storytold (WordCraft) sebagai Layout Verifier & Fast PDF Exporter

> **Dokumentasi Resmi Integrasi (Tier 2).** Panduan arsitektur dan operasional integrasi biner headless `wordcraft-cli` dari ekosistem Storytold (ArtCraft) ke dalam ekosistem MCP Unified Hub (`core/mcp-unified`).

---

## 1. Latar Belakang & Tujuan

Pemrosesan dokumen dinas pemerintah (naskah dinas, nota dinas, dan matriks DIM peraturan perundang-undangan) di lingkungan Ditjen Bina Pembangunan Daerah dan Ditjen Peraturan Perundang-undangan Kemendagri menghadapi tantangan performa dan observabilitas:

1. **Kebutaan Layout (Blind Spot Layout)**:
   Modul manipulasi dokumen berbasis Python (`python-docx`) memproses struktur teks dan XML dengan baik, tetapi tidak memiliki visual layout engine internal. Akibatnya, AI Agent tidak mengetahui letak pemotongan halaman (*pagination*), batas margin, atau baris tabel yang terpotong antarhalaman (*orphan rows*).
2. **Latensi & Beban LibreOffice Headless**:
   Konversi DOCX ke PDF sebelumnya mengandalkan LibreOffice headless yang memakan waktu 1–2 detik per berkas, memicu alokasi memori hingga ratusan megabyte, dan rawan macet pada lingkungan kontainer WSL2.

Untuk mengatasi hal tersebut, diadopsi engine **Storytold WordCraft** (`storytold/wordcraft`)—sebuah reimplementasi Microsoft Word murni berbasis bahasa **Rust** yang dilengkapi protokol **Model Context Protocol (MCP)** secara native.

---

## 2. Arsitektur Teknis

```
┌────────────────────────────────────────────────────────────────────────┐
│                      AI AGENT (Cline / Antigravity)                    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Panggilan Tool MCP
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   MCP UNIFIED HUB (core/mcp-unified)                   │
│               tools/office/wordcraft_tools.py (@register_tool)         │
├────────────────────────┬───────────────────────────────────────────────┤
│ wordcraft_inspect_...  │ wordcraft_convert_to_pdf   │ wordcraft_render │
└───────────┬────────────┴───────────────────────┬────┴─────────┬────────┘
            │                                    │              │
            ▼                                    ▼              ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      STORAGE ISOLATION & BINARY                        │
│                     storage/bin/wordcraft-cli (Rust)                   │
│           --automation-read-root /home/aseps/MCP/storage               │
│           --automation-write-root /home/aseps/MCP/storage/temp         │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ [Fallback jika format non-docx]
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                     LIBREOFFICE HEADLESS DAEMON                        │
│                       (Graceful Fallback Mode)                         │
└────────────────────────────────────────────────────────────────────────┘
```

### Karakteristik Engine Rust WordCraft:
* **Clean-Room Implementation**: Ditulis murni dalam Rust 2024 tanpa runtime Chromium, Electron, atau WebKit.
* **Layout Engine Ringan**: Memetakan teks dan paragraf ke dalam halaman fisik dalam waktu puluhan milidetik.
* **Vektor PDF Renderer**: Menggunakan library `krilla` dan rasterizer CPU `vello_cpu` untuk menghasilkan PDF berukuran kompak dan beresolusi tinggi.

---

## 3. Katalog MCP Tools yang Tersedia

Modul terintegrasi di `core/mcp-unified/tools/office/wordcraft_tools.py` dan terdaftar ke registry utama `core/mcp-unified/tools/office/__init__.py`:

### 1. `wordcraft_inspect_document`
Mengekstrak metadata tata letak, pagination, jumlah paragraf, kata, dan waktu layout.
* **Parameter**:
  - `input_path` *(str, wajib)*: Lokasi berkas `.docx`, `.doc`, `.odt`, atau `.rtf`.
  - `include_structure` *(bool, opsional, default: False)*: Jika `True`, menyertakan pohon JSON lengkap (blok, runs font, indentasi, dan styling).
* **Contoh Output**:
  ```json
  {
    "success": true,
    "engine": "storytold-wordcraft",
    "pages": 6,
    "paragraphs": 97,
    "words": 1391,
    "layout_ms": 45.2,
    "elapsed_ms": 63.2
  }
  ```

### 2. `wordcraft_convert_to_pdf`
Mengonversi dokumen ke format PDF beresolusi cetak dalam hitungan milidetik.
* **Parameter**:
  - `input_path` *(str, wajib)*: Lokasi berkas input.
  - `output_path` *(str, opsional)*: Lokasi berkas PDF keluaran.
  - `fallback_to_libreoffice` *(bool, default: True)*: Otomatis beralih ke LibreOffice jika berkas gagal dikonversi oleh WordCraft.
* **Contoh Output**:
  ```json
  {
    "success": true,
    "engine": "storytold-wordcraft",
    "elapsed_ms": 25.17,
    "output_path": "/home/aseps/MCP/storage/temp/nota_dinas.pdf",
    "file_size_bytes": 86220
  }
  ```

### 3. `wordcraft_render_page`
Merender halaman spesifik ke gambar PNG beresolusi tinggi untuk keperluan audit visual otomatis oleh Agen.
* **Parameter**:
  - `input_path` *(str, wajib)*: Lokasi berkas input.
  - `output_png_path` *(str, opsional)*: Lokasi gambar PNG keluaran.
  - `page` *(int, default: 1)*: Nomor halaman yang akan dirender.
  - `scale` *(float, default: 1.0)*: Skala resolusi gambar.

---

## 4. Hasil Uji Komparatif & Benchmark

Hasil pengujian benchmark resmi pada naskah dinas nyata (tercatat di `storage/reports/storytold_wordcraft_benchmark.json`):

| Berkas Uji | Jumlah Halaman | Ukuran DOCX | Waktu WordCraft | Waktu LibreOffice | Keuntungan Kecepatan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Nota Dinas Rakor Hukum & IKK** | 6 Halaman | 115 KB | **25.17 ms** | 1.735,02 ms | **68.9x Lebih Cepat** |
| **Matriks Masukan UU 23/2014 (Bali)** | 24 Halaman | 53 KB | **50.25 ms** | 1.199,62 ms | **23.9x Lebih Cepat** |
| **Surat Undangan Dinas** | 2 Halaman | 37 KB | **19.31 ms** | 842,25 ms | **43.6x Lebih Cepat** |

---

## 5. Standar Operasional Prosedur (SOP) Agen

1. **Prinsip Komplementer (Specialized Inspector)**:
   * **Pembuatan & Penulisan Dokumen**: Agen tetap menggunakan template Jinja2 dan modul Python (`tools/office/docx_tools.py`) yang telah disesuaikan dengan Golden Pattern Tata Naskah Dinas Kemendagri.
   * **Inspeksi & Verifikasi Visual**: Sebelum naskah dinas difinalisasi atau dikirim ke pengguna, Agen memanggil `wordcraft_inspect_document` untuk memastikan jumlah halaman sesuai dan tidak ada layout meluap.
2. **Keamanan & Storage Isolation**:
   * Biner `wordcraft-cli` berada di `storage/bin/wordcraft-cli` milik user `aseps:aseps` tanpa hak akses root/sudo.
   * Parameter sandbox `--automation-read-root` dan `--automation-write-root` mengunci akses hanya ke direktori `storage/` dan menolak akses path sistem luar.
3. **Mekanisme Graceful Fallback**:
   * Jika dokumen mengandung formula spreadsheet atau format selain DOCX/ODT/RTF yang belum didukung penuh oleh WordCraft, sistem secara otomatis mengalihkan tugas ke LibreOffice tanpa intervensi manual.

---

## 6. Konsumen Aktif di Ekosistem

| Konsumen | Pemakaian WordCraft | Fallback |
|---|---|---|
| `.agents/skills/notulensi-moderator/scripts/build_notulensi.py` | `convert` (DOCX→PDF), `render` (pratinjau PNG per halaman), `info` (jumlah halaman/paragraf/`layoutMs`) | LibreOffice `soffice --headless` (otomatis; `--pdf-engine libreoffice` untuk memaksa) |
| `.agents/skills/vision-ocr-tiers` | Konversi DOCX→PDF & inspeksi halaman Tier 0 | — |

Catatan integrasi notulensi (2026-11-30): dokumen 4 tabel borderless 2 halaman
dikonversi dalam **0,16 s** (layout 3,9 ms) dengan PDF **23,5 KB**, dibanding
LibreOffice **45,6 KB**; hasil render visual identik. Biner dideteksi dari env
`WORDCRAFT_CLI` → `storage/bin/wordcraft-cli` → `PATH`, sehingga skill tetap jalan
di mesin tanpa WordCraft.

