# TASK-296: Penerapan Tab "✨ Sintesis Semantik" Human-First Sebagai Tab Utama di Seluruh Dokumen Korpus Diff Viewer (17 Dokumen / 314 Halaman)

**Dibuat:** 2026-10-28  
**Status:** BACKLOG (diparkir 2026-12-21)
**Priority:** HIGH  
**Assignee:** Antigravity Agent  
**Inisiatif:** Pipeline Paparan UU 23/2014 — Audit Visual & Sintesis Semantik Human-First  
**Terkait:** TASK-287 (Diff Viewer v2), TASK-290 (Epic Audit Visual), TASK-292 (Kartu L3), TASK-294 (PageModel v2)  
**Target artefak:**
- `scripts/build_page_diff_html.py` (Kanonik generator: fungsi `render_semantic_synthesis` terstruktur untuk seluruh 17 dokumen)
- `storage/diff/*.html` (17 dokumen HTML diff viewer dengan tab #1 `✨ Sintesis Semantik` default aktif)
- `tests/test_semantic_tab_integrity.py` (Unit/integration test memastikan tab 0 selalu `semantic` pada seluruh halaman)
**Basis path:** relatif ke `workspace/paparan-uu23-2026/`.

---

## 1. Latar Belakang & Tujuan

Pada implementasi pilot `pengantar-diskusi-uu-23.html` (6 halaman), pengguna sangat mengapresiasi keberadaan **Tab "✨ Sintesis Semantik"** di kolom pertama sebagai default view aktif (`aria-selected="true"`). Format terstruktur ini memungkinkan manusia membaca inti gagasan hukum, pokok pikiran pasal/regulasi, dan intisari kebijakan secara cepat dan nyaman tanpa harus terbebani oleh pecahan teks mentah OCR/L0.

Tujuan dari TASK-296 adalah memperluas arsitektur human-first ini ke **seluruh 17 dokumen (total 314 halaman PNG/diff)** di korpus paparan evaluasi UU 23/2014, sehingga setiap dokumen memiliki tampilan semantik berkualitas tinggi di tab pertama, dengan fallback cerdas berbasis Kartu L3 dan PageModel v2 untuk halaman yang belum memiliki naskah tematik khusus.

---

## 2. Inventaris Dokumen Korpus (17 Dokumen / 314 Halaman)

| No | Slug Dokumen | Jml Hal | Kategori / Tema Utama |
|---|---|---|---|
| 1 | `pengantar-diskusi-uu-23` | 6 | **Pilot Selesai (100%)** — Urgensi Revisi, Kronologi 81 Thn, 4 UU Sektor, Prolegnas 2026 |
| 2 | `0583-surat-ke-uke-i-lingkup-kemendagri-dan-bnpp-terkait-rekomendasi-ar` | 2 | Surat Permintaan Masukan & Tim Penyusun Rekomendasi UU Pemda |
| 3 | `20260714sdp-iipg-sinkronisasi-kemendagri-2026` | 9 | Sinkronisasi Perencanaan Pembangunan & Tata Kelola Daerah |
| 4 | `bahan-dir-perencanaan-rakor-revisi-uu-no-23-tahun-2014-tentang-pemda-2` | 14 | Evaluasi Urusan Perencanaan, Penataan Daerah & Keuangan |
| 5 | `bahan-polkam-paparan-rakor-masukan-uu-pemda-29-april-2026` | 22 | Aspek Polhukam, Ketentraman Ketertiban Umum, Binwas Otsus |
| 6 | `bahan-sekretaris-29-april-2026` | 22 | Tata Kelola Perangkat Daerah, Kelembagaan Sekretariat & Regulasi |
| 7 | `diskusi-kemendagri-9-maret-2026` | 12 | Harmonisasi Putusan MK, Isu Konflik Kewenangan Pusat-Daerah |
| 8 | `evaluasi-uu-23-tahun-2014` | 10 | Matriks Evaluasi Implementasi 10 Tahun UU Pemda |
| 9 | `fgd-revisi-uu-23-2014-copy` | 51 | Bahan Komprehensif FGD Revisi UU 23/2014 Lintas Sektor |
| 10 | `materi-fitra-fgd-dagri-uu-23-tahun-2014` | 12 | Perspektif Transparansi Anggaran & Desentralisasi Fiskal (FITRA) |
| 11 | `menyoal-otonomindaerah-setelah-13-tahun-uu-pemda` | 10 | Kajian Kritis Otonomi Daerah, Kemandirian Fiskal & DOB |
| 12 | `paparan-rakor-uu-pemda-2026` | 22 | Bahan Rakor Utama Penyelenggaraan Pemda 2026 |
| 13 | `rekomendasi-penataan-desentralisasi-dan-kewenangan` | 33 | Matriks Rekomendasi Urusan Konkuren & Pembagian Kewenangan |
| 14 | `revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014` | 46 | Strategi SDM Aparatur Daerah, Pengawasan & Kapasitas Pemda |
| 15 | `revisi-strategi-penguatan-urusan-keuangan-dan-binwas-pemda` | 17 | Penguatan Keuangan Daerah, Pengawasan APBD & Sinergi K/L |
| 16 | `share-bahan-paparan-pkdtkd-rekomendasi-revisi-uu-23-tahun-2014` | 11 | Rekomendasi Kebijakan Hubungan Keuangan Pusat dan Daerah |
| 17 | `share-bappenas-paparan-rekomendasi-urusan-dan-kebijakan-fiskal-revisi` | 12 | Urusan dan Kebijakan Fiskal Perspektif Perencanaan Nasional (Bappenas) |

---

## 3. Rencana Kerja Bertahap (Chunking Sesuai Protokol)

Untuk mencegah resiko kegagalan atau token exhaustion, eksekusi dibagi menjadi 4 Fase Terukur:

### 🔹 Fase 1: Standardisasi Fallback Universal & Fondasi Generator Kanonik
- [ ] Subtask 296-1A: Tingkatkan engine `render_semantic_synthesis()` di `scripts/build_page_diff_html.py` agar secara dinamis mengekstraksi:
  - Judul representatif (dari kartu L3, judul PageModel v2, atau heading L0).
  - Gagasan Pokok / Inti Pesan dengan desain kartu callout elegan.
  - Poin-poin tematik, tabel data penting, dan kutipan normatif verbatim berbobot.
- [ ] Subtask 296-1B: Pastikan tab 0 selalu aktif (`aria-selected="true"`) dan pane pertama selalu tidak hidden untuk semua dokumen saat di-render ulang.
- [ ] Subtask 296-1C: Tulis unit test `tests/test_semantic_tab_integrity.py` untuk memvalidasi keberadaan tab semantik pada seluruh generator.

### 🔹 Fase 2: Eksekusi Batch Dokumen Ringkas (Dokumen #2 s.d. #8 — Total 89 Halaman)
- [ ] Subtask 296-2A: Render & verifikasi `0583-surat-ke-uke-i-lingkup-kemendagri...` (2 hal) & `20260714sdp-iipg...` (9 hal).
- [ ] Subtask 296-2B: Render & verifikasi `bahan-dir-perencanaan...` (14 hal) & `diskusi-kemendagri-9-maret-2026` (12 hal).
- [ ] Subtask 296-2C: Render & verifikasi `evaluasi-uu-23-tahun-2014` (10 hal), `bahan-polkam...` (22 hal), & `bahan-sekretaris...` (22 hal).
- [ ] Subtask 296-2D: Verifikasi faktual DOM/BeautifulSoup untuk Batch 1 (89 halaman lolos 100%).

### 🔹 Fase 3: Eksekusi Batch Dokumen Sedang (Dokumen #10, #11, #12, #15, #16, #17 — Total 89 Halaman)
- [ ] Subtask 296-3A: Render & verifikasi `materi-fitra...` (12 hal) & `menyoal-otonomindaerah...` (10 hal).
- [ ] Subtask 296-3B: Render & verifikasi `paparan-rakor-uu-pemda-2026` (22 hal) & `revisi-strategi-penguatan-urusan...` (17 hal).
- [ ] Subtask 296-3C: Render & verifikasi `share-bahan-paparan-pkdtkd...` (11 hal) & `share-bappenas-paparan...` (12 hal).
- [ ] Subtask 296-3D: Verifikasi faktual DOM/BeautifulSoup untuk Batch 2 (89 halaman lolos 100%).

### 🔹 Fase 4: Eksekusi Batch Dokumen Besar (Dokumen #9, #13, #14 — Total 130 Halaman) & Final Gate
- [ ] Subtask 296-4A: Render & verifikasi `fgd-revisi-uu-23-2014-copy` (51 hal).
- [ ] Subtask 296-4B: Render & verifikasi `rekomendasi-penataan-desentralisasi-dan-kewenangan` (33 hal).
- [ ] Subtask 296-4C: Render & verifikasi `revisi-peningkatan-kapasitas-pemda...` (46 hal).
- [ ] Subtask 296-4D: Regenerasi `index.html` dan jalankan suite audit regresi / gate lengkap (`audit_regression.py` & pytest).
- [ ] Subtask 296-4E: Laporan walkthrough final dan pemutakhiran `tasks_manifest.json`.

---

## 4. Kriteria Selesai (Acceptance Criteria)

1. Seluruh 17 dokumen HTML di `storage/diff/` memiliki tab pertama `✨ Sintesis Semantik` dengan status `aria-selected="true"`.
2. Tidak ada halaman yang menyajikan tampilan kosong pada tab pertama.
3. Generator kanonik `scripts/build_page_diff_html.py` menghasilkan tab semantik ini secara deterministik tanpa perlu injeksi manual ad-hoc.
4. Integritas data L0, L4, dan PageModel v2 tetap 100% terjaga dan dapat diakses di tab-tab berikutnya.
5. Seluruh tes di `tests/test_semantic_tab_integrity.py` lolos hijau.
