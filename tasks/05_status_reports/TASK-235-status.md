# TASK-235 Status

**Task:** [TASK-235: Normalisasi 16 Residual Baseline Relasional UU 23/2014](../04_backlog/TASK-235-normalisasi-residual-baseline-relasional-uu23.md)  
**Last Updated:** 2026-10-20  
**Updated By:** Command Code Agent  

---

## Current Status: IN PROGRESS — GATE 0 REACHED (Menunggu Persetujuan Owner)

Fase 0 (Read-Only Verification, 16 Residual Atoms Manifest, & Disposisi) telah selesai 100%. Tidak ada mutasi DB maupun modifikasi berkas JSON kanonik yang dilakukan.

---

## Progress Checklist
- [x] **Fase 0 — Reproduksi 16 atom + manifest per-record + formula konsistensi + D1–D5** (SELESAI)
  - [x] 16 atom residual terverifikasi langsung dari PostgreSQL port 5433 dan JSON kanonik `matriks_komparasi_lampiran_uu23.json`.
  - [x] Manifest per-record disusun dengan pemetaan field lama -> baru dan disposisi spesifik.
  - [x] Formula konsistensi `kosong = (teks_umum == '' AND n_butir == 0)` ditetapkan.
- [ ] **Fase 1 — Loader residual dry-run + backup + uji jalur negatif** (Menunggu Gate 0)
- [ ] **Fase 2 — Apply + rekonsiliasi 16 atom + idempotensi** (Menunggu Gate 1)
- [ ] **Fase 3 — Hapus whitelist + test `kosong` 492 atom + dokumentasi** (Menunggu Gate 2)

---

## Manifest 16 Atom Residual (Fase 0)

| No | ID | Atom Key | Kategori | Field Target | Nilai Lama (DB) | Nilai Baru (Rencana) | Disposisi |
|---|---|---|---|---|---|---|---|
| 1 | 427 | `BB/sub_1/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 5 butir) |
| 2 | 437 | `BB/sub_4/daerah_provinsi` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 2 butir) |
| 3 | 71 | `D/sub_3/daerah_provinsi` | CONTENT_RESIDUAL, PLACEHOLDER_DASH | `JSON teks_umum` | `'---'` | `''` | NORMALISASI JSON: ganti `'---'` -> `''` (D1=A) |
| 4 | 70 | `D/sub_3/pemerintah_pusat` | CONTENT_RESIDUAL, PLACEHOLDER_DASH | `JSON teks_umum` | `'---'` | `''` | NORMALISASI JSON: ganti `'---'` -> `''` (D1=A) |
| 5 | 75 | `D/sub_4/daerah_kabupaten_kota` | CONTENT_RESIDUAL, PRESENCE_MISMATCH, STALE_KOSONG_FALSE | `teks_umum` | `''` | `Penyelenggaraan PSU perumahan.` | UPDATE `teks_umum` (sesuai JSON kanonik) |
| 6 | 74 | `D/sub_4/daerah_provinsi` | CONTENT_RESIDUAL, PRESENCE_MISMATCH, STALE_KOSONG_FALSE | `teks_umum` | `''` | `Penyelenggaraan PSU permukiman.` | UPDATE `teks_umum` (sesuai JSON kanonik) |
| 7 | 73 | `D/sub_4/pemerintah_pusat` | COLUMN_SPLIT, CONTENT_RESIDUAL | `teks_umum` | 3 kalimat tertumpuk | `Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.` | UPDATE `teks_umum` (kalimat 1 saja) |
| 8 | 492 | `FF/sub_3/daerah_kabupaten_kota` | ORDER_ONLY, ORDER_ONLY_NOOP | `-` | urutan beda | tetap | NO_OP: multiset 9 butir identik |
| 9 | 211 | `L/sub_1/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 4 butir) |
| 10 | 214 | `L/sub_2/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 2 butir) |
| 11 | 243 | `O/sub_1/daerah_kabupaten_kota` | ORDER_ONLY, ORDER_ONLY_NOOP | `-` | urutan beda | tetap | NO_OP: multiset 10 butir identik |
| 12 | 289 | `R/sub_2/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 3 butir) |
| 13 | 322 | `U/sub_2/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 1 butir) |
| 14 | 378 | `Y/sub_2/daerah_kabupaten_kota` | ORDER_ONLY, ORDER_ONLY_NOOP | `-` | urutan beda | tetap | NO_OP: multiset 6 butir identik |
| 15 | 385 | `Y/sub_5/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 3 butir) |
| 16 | 391 | `Y/sub_7/pemerintah_pusat` | PRESENCE_MISMATCH, STALE_KOSONG_TRUE | `kosong` | True | False | UPDATE `kosong = False` (memiliki 3 butir) |

---

## Paket Keputusan Gate 0 (D1–D5)

- **D1 (Placeholder Dash D/3 — ID 70 & 71):**
  - **Rekomendasi:** **Opsi A (Normalisasi JSON `"---"` -> `""`)**. Nilai `"---"` adalah artifak OCR/tabel yang secara semantik bermakna tidak ada kewenangan (kosong). Di DB nilainya sudah tepat `teks_umum = ""` dan `kosong = True`. Menormalkan JSON ke `""` menyelesaikan inkonsistensi representasi secara tuntas dan kanonik.
- **D2 (D/4 Pemisahan Teks Kolom — ID 73, 74, 75):**
  - **Rekomendasi:** **Opsi A (Pisahkan DB per tingkat sesuai JSON)**. Di DB saat ini, ketiga kalimat tertumpuk di baris pusat (ID 73). Pisahkan: ID 73 = kalimat 1, ID 74 = kalimat 2 ("Penyelenggaraan PSU permukiman."), ID 75 = kalimat 3 ("Penyelenggaraan PSU perumahan."). Ketiganya `kosong = False`.
- **D3 (Flag Kosong — 8 Atom STALE_KOSONG_TRUE):**
  - **Rekomendasi:** **Opsi A (Hitung ulang formula untuk seluruh atom, tulis pembaruan pada atom yang mismatch)**. Terapkan `kosong = False` untuk 8 atom (ID 211, 214, 289, 322, 385, 391, 427, 437) yang memiliki butir riil di DB.
- **D4 (Order-only Butir O/Y/FF — ID 243, 378, 492):**
  - **Rekomendasi:** **Opsi A (NO_OP tanpa mutasi)**. Multiset butir antara JSON dan DB sudah identik 100%, perbedaan hanya pada nomor urut pengurutan query. Tes paritas akan disetel order-insensitive (multiset equality).
- **D5 (Format Konfirmasi Token Persetujuan):**
  - Format konfirmasi pemilik: `SETUJU TASK-235 <token_bebas>`

---

## Next Steps
Menunggu keputusan dan token konfirmasi pemilik sebelum melangkah ke pembuatan skrip loader Fase 1 (`scripts/sync_uu23_residual_baseline.py`).
