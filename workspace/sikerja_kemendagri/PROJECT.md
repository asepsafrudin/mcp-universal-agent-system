# PROJECT: SIKERJA Kemendagri Automation Pipeline

**ID Proyek:** sikerja_kemendagri  
**Tipe:** Automation Scraper & Daily Performance Report Injector  
**Status:** PRODUKSI AKTIF  

---

## 🏗️ Spesifikasi Arsitektur
- **Teknologi**: Python Playwright + Google Sheets API v4
- **Entrypoint produksi**: `run_laporan.py` (logika inti di paket `core/`)
- **Shared Storage**: `storage/sikerja/` — laporan rekonsiliasi, karantina `unverified`, manifest pembersihan, ekspor sumber
- **State idempotensi**: `workspace/sikerja_kemendagri/sikerja_sync_state.json` (gitignored; audit + verifikasi, bukan penentu tunggal)
- **MCP Scope yang Relevan**: `browser`, `mcp-core` (catatan: tool MCP SIKERJA belum ada — lihat TASK-302)

## 🛡️ Batasan & Invariant Proyek
1. Validasi Batasan Waktu: Seluruh injeksi laporan harian wajib diverifikasi sesuai jadwal cut-off jam kerja resmi Kemendagri.
2. Keamanan Kredensial: Akun SSO Kemendagri dimuat secara aman dari environment terenkripsi (`config/env/`), dilarang hardcoded.
3. Verifikasi Hasil: status sukses hanya `VERIFIED` (terbukti pada sapuan ulang); `INJECTED` bukan sukses.
4. Idempotensi Lintas Status: sapuan mencakup tab Belum diperiksa, Disetujui, dan Ditolak.

---
*Akta Kelahiran Terstandarisasi The Factory Architecture*
