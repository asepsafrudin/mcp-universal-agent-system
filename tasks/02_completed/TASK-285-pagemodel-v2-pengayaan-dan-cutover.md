# TASK-285: PageModel v2 — Pengayaan Visual, Peran Kutipan, dan Pengalihan Pembaca (Fase P0.2)

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L11)  
**Priority:** HIGH (pengayaan atribut fisik visual, klasifikasi peran kutipan, dan cut-over resmi pembaca terstruktur ke PageModel v2)  
**Assignee:** Antigravity (Gemini IDE Agent, sesi L11)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L11)  
**Terkait:** TASK-283 (PageModel v2 shadow mode), TASK-282 (kontrak identitas v2), TASK-281 (triage R1–R4), TASK-277 (L4 pointer)  
**Target artefak:**
- `scripts/build_structured_md.py` (cut-over pembaca ke PageModel v2)
- `scripts/pagemodel_v2.py` (pengayaan peran `kutipan` dan integrasi drawing)
- `storage/reports/identity-v2-match.{md,json}` (hasil pencocokan v1 ↔ v2 pasca-pengayaan)
- `storage/reports/structured.md` (laporan regenerasi pembaca terstruktur 17 dokumen)
- `workspace/paparan-uu23-2026/README.md` (dokumentasi seksi L11)
- `tasks/05_status_reports/TASK-285-status.md` (laporan status penyelesaian)
**Basis path:** `scripts/`, `storage/`, `tests/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Pada fase sebelumnya (TASK-283 / P0.1), PageModel v2 berhasil dibangun dalam *shadow mode* (17 dokumen, 311 halaman, 15.095 simpul) dan membuktikan kontrak identitas deterministik tanpa memicu pasangan palsu `NEW` + `MISSING`. Namun, terdapat tiga utang teknis yang menjadi lingkup utama Fase P0.2:
1. **Pengayaan Visual:** Atribut `vector_density` pada 838 figur belum terverifikasi secara penuh dari drawing PDF sumber.
2. **Peran Kutipan Struktural:** Blok kutipan belum terangkat perannya secara optimal (`role: "quote"` / `"kutipan"`), menyebabkan 382 butir `kutipan` v1 terjebak dalam residu perbedaan peran (`butir` v1 vs `narasi` v2).
3. **Pengalihan Konsumen Pembaca (*Cut-Over*):** Pembaca Markdown terstruktur (`build_structured_md.py`) masih bergantung pada pohon tata letak ad-hoc lama dan belum sepenuhnya berpijak di atas PageModel v2 sebagai sumber kebenaran tunggal.

---

## 2. Tujuan

1. **F0 — Recon & Audit Lingkungan:** Verifikasi ketersediaan berkas PDF untuk seluruh 17 dokumen dan buktikan keterbacaan vector drawings via `fitz` (PyMuPDF).
2. **F1 — Pengayaan Model & Peran Kutipan:** Lengkapi atribut `vector_density` pada 838 figur dan identifikasi peran kutipan dari data semantik kartu ke blok fisik PageModel v2.
3. **F2 — Cut-over Pembaca Structured MD:** Pastikan `build_structured_md.py` mengonsumsi PageModel v2 secara penuh untuk seluruh 311 halaman dengan kelolosan 100% pada gerbang unit verbatim dan multiset token.
4. **F3 — Pencocokan Ulang & Verifikasi:** Jalankan `match_pagemodel_v2.py --apply` dan buktikan kenaikan status `SAME` (dari 0 menjadi 77) dan `PROMOTED` (dari 34 menjadi 44) secara deterministik.
5. **F4 — Dokumentasi & Tata Kelola:** Daftarkan status penutupan di manifest tasks dan buktikan 0 mutasi kanonik.

---

## 3. Non-Tujuan (Dilarang di Task Ini)

- **TIDAK** memutasi data kanonik di `storage/{extracted,normalized,pointers,geometry,layout}`.
- **TIDAK** mengubah kontrak versi `ID_VERSION = node-v2.0.0` (tidak ada perubahan struktur partisi).
- **TIDAK** menjalankan OCR/Vision RunPod atau LLM eksternal.
- **TIDAK** mengimplementasikan resolver semantik recall/precision (dialokasikan ke P0.3).

---

## 4. Hasil & Bukti Eksekusi

### 4.1 Audit Visual & Model Tata Letak (F0–F1)
- **17 Dokumen PDF Terbuka Sempurna:** 17 dari 17 dokumen PDF sumber (asli maupun hasil konversi) berhasil dibuka dan dibaca drawings-nya.
- **838 Node Figur Diperkaya:** Seluruh 838 figur kini memuat atribut `vector_density` numerik yang terhitung dari kerapatan elemen drawing PDF.
- **379 Blok Kutipan Terklasifikasi:** Peran `role: "quote"` / `"kutipan"` tersemat pada 379 blok teks.

### 4.2 Cut-Over Pembaca Structured MD (F2)
- **Total Dokumen:** 17 dokumen (311 halaman).
- **Hasil Gate Verbatim:** **0 gate gagal** di seluruh 17 dokumen (100% unit teks dan sel tabel terwakili secara lossless).
- **Konflik Tertangani:** 28 dari 64 konflik geometri berhasil diresolusi secara rapi mengikuti alur baca PageModel v2.
- **Laporan:** Tersimpan di `storage/reports/structured.md`.

### 4.3 Pencocokan Identitas v1 ↔ v2 (F3)

| Status | Sebelum Pengayaan (P0.1) | Sesudah Pengayaan & Cut-over (P0.2) | Peningkatan |
| :--- | ---: | ---: | :--- |
| `SAME` | 0 | **77** | +77 butir cocok eksak |
| `PROMOTED` | 34 | **44** | +10 butir NO_REGION terpetakan |
| `MOVED` | 2 | **32** | +30 pergeseran teridentifikasi |
| `MOVED_PAGE` | 320 | **203** | -117 (berhasil diserap SAME/MOVED) |
| Pasangan Palsu `NEW`+`MISSING` | 0 | **0** | **Invarian LULUS** |

- **Determinisme Hash:** Dua kali eksekusi berturut-turut menghasilkan SHA256 identik:
  - `identity-v2-match.json`: `bb437367fe48939674483749b979f3024543c03353a3eb512ce57d2c9754dedf`
  - `identity-v2-match.md`: `6fd83452e5af06f1ee8f68400e5d4b9e7cef3580d1bb7dbcce18610ba590e347`

### 4.4 Integritas Kanonik & Suite Pengujian (F4)
- **Digest Kanonik 105 Berkas:** `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` (**100% IDENTIK, 0 MUTASI**).
- **Suite Pengujian Paparan:** `pytest tests -q` $\rightarrow$ **378 passed in 7.26s**.
- **Gerbang Akhir:** `verify_output.py` $\rightarrow$ `✅ Verifikasi lolos: 17 dokumen, manifest, INDEX, dan verdict konsisten`.

---

## 5. Definition of Done

- [x] Semua 838 figur memuat atribut `vector_density` yang valid.
- [x] Klasifikasi peran `kutipan` terintegrasi pada model pohon v2.
- [x] `build_structured_md.py` berhasil dialihkan ke PageModel v2 dengan 0 gate gagal pada 17 dokumen.
- [x] Pencocokan `SAME` naik menjadi 77 dan `PROMOTED` naik menjadi 44 tanpa memunculkan pasangan palsu.
- [x] Digest kanonik 105 berkas terbukti identik sebelum dan sesudah seluruh fase.
- [x] Seluruh 378 unit test lolos.
- [x] Manifest task tersinkronisasi via `scripts/sync_tasks_manifest.py`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-26 | IN_PROGRESS | Antigravity | Rencana eksekusi F0–F4 disetujui owner (sesi L11) |
| 2026-10-26 | COMPLETED | Antigravity | Pengayaan visual selesai, peran kutipan aktif, pembaca dialihkan ke PageModel v2, 378 tes hijau, 0 mutasi kanonik |
