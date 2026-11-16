# PROJECT: Evaluasi & Revisi UU 23/2014 (Sistem Informasi Masukan Pemda)

**ID Proyek:** evaluasi-uu23-2014  
**Tipe:** Legal Intelligence & Interactive Policy Dashboard  
**Status:** PRODUKSI AKTIF  
**Port Alokasi:** 
- Port `8085`: `evaluasi-uu23-serve` (Kanal Internal & Drilldown QA)
- Port `8086`: `evaluasi-uu23-public` (Kanal Publik Peta Substansi)
- Port `8106`: `evaluasi-uu23-access` (Access API & OTP Handoff)

---

## 🏗️ Spesifikasi Arsitektur
- **Teknologi**: Python Static Server + Dynamic Filtering + HTML/JS Viewer
- **Shared Storage**: `storage/master_records/` (778 record pemda terkurasi)
- **Shared Primitives**: PageModel v2, Matriks Konkuren 5/6 Kolom, Universal Document Extractor
- **MCP Scope yang Relevan**: `mcp-office`, `mcp-knowledge`, `mcp-core`

## 🛡️ Batasan & Invariant Proyek
1. Dilarang mengubah skema matriks K1–K4 tanpa menjalankan gate regresi `audit_regression`.
2. Seluruh artefak keluaran HTML wajib tersimpan di `storage/` atau `public/`.
3. Verifikasi konsistensi record pemda wajib melewati gate `verify_output`.

---
*Akta Kelahiran Terstandarisasi The Factory Architecture*
