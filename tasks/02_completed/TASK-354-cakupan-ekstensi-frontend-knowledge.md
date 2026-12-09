# TASK-354: Cakupan Ekstensi Frontend (`.tsx`/`.jsx`) pada Knowledge Index

**Dibuat:** 2026-12-09
**Status:** SELESAI 2026-12-09 — `.tsx`/`.jsx` terindeks; sidik konfigurasi dipersempit; baseline 44.254 chunk
**Priority:** MEDIUM
**Assignee:** Cline IDE Agent
**Terkait:** TASK-352 (report v2 & manifest), TASK-353 (artefak build `.next`), `docs/04-operations/12-namespace-korpus-knowledge.md`

---

## 1. Latar

Audit TASK-353 menemukan bahwa `TEXT_EXTENSIONS` **belum** memuat `.tsx`/`.jsx`, sehingga
komponen frontend React (mayoritas UI SIP-DADES & ghs-keuangan) tidak pernah masuk index.
Perilaku itu dikunci tes agar tidak berubah diam-diam; task ini yang mengubahnya secara sadar.

## 2. Risiko yang wajib diselesaikan lebih dulu

`chunk_config_hash` versi TASK-352 ikut menghitung **daftar ekstensi**. Menambah ekstensi
tanpa perbaikan akan membuat seluruh baris `indexed_files` dianggap "konfigurasi berubah" →
**re-embed 42.776 chunk (±3,5 jam)** pada run berikutnya.

Perbaikan (Fase A):
- `chunk_config_hash` dipersempit ke **parameter chunking** (`versi`, `size`, `overlap`) —
  ekstensi hanya menentukan berkas mana yang dipindai, bukan cara memotong chunk.
- Kompatibilitas mundur: `_legacy_config_hash()` mengenali sidik format lama (`ext=`), dan
  `is_config_compatible()` memperlakukan `chunk_config_hash IS NULL` (baris pra-TASK-352)
  setara **hanya** untuk parameter default 1000/200 — diverifikasi via
  `git log -S 'DEFAULT_CHUNK_SIZE = 1000'` (satu commit, tidak pernah berubah).

## 3. Hasil terukur (9 Des 2026, 11:02–11:09 WIB)

Pre-scan read-only (berkas di disk vs manifest) sebelum eksekusi:

| Namespace | Berkas baru |
|---|---:|
| `ghs:keuangan:app` | 43 |
| `puu:sipdades:app` | 17 |
| `puu:dashtu:app` | 29 (belum dijalankan; menunggu nightly) |
| `puu:korespondensi:app` | 27 (belum dijalankan; menunggu nightly) |

Eksekusi `index_knowledge_corpora.py puu:sipdades:app ghs:keuangan:app`
(`run 20261209T110226-47357ff6`):

| Namespace | Dipindai | Diindeks | Dilewati | Chunk sebelum → sesudah | Δ | Gate |
|---|---:|---:|---:|---|---:|:--:|
| `puu:sipdades:app` | 130 | **17** | 113 | 1.762 → **1.993** | **+231** | PASS |
| `ghs:keuangan:app` | 288 | **43** | 245 | 3.557 → **4.804** | **+1.247** | PASS |

- Total DB: 42.776 → **44.254 chunk**; `tanpa embedding = 0`.
- Chunk `.tsx/.jsx`: **1.478 chunk dari 60 berkas** (sebelumnya 0).
- **Bukti anti-storm:** berkas lama dilewati dengan 0 chunk pada ±980–2.600 berkas/detik.
- **Bukti idempotensi** (`run 20261209T110954`): kedua korpus `indexed=0`, `chunk_delta=0`,
  `idempotency_check=pass`, gate PASS, <1 detik.

## 4. Definition of Done

- [x] `.tsx`/`.jsx` masuk `TEXT_EXTENSIONS` dan benar-benar terindeks (tes + bukti DB).
- [x] Tidak ada re-index massal: legacy & NULL sidik dilewati (tes + bukti laju pemindaian).
- [x] Report v2 memuat delta & `idempotency_check=pass` pada pass kedua.
- [x] Dokumentasi diperbarui (`docs/04-operations/12` §8.1, §8.5) + baseline baru 44.254.
- [x] `make gate` exit 0 (lihat laporan sesi).

## 5. Sisa & rekomendasi

- `.vue`, `.svelte`, `.astro` **belum** tercakup (dijaga tes); tambahkan bila ada korpus
  yang memakainya.
- `puu:dashtu:app` (29) dan `puu:korespondensi:app` (27) berisi `.tsx`/`.jsx` baru dan akan
  terserap pada job malam (`DEFAULT_CORPORA`), tanpa risiko re-index massal.
