# TASK-200: Code Refactoring & Hardening Universal Document Extractor (Resource Management, Hybrid Page Handling, and Strict Edge-Case Sanitization)

**Dibuat:** 2026-10-16  
**Status:** COMPLETED ✅  
**Priority:** HIGH (P1 — Penguatan Keandalan Produksi & Pencegahan Resource Leak)  
**Assignee:** Claude AI Agent (Collaborative Multi-Agent Handover)  
**Inisiatif:** Universal Document Intelligence & RAG Foundation  
**Target Modul:**  
- `.agents/skills/universal-document-extractor/scripts/format_adapters/`  
- `.agents/skills/universal-document-extractor/scripts/`  
- `core/mcp-unified/tools/universal_extractor_tools.py`  

---

## 1. Latar Belakang & Tujuan Refactoring

Setelah implementasi penuh dan pengujian faktual pada **TASK-198** (Standardisasi Universal Document Extractor) dan **TASK-199** (Peresmian Core Agent Persona `document-extractor`) dinyatakan lulus 100%, evaluasi kode mendalam (*code review & hardening audit*) menemukan 5 area yang memerlukan penyempurnaan penulisan kode oleh AI Agent yang memiliki ketelitian tinggi (**Claude**):

1. **Pencegahan Resource Leak:** File descriptor PyMuPDF (`fitz.Document`) dan openpyxl (`Workbook`) belum ditutup secara deterministik via `close()` / Context Manager (`__enter__` / `__exit__`).
2. **Penanganan Halaman Campuran (Hybrid Pages):** Logika biner `if tables_in_page:` pada PDF Vektor berisiko mengabaikan teks naratif pengantar/judul atau penutup/tanda tangan di halaman yang sama dengan tabel.
3. **Pembersihan Dead Code & Merged Cells DOCX:** Variabel `seen_texts` di `docx_adapter.py` tidak digunakan, serta sel gabungan horizontal belum disaring berbasis identitas elemen XML (`cell._tc`).
4. **Efisiensi Regex & Tipografi Spasi Markdown:** Regex pada `ColorDetector.clean_adjacent_markdown` belum di-precompile di level modul/class, dan pemisahan whitespace ujung pada penanda format Markdown perlu disempurnakan.
5. **Normalisasi Baris Baru & Safe Encoding:** Dukungan baris baru Windows (`\r\n` / `\r`) pada `table_fuser.py` dan penambahan `errors="replace"` pada operasi I/O teks MCP tools.

---

## 2. Acceptance Criteria (Kriteria Keberterimaan untuk Claude)

- [x] **AC-1 (Resource Management):**
  - `PDFVectorAdapter` dan `OCRScanAdapter` mengimplementasikan method `close()` serta dunder method `__enter__` dan `__exit__` untuk menutup `self.doc`.
  - `XLSXAdapter` mengimplementasikan method `close()` serta context manager untuk menutup `self.wb`.
  - `UniversalDocumentExtractor.extract_document` membungkus pemanggilan adapter dengan blok `try ... finally: adapter.close()`.
  - Fungsi `universal_document_triage` di `core/mcp-unified/tools/universal_extractor_tools.py` menutup `doc` dengan blok `try ... finally: doc.close()`.
- [x] **AC-2 (Hybrid Page Extraction):**
  - `PDFVectorAdapter.extract_with_styles()` mengekstrak blok teks narasi yang berada di luar batas kotak tabel (`t.bbox`), sehingga teks judul lampiran di atas tabel dan catatan/tanda tangan di bawah tabel tidak terlewatkan.
- [x] **AC-3 (DOCX Table Hardening & Dead Code Removal):**
  - Menghapus variabel `seen_texts = set()` yang tidak terpakai di `docx_adapter.py`.
  - Menerapkan pelacakan elemen XML sel (`cell._tc`) agar sel horizontal yang di-merge (`gridSpan`) tidak mengekstrak teks duplikat di kolom berturut-turut.
- [x] **AC-4 (Regex Performance & Spacing):**
  - Mengompilasi pola regex di tingkat class/module (`re.compile`) pada `color_detector.py`.
  - Menangani leading/trailing whitespace pada fungsi `format_span()` agar formatting Markdown (`**`, `*`, `~~`) selalu valid secara standar CommonMark/GFM.
- [x] **AC-5 (Safe Decoding & Newlines):**
  - Menambahkan normalisasi `\r\n` dan `\r` ke `\n` pada `TableDeFragmenter.clean_cell_text()` di `table_fuser.py`.
  - Menambahkan `errors="replace"` pada pembacaan teks di `universal_document_audit_gate()`.
