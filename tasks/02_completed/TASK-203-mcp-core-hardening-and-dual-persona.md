# TASK-203: MCP Core Hardening & Persona Agentic IDE Dual-Track Architecture

## 📌 Status
- **Status:** Completed (100% Selesai)
- **Prioritas:** High / Architectural Core
- **Tenggat/Target:** 2026-10-16
- **Selesai Pada:** 2026-10-16
- **Inisiator:** Sinergi Pembelajaran Model (Claude & Antigravity)

---

## 🎯 Tujuan
Mentranslasikan pemahaman dan temuan empiris dari pola kerja model (kekuatan mikroskopis dan titik friksi operasional) ke dalam penguatan arsitektur nyata:
1. **MCP Core (`core/mcp-unified`)**: Menghilangkan risiko subprocess hang/buffer-blockage dengan `ProcessGuard` (timeout + unbuffered pipe), pre-flight dependency checker otomatis (LibreOffice, OCR), token-budget aware slicing, dan promosi `document_quality_gate` sebagai tool resmi server MCP.
2. **Persona Agentic IDE**: Memformalkan sinergi **Dual-Role (Lead Orchestrator vs. Deep Forensic Auditor)**, membakukan aturan *Micro-Precision* di `.agents/rules/`, dan menerapkan protokol *Task Chunking* (<300 baris diff per tahap) untuk mencegah *context exhaustion*.

---

## 📋 Rincian Fase Pengerjaan

### Fase 1: Hardening Infrastruktur `core/mcp-unified`
- [x] 1.1 Buat utilitas `core/mcp-unified/utils/process_guard.py` dengan timeout deterministik, non-blocking pipe reading, dan auto-inject `PYTHONUNBUFFERED=1`.
- [x] 1.2 Buat utilitas `core/mcp-unified/utils/dependency_checker.py` untuk validasi otomatis sebelum eksekusi tool (LibreOffice, Tesseract, Poppler).
- [x] 1.3 Buat helper `core/mcp-unified/utils/token_budget.py` untuk slicing payload dokumen besar.

### Fase 2: Promosi Tooling Forensic Quality Gate ke MCP Core
- [x] 2.1 Daftarkan tool MCP resmi `document_quality_gate` di `core/mcp-unified/tools/universal_extractor_tools.py` (mendukung input langsung `markdown_content`).
- [x] 2.2 Hubungkan ke tool registration hub di `core/mcp-unified` dan pasang preflight check di `universal_document_extract`.

### Fase 3: Rekayasa Persona Agentic IDE & Aturan Micro-Precision
- [x] 3.1 Terbitkan `.agents/rules/micro_precision_engineering.md` (CommonMark strictness, newline normalization, "Audit the Gate first", dan *Unfiltered Coverage Matrix*).
- [x] 3.2 Sambungkan aturan ke `.agents/AGENTS.md` (Protokol 16) dan `AGENTS.md` root.
- [x] 3.3 Tambahkan panduan *Task Chunking Protocol* pada sistem task `.agents/workflows/task-management-system.md`.

### Fase 4: Validasi, Pengujian Sistemik, & Persistensi Memori
- [x] 4.1 Tulis dan jalankan test suite di `tests/test_mcp_core_resiliency.py` (11 unit test lolos 100%).
- [x] 4.2 Verifikasi `pytest` 100% lulus tanpa regresi (`test_universal_extractor.py`: 22 passed, 0 failed, 1 skipped).
- [x] 4.3 Pindahkan task ke `tasks/02_completed/` dan perbarui `tasks/tasks_manifest.json`.
- [x] 4.4 Simpan memori pengalaman ke MemForge LTM (`puu:system:orchestrator` / `shared_tech`).

---

## 🚦 Acceptance Criteria (AC) Faktual
- [x] **AC-1:** `ProcessGuard` berhasil mengeksekusi perintah eksternal dengan timeout ketat dan menghentikan proses yang macet secara bersih tanpa zombie process.
- [x] **AC-2:** `DependencyChecker` memberikan diagnosa JSON terstruktur saat dependensi sistem tidak ditemukan, tanpa menimbulkan unhandled exception.
- [x] **AC-3:** Tool `document_quality_gate` terdaftar di MCP Unified dan berhasil memverifikasi dokumen dengan toleransi false-positive (baris kosong batas tabel).
- [x] **AC-4:** Rulebook `.agents/rules/micro_precision_engineering.md` aktif dan tercatat di dokumentasi aturan workspace.
- [x] **AC-5:** Test suite lolos 100% (11 passed resiliency + 22 passed universal extractor) dan dicatat di LTM MemForge.
