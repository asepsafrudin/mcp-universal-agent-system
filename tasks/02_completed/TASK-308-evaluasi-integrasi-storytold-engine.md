# TASK-308: Evaluasi dan Integrasi Engine Storytold (WordCraft/PdfCraft) sebagai Visual Layout Inspector & Fast PDF Exporter

**Dibuat:** 2026-11-09  
**Status:** COMPLETED (SELESAI PENUH)  
**Priority:** MEDIUM  
**Assignee:** Antigravity / AI Agent  

---

## Deskripsi

Mengevaluasi dan mengintegrasikan engine dokumen open-source dari ekosistem Storytold (`storytold/wordcraft` dan `storytold/pdfcraft`) ke dalam ekosistem MCP Unified Hub (`/home/aseps/MCP`).

Tujuan utama dari integrasi ini adalah meningkatkan efisiensi dan efektivitas proses kerja agen dalam pemrosesan naskah dinas dan dokumen hukum melalui dua kapabilitas kunci:
1. **Visual Layout Inspection (`inspect_document`)**: Menyediakan kemampuan bagi AI Agent untuk memverifikasi struktur tata letak, pemotongan halaman (*pagination*), margin, dan mendeteksi tabel terpotong (*orphan rows/tables*) dalam bentuk pohon data terstruktur (JSON tree) tanpa beban berat *screenshot* vision.
2. **Fast Native PDF Exporter**: Menyediakan alternatif ekspor PDF berkinerja tinggi murni berbasis Rust (`krilla` / `vello_cpu`) guna mengurangi ketergantungan pada daemon LibreOffice headless yang lambat dan memakan RAM besar di WSL2.
3. **Preservasi Stabilitas**: Memastikan seluruh 42 tools pengolahan dokumen Python (`tools/office/`) yang sudah ada dan telah mematuhi SOP tata naskah dinas Kemendagri tetap menjadi fondasi utama (tidak digantikan, melainkan diperkaya sebagai *specialized sidecar engine*).

---

## Acceptance Criteria

- [x] **Kriteria Kebijakan & Higiene Workspace:**
  - [x] Tidak menggunakan `sudo` untuk instalasi biner atau kompilasi (menjaga kepemilikan file `aseps:aseps`).
  - [x] Mematuhi aturan *Storage Isolation*: seluruh biner, pengujian, berkas uji, dan output diletakkan di `storage/` atau `bin/` lokal terisolasi.
  - [x] Pesan commit dan dokumentasi menggunakan Bahasa Indonesia baku.
- [x] **Kriteria Fungsional Engine:**
  - [x] Biner headless `wordcraft-cli` terverifikasi dapat berjalan di lingkungan Linux WSL2 lokal.
  - [x] Handshake protokol MCP (`wordcraft-cli mcp`) teruji via `stdio` dengan restriksi keamanan path (`--automation-read-root` dan `--automation-write-root`).
  - [x] Tool `inspect_document` berhasil mengekstrak struktur tata letak dan pagination dokumen naskah dinas (.docx) ke format JSON.
  - [x] Tool ekspor PDF berhasil mengonversi dokumen dinas dengan kecepatan terukur signifikan lebih cepat dibandingkan konversi LibreOffice (24x s.d. 69x lebih cepat).
- [x] **Kriteria Integrasi MCP Unified:**
  - [x] Dibuatkan modul adapter Python (`core/mcp-unified/tools/office/wordcraft_tools.py`) yang terdaftar di registry `@register_tool`.
  - [x] Ditambahkan tes otomatis dan benchmark perbandingan waktu render (WordCraft vs LibreOffice) di `tests/wordcraft_benchmark_comparison.py`.
- [x] **Kriteria Pelaporan & Status:**
  - [x] Status report dibuat di `tasks/05_status_reports/TASK-308-status.md`.
  - [x] Berkas `tasks/tasks_manifest.json` diperbarui mencakup entri TASK-308 (COMPLETED).

---

## Rencana Fase Implementasi (Fase 1 s.d. 5)

