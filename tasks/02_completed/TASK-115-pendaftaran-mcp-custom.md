# TASK-115: Pendaftaran Custom MCP Server ke Konfigurasi Antigravity

**Dibuat:** 2026-07-21
**Status:** ✅ COMPLETED
**Priority:** HIGH
**Assignee:** Antigravity

---

## Deskripsi

Task ini adalah implementasi perbaikan dari hasil temuan TASK-113 dan TASK-114.
Saat ini, custom MCP server milik proyek (seperti `sql-mcp-server` dan `mcp-unified`) belum didaftarkan di dalam konfigurasi IDE Antigravity (`~/.gemini/config/mcp_config.json`), sehingga Agent tidak memiliki kapabilitas database/kustom yang esensial.

Task ini bertujuan untuk:
1. Mencari perintah (*command*) dan argumen yang benar untuk meluncurkan `sql-mcp-server` dan `mcp-unified`.
2. Menambahkan konfigurasi kedua server tersebut ke dalam file `~/.gemini/config/mcp_config.json` tanpa merusak konfigurasi server *default* yang sudah ada.

## Acceptance Criteria

- [x] Konfigurasi (command + args) untuk `sql-mcp-server` dan `mcp-unified` ditemukan dengan benar dari repository ini.
- [x] File `~/.gemini/config/mcp_config.json` berhasil diperbarui dan kini memuat entry untuk `sql-mcp-server` dan `mcp-unified`.
- [x] Syntax JSON pada `mcp_config.json` dipastikan valid.
- [x] Task ini didokumentasikan selesai dan di-commit ke repositori.
