# TASK-260: Perbaikan Klasifikator Bagian I (Label, Instruksi, Restatement)

**Dibuat:** 2026-10-21
**Status:** DONE — klasifikator diperbaiki, **diterapkan**: 3 baris → K2, 41 label dibersihkan.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Klasifikasi Redline
**Terkait:** TASK-256 (pemilik skrip), TASK-259 (audit 32 HITL)

---

## 1. Masalah

Audit TASK-259 menemukan tiga akar kesalahan klasifikasi otomatis:

1. **Label tebal mematikan cue berjangkar.** Teks diawali `**Judul:**`, sehingga
   `^perlu`/`^perlunya` tidak pernah cocok → jatuh ke `ambigu`.
2. **Rujukan pasal dianggap norma.** `PASAL`/`AYAT` saja membuat baris `normatif`
   (mis. `13-025` hanya karena menyebut "Pasal 225 dan 226").
3. **Instruksi draf tidak dibedakan dari teks draf**, dan tidak ada cek pengulangan
   norma eksisting (`04-012` lolos ke Bagian I padahal parafrase Pasal 250 ayat (1)).

## 2. Perubahan `clean_bagian_i.py`

| Aspek | Sebelum | Sesudah |
| :--- | :--- | :--- |
| Label judul | dihitung sebagai isi | `strip_label()` melepas `Judul:` (≤ 10 kata, bukan "Pasal/Ayat") sebelum cek cue |
| Rujukan pasal | `PASAL`/`AYAT` → `normatif` | rujukan tidak lagi menandai norma; hanya `DRAFT`/`NORM` |
| Instruksi | masuk `normatif`/`ambigu` | kategori `instruksi` (`tambahkan/menambahkan/penambahan/mengubah/…`) |
| Instruksi berisi teks | tidak dikenali | `TEKS_DALAM_INSTRUKSI` (kutip, `(n)`, "menjadi:", "adalah", daftar `a.`) → tetap `normatif` |
| Restatement | tidak ada | `restatement_score()` vs `uu23_2014_naskah_asli.json` → `restatement-kandidat` |
| Kutip + butir baru | ditandai restatement (false positive `KL-35-009`) | `JUDUL_KONTEN` menjaga klausa `… meliputi:`; `has_new_list_item()` membatalkan label restatement bila ada butir baru |
| Mode jalan | selalu menulis | **DRY-RUN default**, `--apply` untuk menulis + backup |

