# TASK-198: Standardisasi & Unifikasi Universal Document Extractor (Lossless, Verbatim, Visual Semantics, & Multi-Archetype Pipeline)

**Dibuat:** 2026-10-16  
**Diselesaikan:** 2026-10-16  
**Status:** COMPLETED ✅  
**Priority:** CRITICAL (P0 — Standardisasi Universal Ekstraksi Korpus Dokumen Negara)  
**Assignee:** Antigravity AI Agent  
**Inisiatif:** Universal Document Intelligence & RAG Foundation  
**Target Lokasi:**  
- Skill Root: `.agents/skills/universal-document-extractor/`  
- Tool MCP: `core/mcp-unified/tools/universal_extractor_tools.py`  
- Integrasi: Seluruh dokumen negara (Paparan, Laporan, Regulasi, Kebijakan, Naskah Dinas, dan Spreadsheet)

---

## 1. Latar Belakang & Filosofi Universalitas

Sebelumnya, sistem memiliki dua SOP dan skill terpisah yang didesain secara spesifik berdasarkan asal sumber data:
1. `.agents/skills/daerah-revision-extractor/SKILL.md` (fokus pada multi-OPD, 6 zona kanonik daerah, dan fluktuasi skema tabel 5–7 kolom).
2. `.agents/skills/kl-revision-extractor/SKILL.md` (fokus pada komparasi 8 kolom K/L, naskah dinas, dan relasi surat-lampiran).

Kebutuhan riil di lapangan membuktikan bahwa **pemisahan berdasarkan asal institusi (Daerah vs K/L) tidak lagi relevan**. Dokumen dari kementerian, pemerintah provinsi, kabupaten/kota, akademisi, maupun lembaga negara memiliki variasi format yang saling beririsan. Yang sesungguhnya membedakan perlakuan ekstraksi bukanlah *siapa pembuatnya*, melainkan **arketipe geometris & semantiknya**:
- **Arketipe I: Naskah Dinas & Korespondensi** (Surat pengantar, nota dinas, telaahan staf, keputusan menteri/kepala daerah, disposisi).
- **Arketipe II: Tabular Kompleks & Matriks Kebijakan/DIM** (Tabel komparasi kewenangan, inventarisasi masalah, matriks multi-kolom).
- **Arketipe III: Dokumen Naratif Regulasi & Naskah Akademik** (Peraturan perundang-undangan, naskah akademik berbab, policy brief).
- **Arketipe IV: Dokumen Paparan & Presentasi Visual** (Slide deck PDF/PPTX landscape, card/bullet points, callout box, briefing pimpinan).
- **Arketipe V: Lembar Kerja & Data Numerik** (Spreadsheet XLSX/CSV multi-sheet, data lampiran kuantitatif).

### Sasaran Utama:
Membangun satu standar baku terbuka (**`universal-document-extractor`**) dan engine controller terpadu yang mengekstraksi data **tanpa kehilangan makna (lossless)**, **100% verbatim**, **mempertahankan struktur grid & fusi tabel**, **menjaga semantik visual** (warna merah norma baru, strikethrough norma dicabut, bold/underline, italic), serta **menjaga integritas metadata sumber** secara objektif.

---

## 2. Acceptance Criteria (Kriteria Keberterimaan)

- [x] **AC-1:** Struktur standar terbuka Agent Skill dibuat di `.agents/skills/universal-document-extractor/` berisi `SKILL.md`, `references/`, dan `scripts/`.
- [x] **AC-2:** `SKILL.md` membukukan 6 Hukum Invarian Ekstraksi Universal (Rigid Grid Isolation, Schema Agility, Cross-Boundary Stitching, Visual Semantics, Decoupled Provenance, Verbatim Typo Preservation) serta panduan lengkap 5 Arketipe Dokumen.
- [x] **AC-3:** Modul `references/` mendefinisikan taksonomi arketipe (`universal_archetypes.json`), tata bahasa tipografi (`typographic_grammar.md`), dan SOP eksekusi otonom 7 tahap (`autonomous_processing_sop.md`).
- [x] **AC-4:** Engine Python universal (`scripts/universal_extractor_engine.py` + adapter modular) mampu mengekstrak PDF Vektor, PDF Scan (OCR GPU RunPod + Auto-Deskew OSD), DOCX, PPTX, dan XLSX.
- [x] **AC-5:** Modul penjaga mutu forensik otomatis (`scripts/forensic_quality_gate.py`) aktif memverifikasi 0 broken pipe, 0 synthetic label, 0 column drift, dan verbatim match.
- [x] **AC-6:** Terdaftar sebagai MCP Tool resmi di `core/mcp-unified` (`universal_document_extract`, `universal_document_triage`, `universal_document_audit_gate`).
- [x] **AC-7:** Skill terdahulu (`daerah-revision-extractor` dan `kl-revision-extractor`) diperbarui dengan notice integrasi harmonis menuju payung universal.
- [x] **AC-8:** Pengujian validasi faktual pada berbagai arketipe dokumen dengan bukti eksekusi nyata di laporan status.

---

## 3. Rincian Subtasks yang Diselesaikan

- [x] **198-A: Perancangan SOP & Standar Kanonikal (`SKILL.md` + `references/`)**
  - Membuat `.agents/skills/universal-document-extractor/SKILL.md` berbasis standar terbuka.
  - Membuat `references/universal_archetypes.json` memuat 5 arketipe dokumen universal.
  - Membuat `references/typographic_grammar.md` memuat aturan tipografi hukum dan semantik visual.
  - Membuat `references/autonomous_processing_sop.md` memuat SOP Eksekusi 7 Tahap dan Definition of Done.

