# Task: Implementasi olmOCR Gratis via Google Colab & Cloudflare Tunnel

**Status**: ⏳ PENDING / ON HOLD (Sedang dievaluasi alternatif OpenDataLoader)
**Assigned To**: Antigravity Agent

Integrasi ini bertujuan untuk memungkinkan agent mengeksekusi ekstraksi PDF kelas berat menggunakan Vision Language Model 7B (olmOCR) tanpa membebani GPU lokal, melainkan memanfaatkan GPU T4 gratis dari Google Colab.

## Keterbatasan & Konfirmasi Privasi
1. **Skenario Semi-Manual**: Pengguna manusia **harus** membuka link Notebook, menekan tombol "Run All", dan menyalin URL Cloudflare Tunnel yang dihasilkan untuk diberikan kepada Agent.
2. **Privasi Data**: Mengirimkan file ke Google Colab dan melalui Cloudflare Quick Tunnel berarti file akan melewati jaringan internet publik. **DILARANG** mengunggah dokumen yang sangat rahasia atau memiliki tingkat klasifikasi tingkat tinggi tanpa tunnel *private*. 

## Checklist Implementasi

- [ ] **Komponen 1: Script Colab Server (Python Notebook)**
  - Buat file `scripts/colab/olmocr_cloudflare_tunnel.ipynb`.
  - Tambahkan script setup GPU dan instalasi dependensi `olmocr`.
  - Buat *FastAPI endpoint* `/extract` untuk memproses file upload.
  - Jalankan `cloudflared` untuk mendapatkan URL publik.

- [ ] **Komponen 2: MCP Tool (Client)**
  - Buat script tool MCP (misal: `mcp-unified/src/tools/extract_pdf_olmocr.py`).
  - Implementasi HTTP Client yang mengirim PDF lokal ke `tunnel_url/extract` via `multipart/form-data`.
  - Format response handling (mengembalikan string Markdown).
  - Daftarkan tool ini ke dalam server `mcp-unified`.

- [ ] **Komponen 3: Update Knowledge / Skill Agent**
  - Identifikasi file skill OCR yang relevan (misal `.agents/skills/ecc-ocr-manager/SKILL.md`).
  - Tambahkan instruksi kapan harus menggunakan tool `extract_pdf_olmocr`.
  - Tambahkan petunjuk alur kerja semi-manual (meminta user menyalakan Colab).

## Verification
- [ ] Verifikasi script Colab berjalan tanpa error dependensi.
- [ ] Verifikasi tool MCP dapat mengirim PDF dan menerima Markdown dari Colab Endpoint.
- [ ] Uji coba dengan PDF berformat tabel/kompleks.
