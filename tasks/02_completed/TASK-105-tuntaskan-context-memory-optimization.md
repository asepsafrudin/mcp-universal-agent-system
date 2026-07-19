# TASK-105: Context Bloat & Memory Efficiency Optimization

**Dibuat:** 2026-07-19
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Antigravity

---

## Deskripsi

Melakukan optimasi penggunaan konteks LLM dan efisiensi memori, membatasi pemuatan otomatis seluruh tools bagi role superadmin, mengompresi docstrings, membatasi output tool yang terlalu besar, serta memperluas jalur skip pada router LLM, dan mengatasi auto-context IDE.

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Menerapkan *Progressive Discovery* (Gating) pada tools orchestrator.
- [x] Kompresi docstring berukuran besar (>120-200 karakter).
- [x] Batasi output untuk list panjang (`MAX_ITEMS` limit dan cap karakter string).
- [x] Jadikan context-brief IDE bersifat on-demand, ubah single source aturan ke `.agents/AGENTS.md`.

## Subtasks

- [x] 105-A: Progressive Discovery (Gating) Tools Tambahan.
- [x] 105-B: Slimming & Kompresi Docstring Tools Utama.
- [x] 105-C: Cap tool output tanpa batas.
- [x] 105-D: Router LLM — perluas jalur skip.
- [x] 105-E: Audit manual submodule `core/mcp-unified`.
- [x] 105-F: Context-brief IDE on-demand (F-11).
- [x] 105-G: Verifikasi dampak dengan data, bukan estimasi.

## Dependensi

- Depends on: None
- Blocks: TASK-106

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Tools tidak muncul bagi role superadmin saat pesan kompleks. | Integrasi deteksi keyword deterministik berdasarkan input teks. |
| Router heuristic memotong query yang valid. | Heuristik memperhitungkan input pendek tanpa intent aksi (< 5 kata). |

## Catatan

Diselesaikan secara bertahap pada sesi sprint 19 Juli 2026. Laporan observabilitas berada di `docs/105-summary/task-105-summary.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | User | Task dibuat dari dokumen awal |
| 2026-07-19 | COMPLETED | Antigravity | Seluruh subtasks A-G diselesaikan |
