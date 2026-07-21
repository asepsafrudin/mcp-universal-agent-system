# TASK-116: Perbaikan Pendaftaran MCP mcp-unified (Isu Stdout Pollution)

**Dibuat:** 2026-07-21
**Status:** ✅ COMPLETED
**Priority:** MEDIUM
**Assignee:** aseps

---

## Deskripsi

Hasil verifikasi dari implementasi TASK-115 menunjukkan bahwa meskipun `sql-mcp-server` berhasil di-load oleh Antigravity, server `mcp-unified` gagal terdaftar di *context* agen.

Penyebabnya (Root Cause) telah diidentifikasi: 
Konfigurasi `mcp_config.json` memanggil script `run_mcp_with_services.sh start-stdio`. Script bash ini mencetak log ke `stdout` (seperti `✅ Starting MCP stdio server...`) sebelum menjalankan server python. Akibatnya, protokol JSON-RPC yang digunakan oleh MCP menjadi rusak (karena klien MCP mengharapkan `stdout` murni hanya berisi JSON-RPC tanpa *log bash*).

## Acceptance Criteria

- [x] Konfigurasi `mcp-unified` di `~/.gemini/config/mcp_config.json` diubah agar memanggil interpreter Python secara langsung (mis. `/home/aseps/MCP/.venv/bin/python`) ke `mcp_server.py`.
- [x] Atribut `env` ditambahkan di `mcp_config.json` (seperti `PYTHONPATH`) untuk memastikan semua dependensi modul ter-load dengan benar tanpa mengandalkan script bash.
- [x] Alternatif lain: Script `run_mcp_with_services.sh` dimodifikasi agar mengalihkan semua *echo log* ke `stderr` (`>&2`) saat dijalankan dengan parameter `start-stdio`.
- [x] Verifikasi bahwa `mcp-unified` berhasil ter-load dan *tools*-nya muncul dalam *context* agen.
