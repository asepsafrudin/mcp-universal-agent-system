# TASK-197: Agent Skill & Tooling `kl-revision-extractor` untuk Rekonstruksi Presisi Dokumen Masukan K/L Revisi UU 23/2014

**Dibuat:** 2026-10-14  
**Diselesaikan:** 2026-10-14  
**Status:** COMPLETED ✅  
**Priority:** HIGH (P1 — Fondasi Standarisasi Korpus Masukan Revisi UU 23/2014)  
**Assignee:** Antigravity AI Agent  
**Inisiatif:** Improving MCP & Agentic Tooling Ecosystem  
**Target Lokasi:**  
- Skill Root: `.agents/skills/kl-revision-extractor/`  
- Tool MCP: `core/mcp-unified/tools/kl_revision_tools.py`  

---

## 1. Deskripsi

Dalam rangkaian audit dan ekstraksi dokumen masukan/usulan Kementerian/Lembaga (K/L) terhadap revisi UU 23/2014 tentang Pemerintahan Daerah, teridentifikasi pola berulang dan detailing krusial yang memerlukan penanganan khusus:
1. **Pola Dokumen**: Pemisahan berkas menjadi Surat Pengantar (*cover letter*) dan Lampiran Teknis (*technical annex* matriks pembagian urusan konkuren / naskah telaah yuridis).
2. **Detailing Visual & Semantik Hukum**: Frasa usulan baru ditandai teks **merah** (`<span style="color:red">`), klausul dihapus dengan **strikethrough** (`~~...~~`), tajuk klaster dengan **underline & bold**, serta **nested indentation** bertingkat (Bab $\rightarrow$ Angka Arab $\rightarrow$ Huruf $\rightarrow$ Angka Kurung $\rightarrow$ Huruf Kurung $\rightarrow$ Bullet).
3. **Anomali Parser PDF/OCR**: Fragmentasi kata (*broken word-wrapping* per kata pada kolom sempit) dan kalimat terpotong antarhalaman (*cross-page break*).

Task ini membakukan seluruh pemahaman dan prosedur di atas ke dalam **Agent Skill Resmi** (berbasis standar https://agentskills.io) lengkap dengan script engine mandiri dan registrasi tool MCP di `mcp-unified`.

---

## 2. Acceptance Criteria

- [x] (Wajib) Mengikuti struktur standar terbuka Agent Skill: direktori `.agents/skills/kl-revision-extractor/` berisi `SKILL.md`, `scripts/`, `references/`.
- [x] (Wajib) Engine Python `scripts/kl_extractor_engine.py` mampu membaca PDF secara layout-aware dan mengekstrak teks dengan mempertahankan atribut visual warna merah (`#FF0000`), coretan (*strikethrough*), tebal/garis bawah (*underline*).
- [x] (Wajib) Modul `table_fuser.py` mampu menggabungkan token terfragmentasi per kata pada kolom sempit menjadi kalimat utuh dan menyatukan tabel multi-halaman bersambung tanpa duplikasi header.
- [x] (Wajib) Modul `cross_page_stitcher.py` mampu menyambungkan kalimat yang terputus di batas halaman (misal dasar halaman ganjil ke atas halaman genap).
- [x] (Wajib) Terdaftar sebagai MCP Tool di `core/mcp-unified` (`kl_extract_revision_document` & `kl_audit_document_style`).
- [x] (Wajib) Teruji valid pada berkas masukan K/L (Berkas 12 Kemendag dan Berkas 15 Kemenhub) dengan verifikasi faktual output.

---

## 3. Subtasks

- [x] **197-A: Perancangan SOP & Dokumentasi Skill (`SKILL.md` + `references/`)**
  - Membuat `.agents/skills/kl-revision-extractor/SKILL.md` berisi taksonomi dokumen K/L, aturan tipografi hukum, panduan perbaikan token, dan panduan linking antar-berkas.
  - Membuat `references/legal_typography_rules.md` dan `references/document_archetypes.json`.

- [x] **197-B: Pengembangan Engine Ekstraksi Berbasis Layout & Style (`scripts/`)**
  - Implementasi deteksi warna teks berbasis PyMuPDF `span["color"]` (konversi RGB `#FF0000` ke `<span style="color:red">`).
  - Implementasi deteksi garis strikethrough dan formatting tebal/miring/garis bawah di `color_detector.py`.
  - Implementasi fusi kalimat di kolom tabel sempit di `table_fuser.py`.

- [x] **197-C: Implementasi Cross-Page Stitcher & Table Continuity**
  - Deteksi kalimat menggantung di dasar halaman dan penyambungan mulus ke halaman berikutnya di `cross_page_stitcher.py`.
  - Penataan indentasi bertingkat narasi hukum (spasi gantung 4 spasi / nested list markdown).

- [x] **197-D: Registrasi Tool & Integrasi Hub MCP Unified**
  - Menulis wrapper tool di `core/mcp-unified/tools/kl_revision_tools.py`.
  - Mendaftarkan tool ke loader `core/mcp-unified/tools/__init__.py`.

- [x] **197-E: Uji Validasi & Verifikasi Faktual**
  - Menjalankan uji coba audit pada Berkas 15 Kemenhub (10 halaman, 3 tabel, non-merah).
  - Menjalankan uji coba audit pada Berkas 12 Kemendag (21 halaman, 20 tabel, merah terdeteksi positif `Has Red Text: True`).
  - Melakukan update log task dan kompilasi laporan walkthrough.

---

## 4. Dependensi

- **Depends on:** Ekosistem Python `.venv` (`pymupdf` / `fitz`), `core/mcp-unified/`
- **Blocks:** None (Mempercepat otomatisasi audit berkas masukan K/L berikutnya)

---

## 5. Bukti Verifikasi Faktual

1. **Struktur Direktori Skill:**
   - `.agents/skills/kl-revision-extractor/SKILL.md`
   - `.agents/skills/kl-revision-extractor/references/legal_typography_rules.md`
   - `.agents/skills/kl-revision-extractor/references/document_archetypes.json`
   - `.agents/skills/kl-revision-extractor/scripts/color_detector.py`
   - `.agents/skills/kl-revision-extractor/scripts/table_fuser.py`
   - `.agents/skills/kl-revision-extractor/scripts/cross_page_stitcher.py`
   - `.agents/skills/kl-revision-extractor/scripts/kl_extractor_engine.py`

2. **Registrasi Tool MCP:**
   - `core/mcp-unified/tools/kl_revision_tools.py`
   - Terdaftar di `core/mcp-unified/tools/__init__.py`: `kl_extract_revision_document`, `kl_audit_document_style`.
   - Output testing: `FOUND_KL_FUNCTION_TOOLS: ['kl_extract_revision_document', 'kl_audit_document_style']`.

3. **Hasil Audit Berkas Uji Coba:**
   - Berkas 15 (Kemenhub): 10 Halaman, 3 Tabel (Hal 1-3), Non-merah (`red=False`).
   - Berkas 12 (Kemendag): 21 Halaman, 20 Tabel (Hal 2-21), Merah terdeteksi (`Has Red Text: True`).

---

## 6. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|:---|:---|:---|:---|
| 2026-10-14 | ACTIVE 🚀 | Antigravity Agent | Task resmi dibuat dan didaftarkan |
| 2026-10-14 | COMPLETED ✅ | Antigravity Agent | Seluruh modul skill, engine scripts, registrasi tools MCP, dan uji validasi selesai 100% |