- [x] **AC-6 (Zero Regression):**
  - Seluruh pengujian faktual pada `scratch/test_suite_factual_verification.py` dan `scratch/test_ai_orchestrator_docintel.py` tetap berstatus `PASSED` dengan skor mutu `ForensicQualityGate` $\ge 90\%$.

---

## 3. Rincian Titik Modifikasi (File & Line Guidance)

### 3.1. `format_adapters/pdf_vector_adapter.py`
- Tambahkan method `close(self)`:
  ```python
  def close(self):
      if hasattr(self, "doc") and self.doc:
          try:
              self.doc.close()
          except Exception:
              pass

  def __enter__(self):
      return self

  def __exit__(self, exc_type, exc_val, exc_tb):
      self.close()
  ```
- Pada `extract_with_styles()`:
  - Saat `tables_in_page` terdeteksi, kumpulkan `table_bboxes = [t.bbox for t in tables_in_page]`.
  - Ekstrak teks blok narasi yang koordinatnya tidak beririsan dengan `table_bboxes` (misal sebelum tabel dan sesudah tabel).

### 3.2. `format_adapters/ocr_scan_adapter.py`
- Tambahkan method `close()` dan `__enter__` / `__exit__` serupa untuk menutup `self.doc`.
- Pada `detect_orientation()`, pastikan objek `pix` dibersihkan (`pix = None`).

### 3.3. `format_adapters/xlsx_adapter.py`
- Tambahkan method `close()` dan `__enter__` / `__exit__` untuk memanggil `self.wb.close()`.
- Pada `_unmerge_and_fill()`, tambahkan pengecekan batas grid (`min_row - 1 < len(grid)` dan `min_col - 1 < len(grid[0])`).

### 3.4. `format_adapters/docx_adapter.py`
- Hapus baris `seen_texts = set()`.
- Gunakan `seen_tcs = set()` untuk memeriksa `cell._tc`: jika `cell._tc in seen_tcs`, biarkan string kolom kosong `""` daripada menduplikasi teks yang sama pada kolom hasil merge.

### 3.5. `scripts/color_detector.py`
- Pre-compile regex di tingkat class:
  ```python
  RE_ADJACENT_BOLD = re.compile(r"\*\*\s+\*\*")
  RE_ADJACENT_ITALIC = re.compile(r"(?<!\*)\*\s+\*(?!\*)")
  RE_ADJACENT_RED = re.compile(r'</span>\s*<span style="color:red">')
  ```
- Pada `format_span()`:
  - Ekstrak spasi: `leading_ws = len(text) - len(text.lstrip())`, `trailing_ws = len(text) - len(text.rstrip())`.
  - Bungkus kata intinya: `core = text.strip()`.
  - Gabungkan kembali dengan spasi asli.

### 3.6. `scripts/table_fuser.py`
- Normalisasi baris baru di awal `clean_cell_text()`:
  ```python
  normalized = str(text).replace("\r\n", "\n").replace("\r", "\n")
  lines = [line.strip() for line in normalized.split("\n") if line.strip()]
  ```

### 3.7. `scripts/universal_extractor_engine.py`
- Bungkus blok ekstraksi dengan `try ... finally`:
  ```python
  adapter = None
  try:
      # inisialisasi adapter
      raw_result = adapter.extract(...)
  finally:
      if adapter and hasattr(adapter, "close"):
          adapter.close()
  ```

### 3.8. `core/mcp-unified/tools/universal_extractor_tools.py`
- Pada `universal_document_triage()`:
  ```python
  doc = fitz.open(str(target_file))
  try:
      # evaluasi orientasi dan teks
  finally:
      doc.close()
  ```
- Pada `universal_document_audit_gate()`:
  ```python
  md_content = target_md.read_text(encoding="utf-8", errors="replace")
  ```

---

## 4. Protokol Verifikasi (Wajib Dijalankan oleh Claude)

Setelah seluruh refactoring selesai diaplikasikan, jalankan script pengujian:
```bash
/home/aseps/MCP/.venv/bin/python scratch/test_suite_factual_verification.py
/home/aseps/MCP/.venv/bin/python scratch/test_ai_orchestrator_docintel.py
```

**Kriteria Lulus:**
1. Status pengujian: **PASSED (100% SUKSES)**.
2. Tidak ada error pembukaan/penutupan berkas (`ValueError: I/O operation on closed file` atau unclosed descriptors).
3. Skor `ForensicQualityGate` pada seluruh arketipe $\ge 90\%$ tanpa temuan berbobot `CRITICAL`.