### Fase 1: Asesmen Lingkungan & Penyediaan Biner Headless
- [x] **1.1**: Verifikasi arsitektur OS dan kernel WSL2 (`x86_64 Ubuntu 24.04.3 LTS noble`).
- [x] **1.2**: Unduh rilis biner resmi `wordcraft-cli` Linux di `storage/bin/wordcraft-cli` (v0.16.0, 89 MB, zero-sudo, kepemilikan `aseps:aseps`).
- [x] **1.3**: Uji eksekusi biner dasar (`wordcraft-cli --help`, `info`, `convert`) dan pastikan seluruh *shared library* sistem terpenuhi (`ldd` 100% resolusi dinamis). Uji konversi DOCX->PDF mencatat rekor waktu 0.02 detik (31 MB RAM).

### Fase 2: Audit Protokol MCP & Uji Handshake Stdio
- [x] **2.1**: Uji kemampuan `wordcraft-cli mcp` dalam mode headless stdio (koneksi stabil, inisialisasi JSON-RPC v2.0 protocolVersion 2024-11-05).
- [x] **2.2**: Uji handshake inisialisasi protokol MCP (`initialize`, `tools/list`) dan catat skema tool yang tersedia (17 tools terdaftar, termasuk `inspect_document`, `batch`, `open_document`, `save_document`, `render_page`).
- [x] **2.3**: Verifikasi parameter isolasi direktori (`--automation-read-root` & `--automation-write-root`) mengarah ke folder `storage/` (uji coba traversal ke `/etc/passwd` berhasil ditolak dengan `automation path rejected: outside the read root`).

### Fase 3: Rancang Bangun Wrapper Adapter di Ekosistem MCP
- [x] **3.1**: Bangun wrapper adapter Python di `core/mcp-unified/tools/office/wordcraft_tools.py` terintegrasi dengan decorator `@register_tool`.
- [x] **3.2**: Implementasikan tiga fungsi inti:
  - `wordcraft_inspect_document(docx_path: str, include_structure: bool = False) -> dict`: Mengambil JSON hierarki halaman dan letak elemen.
  - `wordcraft_convert_to_pdf(docx_path: str, output_pdf_path: str, fallback_to_libreoffice: bool = True) -> dict`: Ekspor langsung cepat ke PDF (< 20ms).
  - `wordcraft_render_page(docx_path: str, output_png_path: str, page: int = 1, scale: float = 1.0) -> dict`: Render visual halaman PNG.
- [x] **3.3**: Tambahkan validasi skema input, pengecekan path terisolasi, dan penanganan kegagalan (*graceful fallback* ke LibreOffice jika format belum didukung). Registered ke `core/mcp-unified/tools/office/__init__.py`.

### Fase 4: Pengujian Komparatif & Benchmark pada Naskah Dinas Nyata
- [x] **4.1**: Siapkan dokumen uji naskah dinas Kemendagri (Nota Dinas resmi 6 halaman, Matriks DIM UU 23/2014 berkolom banyak 24 halaman, Surat Undangan).
- [x] **4.2**: Uji ketepatan hasil pembacaan layout (margin, pagination, tabel multi-halaman). Dokumen 24 halaman matriks Bali terurai 100% dalam 62 ms.
- [x] **4.3**: Ukur benchmark performa (kecepatan eksekusi & penggunaan CPU/RAM) antara WordCraft vs LibreOffice. Akselerasi terukur 23.9x s.d. 68.9x lebih cepat (rata-rata 20–50 ms vs 1.1–1.7 detik) dengan ukuran berkas PDF lebih ramping. Laporan terstruktur tersimpan di `storage/reports/storytold_wordcraft_benchmark.json`.

### Fase 5: Finalisasi Dokumentasi, SOP Skill & Penutupan Task
- [x] **5.1**: Catat temuan, limitasi format, dan panduan penggunaan di `docs/05-integrations/11-storytold-wordcraft-engine.md`.
- [x] **5.2**: Buat laporan status akhir di `tasks/05_status_reports/TASK-308-status.md`.
- [x] **5.3**: Perbarui status di `tasks/tasks_manifest.json`, pindahkan task ke `tasks/02_completed/`, dan lakukan commit penutup secara bersih.

---

## Dependensi

- **Depends on:** None (dapat dijalankan paralel tanpa memutus pipeline aktif).
- **Blocks:** None (bersifat modular tambahan/enhancement).

