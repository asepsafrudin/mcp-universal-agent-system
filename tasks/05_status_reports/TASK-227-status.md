# TASK-227 Status

**Task:** [TASK-227: Perbaikan Label Sub-Urusan ANRI 03 untuk Entity Guard](../02_completed/TASK-227-perbaikan-label-sub-urusan-anri-03.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Entity guard ANRI 03 ditutup dengan perbaikan label + pin baseline. Linter penuh kini **0 temuan**.

## Progress Checklist
- [x] Fase 0 — Verifikasi read-only (3 label sumber, 3 record, isi baris 1)
- [x] Fase 1 — Script dry-run
- [x] Fase 2 — Apply + verifikasi entity guard
- [x] Fase 3 — Regenerasi & publikasi
- [x] Fase 4 — Laporan & gate repo

## Perubahan

| Field | Sebelum | Sesudah |
| :--- | :--- | :--- |
| `SARM-KL-03-001.sub_bidang_urusan` | `Pengelolaan Arsip` | `Kebijakan, Pembinaan, dan Pengawasan Kearsipan` |
| `SARM-KL-03-001.naskah_asli_ref` | `None` | `{bidang_kode: X, sub_urusan: Pengelolaan Arsip, ...}` |

- 1 record / 2 field; record lain **0** berubah; teks **0** hilang.
- Master tetap **787 total / 784 aktif / 3 DIGABUNG**; ID unik 787.
- Entity guard penuh: **1 → 0**; linter skema 787 LOLOS.
- Idempoten: dry-run kedua **0 field**.

## Render

- Baris ANRI menampilkan baseline `Pengelolaan Arsip` + label sumber
  `Kebijakan, Pembinaan, dan Pengawasan Kearsipan`.
- Markdown/HTML/publikasi/arsip/manifest diregenerasi.
- HTML `storage/reports` = `public/assets` = arsip: `e42d61f3…60ba5aed` (1.407.258 B).
- G tetap **21 baris/9 warning**; total **784**; PII **0**.
- Snapshot `inputs/master` disegarkan (`dfabe58c…`).

## Artefak

- `storage/reports/task-227_dryrun.json` (pre-apply; 1 record/2 field)
- `storage/reports/task-227_idempotence.json` (pasca-apply; 0 field)
- `storage/reports/task-227_apply_manifest.json`
- `storage/reports/task-227_audit_report.md`
- `storage/backups/task-227-master-20261019-092553/`

## Approval

Owner: “ya buat task baru sekalian kita bukan sesi baru”
(SHA256 `1a2845d2fcbb878ba135464e8572fc867ee6c483198f5a2f5dac62bdeb2dbce7`).

## Tindak lanjut

- **TASK-228/229** (2026-10-19) mereklasifikasi 8 fragmen section P/M/BB; aktif kini **776**
  (3 DIGABUNG, 8 FRAGMEN). Perbaikan ANRI 03 tetap valid; entity guard tetap 0 temuan.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
