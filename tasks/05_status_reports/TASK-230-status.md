# TASK-230 Status

**Task:** [TASK-230: Rekonstruksi Lintas-Halaman Baris Pengelolaan Hutan (08-094) & Baseline BB](../02_completed/TASK-230-rekonstruksi-pengelolaan-hutan-08-094-baseline-bb.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Truncation lintas halaman pada baris `Pengelolaan Hutan` telah diperbaiki di record, baseline,
dan markdown sumber. Render kini menampilkan Naskah Asli a–h dan Rumusan Usulan a–k penuh.

## Progress Checklist
- [x] Fase 0 — Verifikasi read-only (PDF Sulsel 93–96; UU 430–432)
- [x] Fase 1 — Script rekonstruksi dry-run
- [x] Fase 2 — Apply + verifikasi
- [x] Fase 3 — Regenerasi & publikasi
- [x] Fase 4 — Laporan & gate repo

## Perubahan

| Lapisan | Sebelum | Sesudah |
| :--- | :--- | :--- |
| `08-094.kewenangan_provinsi` | terpotong di “kesatuan pengelolaan” | a–k (1.586 char), termasuk KHDTK & inventarisasi potensi |
| `08-094.bunyi`/`usulan` | terpotong | teks lengkap (1.596 char) |
| Baseline BB | pusat a–f; provinsi a–c parsial | pusat a–g; provinsi a–h |
| Source markdown baris 578 | terpotong | full a–k |
| `naskah_asli_ref` | tidak ada | `BB/Pengelolaan Hutan` (memicu limit render 2.000) |
| Naskah Asli publik | terpotong 700 char | 1.301 char, a–h penuh |
| Rumusan Usulan publik | terpotong | 1.353 char, a–k penuh |

- Counts tetap **787 total / 776 aktif / 3 DIGABUNG / 8 FRAGMEN**; record lain **0** berubah.
- Teks lama (truncated) adalah prefiks teks baru; **0 teks hilang**.
- Entity guard **0**; linter skema 787 LOLOS; idempoten **0 field**.

## Render

- G tetap **21 baris/9 warning**; total **776**; PII **0**.
- HTML `storage/reports` = `public/assets` = arsip: `0e12cb12…5eac7c` (1.400.903 B).
- `public/manifest.json` v1.0.6; snapshot master & baseline disegarkan.

## Artefak

- `storage/reports/task-230_dryrun.json` (gabungan pre-apply)
- `storage/reports/task-230_idempotence.json` (pasca-apply; 0 field)
- `storage/reports/task-230_apply_manifest.json`
- `storage/reports/task-230_audit_report.md`
- `storage/backups/task-230-stitching-20261019-103557/`
- `storage/backups/task-230-stitching-20261019-103720/`

## Approval

Owner: “siap, buatlah task-230. nampaknya sesi ini memiliki konteks memory cukup banyak, mampu menampung beberapa persoalan ?”
(SHA256 `c274cfef9261b8d845a9ac7a2a8eb1f31ab985cb908e57a4a3e705846ee6f162`).

## Residual

- Baris stray 576 dan baris 4–5 Kehutanan di section CC belum diperbaiki (task stitching terpisah).
- `08-178` diselesaikan **TASK-231** (`DIGABUNG` ke `08-110`); EE direkonstruksi 10 baris.
- **TASK-231** mengubah total menjadi **788** (776 aktif, 4 DIGABUNG, 8 FRAGMEN); angka 787
  di atas adalah titik-waktu TASK-230.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