**Koreksi owner (2026-10-21):** mengutip naskah asli lalu menambah butir baru adalah
**metode redline yang sah** (`KL-35-009` menambah huruf g "kependudukan dan pembangunan
keluarga"). Baris seperti itu harus tetap di Bagian I dan tidak boleh ditandai restatement.

Ambang restatement: Jaccard ≥ 0,35 **dan** containment ≥ 0,70. Kategori ini hanya
sinyal telaah manusia — **tidak pernah** dipindah otomatis oleh `main()`.

## 3. Tes regresi (14 kasus, `tests/test_clean_bagian_i.py`)

| Kasus | Harapan |
| :--- | :--- |
| `**Komitmen Pengawasan Berkelanjutan:** Perlunya …` | `rekomendasi` (dulu `ambigu`) |
| "Pengaturan yang lebih komprehensif … (Pasal 225 dan 226)" | bukan `normatif` (dulu `normatif`) |
| "Tambahkan ayat yang memuat keharusan …" | `instruksi` |
| "Menambahkan klausul karakteristik wilayah: …" | `instruksi` |
| "Mengubah ayat (2) … menjadi: (2) …" | `normatif` |
| "Menambahkan Pasal 13A (Baru): (1) …" | `normatif` |
| "Menambahkan Penjelasan Pasal 10: …" | `normatif` |
| "Tambahkan angka 51 … Angka (51) X adalah …" | `normatif` |
| "Keanggotaan Forkopimda … terdiri atas …" | `ambigu` (tetap HITL) |
| `04-012` vs Pasal 250 | `restatement-kandidat` |
| Amandemen Forkopimda vs Pasal 26 | bukan `restatement-kandidat` |
| `KL-35-009` (kutip + butir g baru) | bukan `restatement-kandidat`; tetap `normatif` |
| `… meliputi: a. … b. …` | kepala tidak dilepas |
| `Pasal 240: …` | label tidak dilepas |
| `Pasal 11-14 …` | label dipertahankan (penjaga angka) |

Hasil: **48 passed** (33 lama + 15 baru), ruff bersih.

## 4. Penerapan (2026-10-21)

Dry-run disetujui owner, lalu diterapkan:

| Aksi | Jumlah | Dampak |
| :--- | ---: | :--- |
| Pindah ke K2 | 3 | `06-083`, `06-084`, `08-050` (ledger task-259: 4 → 7 baris) |
| Bersihkan label (`teks_bersih`) | 41 | label pembuka Bagian I dibuang |
| Ditolak penjaga angka | 2 | `02-004` (`Pasal 11-14 …`), `02-025` (`Pasal 261 …`) — label dipertahankan |

Hasil: **I 94 · II 224 · K1 75 · K2 185 · K3 99 · K4 101 = 778**.
K2 header: 156 batang tubuh (109 pasal · 47 BAB) · 29 Lampiran.

**Temuan saat audit hasil cleanup:** pola label `Pasal N ` dapat memotong rentang
(`"Pasal 11-14 …"` → `"14 …"`). `clean_label()` kini menolak hasil yang dimulai angka
(`^\d+\s`) dan ada tes regresinya.

### 4.1 Dry-run sebelum penerapan (97 baris Bagian I)

| Keluaran | Jumlah |
| :--- | ---: |
| → K2 (`rekomendasi`/`instruksi`/`deskriptif`) | 3 |
| Usul pembersihan label (`teks_bersih`) | 43 → 41 setelah penjaga angka |
| `restatement-kandidat` | 0 |
| `ambigu` (tetap HITL) | 16 |

Tiga kandidat K2: `06-083` (rekomendasi), `06-084` (instruksi), `08-050` (instruksi).
Tidak ada kandidat restatement setelah koreksi `KL-35-009` (kutip + butir baru = redline sah).

**Enam baris draft normatif yang dipertahankan tidak tersentuh** oleh klasifikasi baru
(`08-007`, `08-015`, `10-001`, `KL-05-001`, `KL-05-002`, `KL-05-003`).

### 4.2 Review owner batch 1 (2026-10-22)

Sembilan baris `ambigu` pertama direview manual (laporan:
`storage/reports/task-260-review-owner-batch1.md`).

- **Pindah K2:** `08-007`, `08-030` (narasi usulan, bukan teks norma).
- **Pertahankan I:** `01-005`, `01-008`, `08-015`, `08-061`, `08-063`.
- **Menunggu perbaikan UI:** `08-024` (kutipan dipadatkan → perlu tombol ekspand),
  `08-026` (rujukan "Sesuai usulan pada BAB I diatas" → perlu tautan internal).

Hasil: **I 92 · II 224 · K1 75 · K2 187 · K3 99 · K4 101 = 778**;
ledger task-256: 5 `PERTAHANKAN_I` · 33 `PINDAH_K2` · 1 `PINDAH_K4`; task-259: 8 baris.

### 4.3 Review owner batch 2 (2026-10-22)

Laporan: `storage/reports/task-260-review-owner-batch2.md`.

- **Pindah K2:** `13-005`, `13-009`, `13-012` (komentar atas substansi), `02-004` (narasi).
- **Pertahankan I:** `KL-10-003` (kutip + penambahan), `KL-05-001/002/003`.
- **Menunggu:** `02-025` (butuh kutipan naskah asli utuh).
- **Perbaikan data:** `teks_bersih` terpotong pada `02-004` (`"14 Tambahan…"`) dan
  `02-025` (`"261 Penambahan…"`) dikembalikan ke `null`; pemindaian `^\d+\s` = 2 baris.

Hasil: **I 88 · II 224 · K1 75 · K2 191 · K3 99 · K4 101 = 778**; task-259: 12 baris.

### 4.4 Review owner batch 3 (2026-10-22)

Laporan: `storage/reports/task-260-review-owner-batch3.md`.

- **Pindah K2:** `08-024` (narasi saran pendek) dan `02-025` (saran kolektif lintas pasal).
- **Pertahankan I:** `08-026` — dinilai **berupa norma yang belum sempurna** (merujuk usulan
  sebelumnya), bukan narasi lepas. Tautan rujukannya tetap berfungsi dan menyorot tujuan
  (TASK-261).

Hasil: **I 86 · II 224 · K1 75 · K2 193 · K3 99 · K4 101 = 778**; task-259: 14 baris.

## 5. Batasan yang masih diketahui

- Token deontik tunggal seperti `wajib` tetap menghasilkan `normatif`, meski kalimatnya
  imbauan (kasus `13-021`). Ini sengaja dibiarkan konservatif: baris seperti ini berakhir
  `normatif`/`ambigu`, tidak dipindah otomatis.
- Restatement memakai kemiripan token, bukan semantik. Pada data saat ini tidak ada
  kandidat tersisa; bila muncul, tetap harus ditelaah manusia.
- Pola "kutip naskah asli + butir baru" dikecualikan lewat `has_new_list_item()`. Bila
  penambahan dilakukan di luar daftar berhuruf (mis. menyisipkan frasa ke ayat), sinyal
  restatement masih bisa muncul dan perlu telaah manual.

## 6. Acceptance Criteria

- [x] Label judul dilepas sebelum cek cue.
- [x] Rujukan pasal tidak lagi menandai norma.
- [x] Kategori `instruksi` dan `restatement-kandidat` tersedia.
- [x] Kutip naskah asli + butir baru tidak ditandai restatement (`KL-35-009`).
- [x] `main()` DRY-RUN default + `--apply` dengan backup.
- [x] 14 tes regresi; 47 passed; ruff bersih.
- [x] Audit ulang dijalankan sebagai dry-run; data tidak berubah.

## 7. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/clean_bagian_i.py`
- Tes: `workspace/evaluasi-uu23-2014/tests/test_clean_bagian_i.py`
- Baseline: `storage/reports/uu23_2014_naskah_asli.json`
- Laporan gate: `storage/reports/task-260-gate-klasifikator.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | DONE | agent | 4 perbaikan + 12 tes; 45 passed; dry-run 97 baris: 3 kandidat K2, 1 restatement, 42 usul label, 18 ambigu |
| 2026-10-21 | DONE | agent | Koreksi owner: kutip naskah asli + butir baru = redline sah. `JUDUL_KONTEN` + `has_new_list_item()`; 14 tes; 47 passed; restatement-kandidat 0; 3 kandidat K2 tetap |
| 2026-10-21 | DONE | agent | Terapkan: 3 baris → K2; 41 label dibersihkan; penjaga angka menolak 2; I 94 · K2 185 · 778; 48 tes; terbit |
| 2026-10-22 | DONE | agent | Review owner batch 1: `08-007`, `08-030` → K2; 5 dipertahankan; 2 menunggu perbaikan UI; I 92 · K2 187 · 778; tes 48 |
| 2026-10-22 | DONE | agent | Review owner batch 2: `13-005`/`13-009`/`13-012`/`02-004` → K2; `KL-10-003`+`KL-05-*` tetap I; perbaiki 2 `teks_bersih`; I 88 · K2 191 · 778 |
| 2026-10-22 | DONE | agent | Review owner batch 3: `08-024`, `02-025` → K2; `08-026` tetap I (norma belum sempurna); I 86 · K2 193 · 778; tes 50 |
