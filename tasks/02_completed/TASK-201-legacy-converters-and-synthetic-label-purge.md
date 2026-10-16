# TASK-201: Legacy Format Converters, Synthetic Label Purge, & LibreOffice MCP Integration

**Dibuat:** 2026-10-16  
**Status:** COMPLETED ✅  
**Priority:** HIGH (P1 — Integritas Data Verbatim & Dukungan Format Dokumen Lama)  
**Assignee:** Antigravity AI Agent  
**Inisiatif:** Universal Document Intelligence & RAG Foundation  
**Target Modul:**  
- `table_fuser.py` (Purge label buatan "Kolom N")  
- `format_adapters/xlsx_adapter.py` (Dukungan XLS via xlrd dan CSV)  
- `format_adapters/legacy_converter.py` (Konversi DOC/PPT via LibreOffice headless)  
- `core/mcp-unified/tools/office/document_converter_tool.py` (MCP Tool `libreoffice_convert_document`)  
- `core/mcp-unified/tools/office/pdf_tools.py` (Update `convert_to_pdf` via LibreOffice)  
- `tests/test_universal_extractor.py` (Test suite permanen)  

---

## 1. Latar Belakang & Ruang Lingkup

Setelah penyelesaian TASK-200, ditemukan beberapa aspek teknis penting yang perlu dituntaskan:
1. **Purge Label Sintetis "Kolom N":** Pada `table_fuser.py`, header kosong sebelumnya disintesis menjadi `"Kolom 1"`, `"Kolom 2"`. Ini melanggar hukum *Zero Synthetic Labels*. Sesuai keputusan pengguna, header kosong kini **dibiarkan kosong secara verbatim**.
2. **Dukungan Berkas Legacy & LibreOffice MCP:** Format biner lama (`.doc`, `.ppt`, `.xls`, `.csv`) yang sebelumnya berpotensi gagal kini didukung penuh:
   - Instalasi LibreOffice Headless resmi pada sistem operasi (`/usr/bin/libreoffice`).
   - Modul `LegacyConverter` mengonversi `.doc` $\rightarrow$ `.docx` dan `.ppt` $\rightarrow$ `.pptx` pada direktori kerja terisolasi.
   - `XLSXAdapter` membaca `.xls` via pustaka `xlrd` (dengan propagasi merged cells) dan `.csv` via modul standar Python (auto-sniff delimiter dan encoding `utf-8-sig`/`cp1252`).
   - Dibuatkan MCP Tool resmi `libreoffice_convert_document` dan pemutakhiran `convert_to_pdf`.
3. **Suite Tes Otomatis Permanen:** Pembuatan `tests/test_universal_extractor.py` berisikan 23 assertion komprehensif.

---

## 2. Acceptance Criteria (Kriteria Keberterimaan)

- [x] **AC-1:** Sel header kosong pada `table_fuser.py` dibiarkan kosong tanpa label buatan `"Kolom N"`. Terverifikasi pada `pedoman_analisis_evaluasi.pdf` dengan 0 kemunculan `"Kolom N"` dan Quality Gate skor 100% (`APPROVED_PRODUCTION_READY`).
- [x] **AC-2:** `XLSXAdapter` mendukung ekstraksi berkas `.xlsx`, `.xlsm`, `.xls`, dan `.csv` secara lossless.
- [x] **AC-3:** `LegacyConverter` dan LibreOffice Headless terpasang (`/usr/bin/libreoffice` v24.2.7.2) serta mampu mengonversi dokumen legacy ke format modern secara otomatis.
- [x] **AC-4:** Tool MCP `libreoffice_convert_document` dan `convert_to_pdf` terdaftar di `core/mcp-unified` dan teruji sukses mengonversi dokumen.
- [x] **AC-5:** Test suite permanen `tests/test_universal_extractor.py` lulus 100% (23 passed, 0 skipped, 0 failed).
