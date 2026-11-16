# PROJECT: SIKERJA Kemendagri Automation Pipeline

**ID Proyek:** sikerja_kemendagri  
**Tipe:** Automation Scraper & Daily Performance Report Injector  
**Status:** PRODUKSI AKTIF  

---

## 🏗️ Spesifikasi Arsitektur
- **Teknologi**: Python Playwright + Google Sheets API v4
- **Shared Storage**: `storage/sikerja/` (State cookie & run logs)
- **MCP Scope yang Relevan**: `browser`, `mcp-core`

## 🛡️ Batasan & Invariant Proyek
1. Validasi Batasan Waktu: Seluruh injeksi laporan harian wajib diverifikasi sesuai jadwal cut-off jam kerja resmi Kemendagri.
2. Keamanan Kredensial: Akun SSO Kemendagri dimuat secara aman dari environment terenkripsi (`config/env/`), dilarang hardcoded.

---
*Akta Kelahiran Terstandarisasi The Factory Architecture*
