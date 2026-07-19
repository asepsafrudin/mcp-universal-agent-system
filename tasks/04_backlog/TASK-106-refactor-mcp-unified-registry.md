# TASK-106: Refaktor MCP Unified Registry & Discovery (F-08)

## Latar Belakang
Berdasarkan audit manual pada TASK-105 (subtask 105-E) terhadap submodule `core/mcp-unified`, terbukti bahwa masalah F-08 masih terjadi. `bootstrap.py` mendaftarkan puluhan tools secara statis (eager loading), dan `discovery.py` melakukan *auto-discovery* pada semua file skrip yang ada, mengonversinya menjadi tools tanpa *lazy-loading*. Hal ini menyebabkan *context bloat* dan membanjiri LLM dengan 88+ tools sekaligus pada tahap inisialisasi.

## Acceptance Criteria
1. Modifikasi `core/bootstrap.py` dan `execution/registry.py` untuk menerapkan mekanisme *lazy-loading* tools atau pengelompokan (kategorisasi) tools yang lebih efisien, menghindari pemuatan semua skema tools sekaligus ke dalam satu objek.
2. Filter *auto-discovery* di `discovery.py` agar hanya mengekspos tools sesuai kebutuhan konteks pengguna atau *intent* spesifik (sejalan dengan *progressive discovery* di layer orchestrator).
3. Pastikan *backward compatibility* tetap terjaga untuk skrip eksternal (bash `.sh` dan Node.js `.js`).
4. Uji dan validasi bahwa perubahan pada inti registrasi ini tidak merusak fungsi tool yang sudah ada saat dipanggil oleh LangGraph Orchestrator atau klien *Server-Sent Events* (SSE).
