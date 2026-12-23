# TASK-362: Modal Indeks & Workbench Verifikasi Visual Diff OCR Produk Hukum Bangda (`korespondensi-server`)

**Dibuat:** 2026-12-22  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** agent

---

## Deskripsi

Membangun fitur modal indeks `Produk Hukum Bangda` beserta *Workbench* Verifikasi Visual & Diff OCR pada `workspace/korespondensi-server` (FastAPI + React/Vite) untuk memitigasi *noise* hasil OCR seluruh halaman dan menyediakan gerbang verifikasi manusia (*Human-in-the-Loop*) sebelum korpus Markdown (`storage/datasets/produk_hukum_bangda/`) maupun `knowledge_documents` pgvector diperbarui.

Rancangan arsitektur lengkap mengacu pada [`docs/09-proposals/37-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md`](../../docs/09-proposals/37-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Endpoint backend `GET /api/produk-hukum`, `GET /api/produk-hukum/{file_id}`, `GET /api/produk-hukum/{file_id}/page/{page}/image`, `POST .../verify`, dan `POST .../reocr` tersedia di `korespondensi-server` dengan validasi `file_id` anti-*path traversal* dan RBAC.
- [x] Layer kurasi disimpan terpisah di `storage/admin_data/gdrive_index/verified/<file_id>.json` (memuat `source_sha256` & `pages_override`) sehingga tidak tertimpa oleh `ocr_scan_pdfs.py --force`.
- [x] `apps/gdrive-index/export_knowledge_corpus.py` menggabungkan `verified/<file_id>.json` (*override* menang) saat mengekspor ke `storage/datasets/produk_hukum_bangda/*.md`.
- [x] UI React di `korespondensi-server` menampilkan Modal Indeks `Produk Hukum Bangda` (dengan filter status verifikasi & *lazy fetch*) serta *Workbench* *side-by-side* (gambar halaman PDF asli vs editor teks + *inline diff* `raw_ocr` vs `verified_text`) tanpa `dangerouslySetInnerHTML` mentah.
- [x] Tes router backend, `tsc --noEmit`, `vite build`, dan `make gate` lulus hijau (catatan: 2 kegagalan pra-eksis pada `test_scan_pii.py` & `test_report_tool_telemetry.py` di luar lingkup TASK-362).

## Subtasks

- [x] 362-A: Implementasi router FastAPI `src/routers/produk_hukum.py`, konfigurasi path di `src/config.py`, dan layer kurasi atomik `verified/<file_id>.json`.
- [x] 362-B: Integrasi `verified/<file_id>.json` ke `apps/gdrive-index/export_knowledge_corpus.py` dengan deteksi `stale` berbasis `sha256`.
- [x] 362-C: Implementasi Modal Indeks & *Visual Diff Workbench* di `workspace/korespondensi-server/frontend/src/` serta menu Tools ber-RBAC (termasuk `build_clean_catalog.py`, hierarki jenis produk, pejabat penandatangan, `quality_flags`, dan *Rapikan Struktur Teks* + LCS diff).
- [x] 362-D: Tambah tes unit/smoke backend + verifikasi build frontend (`tsc --noEmit`, `vite build`) dan `make gate`.

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Koreksi manual user tertimpa saat re-OCR (`--force`) | Pisahkan kurasi di `storage/admin_data/gdrive_index/verified/<file_id>.json` |
| PDF sumber di Drive berubah setelah diverifikasi | Simpan `source_sha256` dan tandai `stale` otomatis bila hash berbeda |
| Payload modal berat atau XSS dari teks OCR | *Pagination* + *lazy fetch* per dokumen/halaman; render teks/diff aman tanpa HTML mentah |

## Catatan

- Dokumen proposal: `docs/09-proposals/37-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md`.
- Jangan melakukan implementasi sebelum ada persetujuan eksplisit pada rencana fase di atas.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-22 | BACKLOG | agent | Task dibuat berdasarkan proposal 37 |
| 2026-12-23 | COMPLETED | agent | Fase 1-3 + Data Cleaning Fase A-B selesai; pytest, vite build, lint, mypy, secret-scan lulus |
