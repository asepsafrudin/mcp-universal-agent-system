# TASK-106: Refaktor MCP Unified Registry & Discovery

**Dibuat:** 2026-07-19
**Status:** SUPERSEDED (Digantikan oleh arsitektur Modular MCP v4.4, config/modular-servers.json, dan TASK-310)
**Priority:** HIGH
**Assignee:** TBD

---

## Deskripsi

Berdasarkan audit manual pada TASK-105 (subtask 105-E) terhadap submodule `core/mcp-unified`, masalah F-08 masih terjadi. `bootstrap.py` mendaftarkan puluhan tools secara statis (eager loading), dan `discovery.py` melakukan *auto-discovery* pada semua file skrip yang ada tanpa filter intensi (intent-based filtering). Ini menyebabkan *context bloat* akibat 88+ tools termuat sekaligus. Perlu ada refaktorisasi besar pada sistem registry dan discovery untuk mengubahnya menjadi _lazy-loading_ di sisi server core.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Modifikasi `core/bootstrap.py` dan `execution/registry.py` untuk menerapkan *lazy-loading* tools.
- [ ] Filter *auto-discovery* di `discovery.py` agar hanya mengekspos tools sesuai kebutuhan atau *intent* spesifik.
- [ ] Pastikan *backward compatibility* tetap terjaga untuk skrip eksternal (bash `.sh` dan Node.js `.js`).
- [ ] Uji validasi integrasi *lazy-loading* dengan LangGraph Orchestrator atau klien SSE (Server-Sent Events).

## Subtasks

- [ ] 106-A: Audit teknis lanjutan fungsi dan struktur `registry.py` & `bootstrap.py`.
- [ ] 106-B: Refaktor `registry.py` untuk mengadopsi mekanisme *lazy loading*.
- [ ] 106-C: Implementasi *Intent-based Filtering* pada `discovery.py`.
- [ ] 106-D: Testing fungsionalitas dan integrasi *backward compatibility*.

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Tool lama tidak ter-load karena filter *auto-discovery*. | Konfigurasi daftar putih (*whitelist*) tools esensial dan uji coba integratif bertahap. |
| Rusaknya integrasi klien eksternal yang bergantung pada eager load. | Sediakan API fallback atau notifikasi ke klien bila tool ter-*lazy load*. |

## Catatan

Pastikan mengikuti prinsip arsitektur 4-layer dan *Data Loss Prevention*.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | Antigravity | Task dibuat sebagai hasil temuan TASK-105 |