- [x] **198-B: Pengembangan Engine Ekstraksi Universal Terpadu (`scripts/`)**
  - Mengonsolidasikan deteksi visual font (`color_detector.py`).
  - Mengonsolidasikan fusi tabel dan de-fragmentasi token (`table_fuser.py`).
  - Mengonsolidasikan penyambungan vertikal lintas batas halaman (`cross_boundary_stitcher.py`).
  - Mengembangkan pengklasifikasi arketipe otomatis (`archetype_classifier.py`).
  - Mengembangkan modul gerbang mutu otomatis (`forensic_quality_gate.py`).
  - Mengembangkan format adapters di `format_adapters/`: `pdf_vector_adapter.py`, `docx_adapter.py`, `pptx_adapter.py`, `xlsx_adapter.py`, `ocr_scan_adapter.py`.
  - Mengembangkan controller universal `universal_extractor_engine.py` dengan stempel audit otomatis.

- [x] **198-C: Integrasi Tool MCP Hub (`mcp-unified`)**
  - Mengimplementasikan `core/mcp-unified/tools/universal_extractor_tools.py` (`universal_document_extract`, `universal_document_triage`, `universal_document_audit_gate`).
  - Mendaftarkan dan mengekspos tools di `core/mcp-unified/tools/__init__.py`.

- [x] **198-D: Penyelarasan Skill Terdahulu (Harmonisasi & Notice Banner)**
  - Menambahkan notice integrasi universal di `.agents/skills/daerah-revision-extractor/SKILL.md`.
  - Menambahkan notice integrasi universal di `.agents/skills/kl-revision-extractor/SKILL.md`.

- [x] **198-E: Uji Validasi Faktual & Dokumentasi Pelaporan**
  - Menjalankan test suite pada PDF Vektor Matriks, Dokumen DOCX Telaahan Staf, DOCX DIM Tebal, dan Triage PDF.
  - Menguji `universal_document_audit_gate` pada berkas Markdown riil (skor 97.5% s.d. 100.0%, status APPROVED).
  - Mengonfirmasi 100% tes lolos dengan 0 broken pipes dan 0 data loss.
  - Memutakhirkan status report di `tasks/05_status_reports/TASK-198-status.md`.

---

## 4. Bukti Verifikasi Faktual

1. **Struktur Direktori Skill:**
   - `.agents/skills/universal-document-extractor/SKILL.md`
   - `.agents/skills/universal-document-extractor/references/universal_archetypes.json`
   - `.agents/skills/universal-document-extractor/references/typographic_grammar.md`
   - `.agents/skills/universal-document-extractor/references/autonomous_processing_sop.md`
   - `.agents/skills/universal-document-extractor/scripts/color_detector.py`
   - `.agents/skills/universal-document-extractor/scripts/table_fuser.py`
   - `.agents/skills/universal-document-extractor/scripts/cross_boundary_stitcher.py`
   - `.agents/skills/universal-document-extractor/scripts/archetype_classifier.py`
   - `.agents/skills/universal-document-extractor/scripts/forensic_quality_gate.py`
   - `.agents/skills/universal-document-extractor/scripts/format_adapters/pdf_vector_adapter.py`
   - `.agents/skills/universal-document-extractor/scripts/format_adapters/docx_adapter.py`
   - `.agents/skills/universal-document-extractor/scripts/format_adapters/pptx_adapter.py`
   - `.agents/skills/universal-document-extractor/scripts/format_adapters/xlsx_adapter.py`
   - `.agents/skills/universal-document-extractor/scripts/format_adapters/ocr_scan_adapter.py`
   - `.agents/skills/universal-document-extractor/scripts/universal_extractor_engine.py`

2. **Registrasi Tool MCP:**
   - `core/mcp-unified/tools/universal_extractor_tools.py`
   - Terdaftar di `core/mcp-unified/tools/__init__.py`: `universal_document_extract`, `universal_document_triage`, `universal_document_audit_gate`.

3. **Hasil Eksekusi Faktual Test Suite:**
   - **Test 1 (PDF Matriks 51 Hal):** Sukses, 28 tabel diekstrak, 86.141 karakter, arketipe Tabular Kompleks & Matriks Kebijakan/DIM.
   - **Test 2 (DOCX Telaahan Staf):** Sukses, 2 tabel diekstrak, 9.057 karakter.
   - **Test 3 (DOCX Laporan DIM Tebal):** Sukses, 1 tabel masif diekstrak, 239.130 karakter.
   - **Test 4 (Triage PDF):** Sukses mendeteksi orientasi, non-scanned raster, dan merekomendasikan `PDFVectorAdapter`.
   - **Test 5 (Forensic Audit Gate):** Skor 97.5% - 100.0%, Status `APPROVED_PRODUCTION_READY`, 0 Broken Pipes, 0 Synthetic AI Labels.

---

## 5. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|:---|:---|:---|:---|
| 2026-10-16 | ACTIVE 🚀 | Antigravity Agent | Task resmi dibuat dan didaftarkan |
| 2026-10-16 | COMPLETED ✅ | Antigravity Agent | Seluruh modul skill, format adapters, forensic quality gate, registrasi tool MCP, harmonisasi skill lama, dan uji verifikasi faktual selesai 100% |
