# TASK-202: Hybrid PDF Real-Document Validation, OCR Auto-Deskew Integration, & Test Suite Migration

**Dibuat:** 2026-10-16  
**Status:** COMPLETED ✅  
**Priority:** MEDIUM (P2 — Validasi Korpus Riil & Ketahanan OCR)  
**Assignee:** Antigravity AI Agent  
**Inisiatif:** Universal Document Intelligence & RAG Foundation  
**Target Modul:**  
- `format_adapters/pdf_vector_adapter.py` (Validasi korpus riil halaman campuran)  
- `format_adapters/ocr_scan_adapter.py` (Wiring `detect_orientation` & `auto_deskew_pages`)  
- `tests/test_universal_extractor.py` (Migrasi & pemusatan skrip uji ke pytest)  

---

## 1. Latar Belakang & Ruang Lingkup

1. **Validasi Halaman Campuran (Hybrid Pages) pada Dokumen Riil:**
   - Evaluasi menyeluruh terhadap berkas nyata `/home/aseps/MCP/storage/pedoman_analisis_evaluasi.pdf` (51 halaman, 28 tabel).
   - Ditemukan 25 halaman dengan konten campuran (tabel formal + teks narasi di luar batas kotak tabel).
   - Terbukti teks naratif pengantar/judul (misal Halaman 10 *"Hierarki peraturan perundang-undangan..."* dan Halaman 18 *"Lampiran Pedoman Evaluasi..."*) berhasil diekstrak berurutan secara vertikal bersama tabel tanpa kehilangan data leksikal.
2. **Pengaktifan Auto-Deskew OSD pada Ekstraksi OCR:**
   - Fungsi `detect_orientation()` yang sebelumnya belum terhubung kini diintegrasikan secara aktif ke dalam method `auto_deskew_pages()` dan dipanggil pada `extract_with_runpod_ocr()`.
   - Ambang batas kepercayaan OSD dikalibrasi ke `OSD_MIN_CONFIDENCE = 12.0` untuk mencegah kesalahan rotasi pada teks yang seluruhnya berhuruf kapital.
3. **Pemusatan Skrip Uji:**
   - Seluruh logika pengujian dari `scratch/` dimigrasikan ke test runner resmi `tests/test_universal_extractor.py`.

---

## 2. Acceptance Criteria (Kriteria Keberterimaan)

- [x] **AC-1:** Validasi faktual pada `storage/pedoman_analisis_evaluasi.pdf` membuktikan teks narasi di luar batas tabel dan tabel terekstrak utuh dengan skor Quality Gate 100% (`APPROVED_PRODUCTION_READY`).
- [x] **AC-2:** `OCRScanAdapter` menerapkan auto-deskew berbasis OSD secara aman sebelum proses OCR / ekstraksi teks.
- [x] **AC-3:** Seluruh kasus uji terintegrasi rapi di `tests/test_universal_extractor.py` dan dapat dieksekusi melalui `pytest`.
