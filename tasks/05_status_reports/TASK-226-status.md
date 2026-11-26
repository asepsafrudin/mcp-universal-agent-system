# TASK-226 Status

**Task:** [TASK-226: Rekonsiliasi Matriks–Catatan Permasalahan (Anti-Double-Counting) UU 23/2014](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Pilot G diterapkan dan seluruh artefak turunan diregenerasi. Total record tetap **787**;
record aktif **784**; **3** catatan `DIGABUNG`. Tidak ada teks yang hilang.

## Progress Checklist
- [x] Fase 0 — Audit pairing 787 record & katalog keputusan (read-only)
- [x] Fase 1 — Skema/linter + merge script + perbaikan atomizer (dry-run)
- [x] Fase 2 — Apply pilot G ke master/JSONL
- [x] Fase 3 — Regenerasi Markdown/HTML/publikasi/arsip/manifest
- [x] Fase 4 — Laporan, dokumentasi, papan task, gate repo

## Keputusan Gate 0 (D1–D6)

| Kode | Keputusan | Status |
| :--- | :--- | :--- |
| D1 | Audit 787/787 + apply pilot G; kandidat lain diparkir | **DISETUJUI** |
| D2 | Catatan → `pokok_masalah`; record catatan `DIGABUNG` + `digabung_ke`; total 787, aktif 784 | **DISETUJUI** |
| D3 | Field `status_record`, `digabung_ke`, `pokok_masalah_sumber`, `catatan_butir` | **DISETUJUI** |
| D4 | Perbaiki atomizer + merge stage deterministik di compiler | **DISETUJUI** |
| D5 | Re-baseline Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka | **DISETUJUI** |
| D6 | Token `SETUJU TASK-226 <token>` | **DITERIMA LITERAL**; SHA256 `c00b6a8ce066ec42924be2157bd691ac916f3179d6551c65f84965ef1b2ff65c` |

Keputusan tambahan saat Gate 1:

- Huruf G: **21 baris / 9 warning** (3 catatan `DIGABUNG` tidak dirender), menggantikan gate 24/9 yang tidak konsisten dengan D2.
- Entity guard ANRI 03: **diparkir** ke task terpisah; bukan akibat pilot G.

## Hasil Fase 0 (read-only)

- Hash master/JSONL/Markdown/HTML arsip/HTML publik **cocok** dengan baseline; snapshot stale 35 record.
- **787/787** record berdisposisi tertutup; **0 AMBIGUOUS**.
- Disposisi: **694** `KEEP_MATRIX`, **85** `KEEP_NOTE`, **3** `MERGE_INTO_MATRIX`, **5** `FIX_FIELDS`.
- Pasangan pilot G terverifikasi: `08-160→08-067`, `08-161→08-068`, `08-162→08-069`; bukti baris sumber 342/343/345 dan 351/352/353 (Halaman 79).
- Struktur sumber 08: **8** matriks+catatan, **4** matriks saja, **8** catatan saja, **10** catatan hilang/tergabung, **2** tanpa usulan.
- Temuan diparkir: 9 grup duplikat teks kuat (8 pasangan `05↔06` Kalbar + `KL-24-007/008`), 3 kandidat pasangan sub mirip, 3 fragmen catatan, 5 `FIX_FIELDS`.
- Artefak: `storage/reports/task-226_pair_inventory.json` / `.md`.

## Hasil Fase 1–2 (apply pilot G)

- Skema + mirror diperbarui; linter menegakkan provenance per-record + lintas-record.
- `scripts/merge_matriks_catatan.py`: dry-run default, token gate, backup, idempoten.
- Atomizer `build_narrative_record()` tidak lagi mengisi `bunyi_rekomendasi_saran`/`usulan_norma_baru`.
- Compiler mendukung `--merge-catatan`; generator menyaring `DIGABUNG`.
- Apply: **6 record / 18 field**; **787 total / 784 aktif / 3 DIGABUNG**; **0 teks hilang**; hash teks terlindungi tetap.
- Idempotensi: dry-run kedua **0 record / 0 field**.

## Hasil Fase 3 (render & publikasi)

| Artefak | Sebelum | Sesudah |
| :--- | :--- | :--- |
| Master JSON | `9dcf195c…b66e1f8` | `ec829463…24da4065` |
| Master JSONL | `15615a6a…bb49bf` | `43f40cbd…59c0b89` |
| Markdown | `feaddcae…adddd4` | `f347347f…c07683` |
| HTML storage/publik/arsip | `43544cef…bfae02` | `d3cf8706…e608e` |
| Bytes HTML | 1.411.103 | 1.406.854 |

- Huruf G: **21 baris / 9 warning**; 3 baris matriks G memuat teks catatan; `08-160/161/162` tidak tampil sebagai baris usulan.
- Total butir aktif dan ID unik HTML: **784**.
- `public/assets` = arsip = `storage/reports`; `public/manifest.json` sha/bytes diperbarui.
- PII scan: **0 email, 0 telepon, 0 NIK**.

## Rekonsiliasi angka turunan

- `INDEX.md`: 787 total / **784 aktif / 3 DIGABUNG**; target 444/271/69.
- `manifests/dokumen_sumber.json`: 787 total / **784 aktif / 3 DIGABUNG**; lampiran 274 total / 271 aktif.
- `README.md`: status dan tabel per-artefak diselaraskan ke 787/274.
- `public/manifest.json`: **784 butir aktif (787 total, 3 DIGABUNG)**.
- Snapshot `inputs/master` disegarkan; hash sama dengan master kanonik (`ec829463…` / `43f40cbd…`).

## Gate repo

| Pemeriksaan | Hasil |
| :--- | :--- |
| Test regresi TASK-226 | **8 passed** |
| `make tasks-check` | **3 passed** |
| `make lint` | **All checks passed** |
| Linter skema 787 | **LOLOS** |
| Entity guard penuh | 1 temuan pre-existing ANRI saat TASK-226 — **ditutup TASK-227** (0 temuan) |

## Artefak

- `storage/reports/task-226_pair_inventory.{json,md}`
- `storage/reports/task-226_merge_dryrun.json`
- `storage/reports/task-226_merge_manifest.json`
- `storage/reports/task-226_audit_report.md`
- `storage/backups/task-226-master-20261019-085721/`
- `workspace/evaluasi-uu23-2014/docs/sesi-226-hasil.md`

## Next Steps

1. Tindak lanjut kandidat duplikat di luar G (9 grup) bila owner menghendaki.
2. Perbaiki fragmen `08-171/172/177` dan 5 record `FIX_FIELDS`.
3. Entity guard ANRI 03: **diselesaikan TASK-227** (linter penuh 0 temuan).
4. Fragmen section P/M/BB (`08-170..177`): **TASK-228/229**; **TASK-231** menambah `08-179` dan mereklasifikasi `08-115..120`; total kini **788** (776 aktif, 4 DIGABUNG, 8 FRAGMEN).

## Blockers

Tidak ada. Task selesai; kandidat di luar pilot G tetap diparkir sesuai D1.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
