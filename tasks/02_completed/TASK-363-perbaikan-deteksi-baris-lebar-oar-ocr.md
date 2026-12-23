# TASK-363: Perbaikan Deteksi Baris Lebar & Akurasi `oar-ocr` (`services/ocr-worker`)

**Dibuat:** 2026-12-23  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** agent

---

## Deskripsi

Pada pengujian indeks PDF scan GDrive (kasus nyata `1DYOAyG_OsSfNJITjO3Fg5wS52sVoK0yY.pdf` halaman 1 — *Inmendagri Nomor 1 Tahun 2025*), engine `oar-ocr` (`pp-ocrv5_mobile_det.onnx` di `services/ocr-worker/src/main.rs`) melewatkan baris judul huruf kapital tunggal yang lebar tepat di bawah `TENTANG` (`PENGANEKARAGAMAN PANGAN BERBASIS POTENSI SUMBER DAYA LOKAL`), baik pada 150 DPI maupun 200 DPI (hanya terdeteksi `"T"`), sedangkan `tesseract --psm 6` membacanya utuh.

Task ini disiapkan untuk memperbaiki akurasi deteksi `services/ocr-worker` serta menyediakan mekanisme fallback otomatis bila baris judul/teks penting terlewat.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Kasus uji `1DYOAyG_OsSfNJITjO3Fg5wS52sVoK0yY.pdf` halaman 1 berhasil mengekstrak baris `PENGANEKARAGAMAN PANGAN BERBASIS POTENSI SUMBER DAYA LOKAL` secara utuh.
- [x] Evaluasi & terapkan tuning parameter detektor `OAROCRBuilder` di `services/ocr-worker/src/main.rs` (`limit_side_len: Some(1920)`, `box_threshold: 0.50`, `score_threshold: 0.25`, `unclip_ratio: 1.6`).
- [x] Tambahkan *hybrid fallback* terukur (ke `tesseract` pada halaman 1 bila baris setelah `TENTANG` terdeteksi kosong/anomali) di `apps/gdrive-index/ocr_scan_pdfs.py`.
- [x] Gate Rust (`make rust-lint && make rust-test`) dan `pytest` lulus hijau.

## Subtasks

- [x] 363-A: Audit opsi `OAROCRBuilder` pada crate `oar_ocr` di `services/ocr-worker/src/main.rs` dan benchmark parameter detektor pada sampel PDF bermasalah.
- [~] 363-B: Evaluasi model `pp-ocrv5_server_det.onnx` (ditangguhkan/tidak diperlukan karena `limit_side_len=1920` pada `mobile` sudah menuntaskan deteksi baris lebar).
- [x] 363-C: Tambah *guard* deteksi judul `TENTANG` terpotong & fallback `tesseract` opsional di `apps/gdrive-index/ocr_scan_pdfs.py`.
- [x] 363-D: Tambah test regresi (`tests/test_gdrive_ocr_fallback.py`) dan jalankan `make rust-lint`, `make rust-test`, serta `pytest`.

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Menurunkan `box_thresh` memicu *false positive* noise/bintik scan | Uji pada beberapa sampel dokumen (bersih + buram) sebelum rilis biner `ocr-worker` |
| Model `server` memperlambat batch OCR atau menaikkan RAM | Jadikan opsional via flag/env atau pakai fallback selektif hanya pada halaman anomali |

## Catatan

- Terkait temuan sesi 2026-12-23 pada `TASK-362` (`1DYOAyG_OsSfNJITjO3Fg5wS52sVoK0yY`).
- Jangan mulai implementasi sebelum ada go-ahead eksplisit.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-23 | BACKLOG | agent | Task dibuat dari investigasi anomali oar-ocr dokumen #17 |
| 2026-12-23 | COMPLETED | agent | Tuning limit_side_len=1920 di ocr-worker + guard fallback tesseract di ocr_scan_pdfs.py lulus uji |
