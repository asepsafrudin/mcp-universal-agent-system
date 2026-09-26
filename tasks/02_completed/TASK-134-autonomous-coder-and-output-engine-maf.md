# TASK-134: Implementasi Autonomous Coder & Output Engine (MAF-Based)

**Dibuat:** 2026-09-25  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity (Universal MCP Architect Persona)  
**Referensi Arsitektur:** [`arsitektur_mcp_agent_coder_output.md`](file:///home/aseps/.gemini/antigravity-ide/brain/c1650c1e-af36-422e-9a5a-6843839dbb45/arsitektur_mcp_agent_coder_output.md)  
**Status Report:** [`tasks/05_status_reports/TASK-134-status.md`](file:///home/aseps/MCP/tasks/05_status_reports/TASK-134-status.md)

---

## Deskripsi

Membangun **Autonomous Code & Output Engine** di dalam `core/mcp-unified/` berbasis **Microsoft Agent Framework (MAF)** untuk memisahkan secara tegas antara **eksekusi deterministik** (AST parsing, sandbox, pengujian, rendering template, validasi skema) dan **penalaran LLM** (perencanaan, penulisan kode, diagnosis error traceback). Engine ini diekspos ke Agentic IDE (Antigravity/Cline) melalui 3 perkakas MCP deklaratif yang menghasilkan ringkasan terstruktur (< 500 token) tanpa mencemari context window IDE dengan traceback mentah atau file dump.

---

## Kriteria Keberhasilan (Definition of Done)

- [x] **DoD-1: Antarmuka Minimal via MCP.** IDE memanggil `code_agent_execute`, `report_agent_render`, atau `script_pipeline_run` dengan kontrak Pydantic. Output berupa objek terstruktur ringkas (< 500 token) tanpa ada traceback atau file dump mentah masuk ke context window. (Lolos test suite)
- [x] **DoD-2: Kode Tervalidasi di Sandbox Lokal.** Kode lolos pemeriksaan AST dan dry-run pengujian di virtualenv workspace user `aseps`, tanpa `sudo`, dengan akses file dibatasi allowlist (`scripts/`, `scratch/`, `storage/`). Kegagalan setelah batas self-healing maksimal 3 iterasi tetap menyisakan draft terisolasi. (Lolos test suite)
- [x] **DoD-3: Laporan Sesuai Standar Formal SATRIA.** Dokumen HTML/PDF yang dihasilkan memenuhi standar SATRIA: kop resmi Ditjen Bina Bangda, penomoran otomatis, filter interaktif, siap cetak A4, dan lolos validasi skema deterministik sebelum diserahkan ke IDE. (Lolos test suite)
- [x] **DoD-4: Ketertelusuran Penuh (Traceability).** Setiap pemanggilan terekam dalam audit trail dengan `trace_id` unik (timestamp, parameter, exit code, hash artefak). (Lolos test suite)
- [x] **DoD-5: Serena MCP Mode Lightweight (stdio).** Serena symbol indexing dikonfigurasi berjalan on-demand via `stdio` (`uv run serena-mcp-server`) agar hemat RAM.

---

## Subtasks

- [x] **134-A: Schema Kontrak & Enforcement Middleware**
  - Buat `core/mcp-unified/execution/contracts.py` dengan model Pydantic (`CodeExecutionRequest`, `CodeExecutionResponse`, `ReportRenderRequest`, `ReportRenderResponse`). (SELESAI)
  - Buat `core/mcp-unified/execution/middleware.py` untuk penegakan allowlist path (`scripts/`, `storage/`, `scratch/`), pencegahan `sudo`, dan pembangkitan `trace_id` audit log. (SELESAI)
- [x] **134-B: Sandbox Executor & Deterministik AST Verifier**
  - Buat `core/mcp-unified/execution/sandbox_runner.py` untuk menjalankan kode di virtualenv workspace (`/home/aseps/MCP/.venv/bin/python`) dengan subprocess terisolasi, timeout, dan penangkapan exit code + stderr terformat. (SELESAI)
  - Implementasikan AST parser (`ast.parse`) sebelum eksekusi. (SELESAI)
- [x] **134-C: Engine Template Formal SATRIA (Jinja2 Service)**
  - Buat `core/mcp-unified/services/report_service.py` yang membungkus `storage/templates/formal_report_template.html`. (SELESAI)
  - Dukung injeksi data tabel dinamis, KPI metric cards, quick-filter tabs, dan stempel verifikasi SATRIA. (SELESAI)
- [x] **134-D: Registrasi 3 Tool MCP di `core/mcp-unified/execution/registry.py`**
  - Daftarkan `code_agent_execute`, `report_agent_render`, dan `script_pipeline_run` ke dalam tool registry `mcp-unified`. (SELESAI)
  - Pastikan output mematuhi batas token (< 500 token) dan menyimpan artefak ke path yang benar. (SELESAI)
- [x] **134-E: Pengujian End-to-End & Verifikasi Protokol**
  - Jalankan test suite untuk memastikan fungsi berjalan green. (SELESAI - 6 passed in 0.63s)
  - Verifikasi file hasil tidak dimiliki root (`aseps:aseps`). (SELESAI)
  - Dokumentasikan hasil verifikasi di walkthrough log. (SELESAI)

---

## Dependensi

- Depends on: None (Komponen modular di `core/mcp-unified/`)
- Blocks: None (Siap digunakan sebagai dependency untuk task-task selanjutnya)

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| **Kebocoran Perintah `sudo` / Root Permission** | Middleware Python secara deterministik memeriksa dan memblokir string `sudo` serta memeriksa user runtime `aseps`. |
| **Context Window Bloat di Agent IDE** | Enforce pemotongan response JSON maksimal 500 token; log lengkap disimpan di `logs/` atau `storage/`. |
| **RAM Exhaustion dari Serena / Docker** | Serena dikonfigurasi stdio on-demand via `uv`, tanpa background daemon berat. |
| **Eksekusi Tak Berujung (Infinite Loop)** | Timeout keras (default 60s, max 300s) pada sandbox subprocess runner. |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-09-25 | ACTIVE | Antigravity | Task dibuat berdasarkan revisi arsitektur MAF & Definition of Done |
| 2026-09-25 | COMPLETED | Antigravity | Seluruh subtask 134-A..E selesai, 100% test suite passed (6/6), dipindahkan ke completed |
