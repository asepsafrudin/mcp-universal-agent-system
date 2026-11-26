# TASK-232 Status

**Task:** [TASK-232: Reklasifikasi Tabel Rekomendasi Naratif KL-07 (Kemnaker)](../02_completed/TASK-232-reklasifikasi-tabel-naratif-kl07-kemnaker.md)  
**Last Updated:** 2026-10-19  
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

10 record naratif KL-07 (Kemnaker) dipindahkan dari `LAMPIRAN_URUSAN` ke
`KAJIAN_NARATIF`. Tidak ada teks yang berubah; total/aktif tetap **788/776**.

## Progress Checklist
- [x] Fase 0 — Audit read-only (PDF, 10 record, atomizer, generator, dampak)
- [x] Fase 1 — Reklasifikasi + guard + dry-run
- [x] Fase 2 — Apply + backup + idempotensi
- [x] Fase 3 — Regenerasi & publikasi
- [x] Fase 4 — Laporan & gate repo

## Hasil

| Pemeriksaan | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Total / aktif | 788 / 776 | **788 / 776** |
| DIGABUNG / FRAGMEN | 4 / 8 | **4 / 8** |
| Target BATANG/LAMPIRAN/KAJIAN | 444/269/63 | **444/259/73** |
| Lampiran total/aktif | 281/269 | **271/259** |
| G baris/warning | 21/9 | **11/7** |
| KAJIAN KL-07 | 0 | **10** |

- 10 record: `target_uu23=KAJIAN_NARATIF`, `kelas_lampiran=KAJIAN_NARATIF`,
  `halaman_sumber=Lampiran II — Rekomendasi Awal Arah Kebijakan (Hal. 3–9)`.
- Batch `batch_kl_squad2.jsonl` + snapshot master disinkronkan.
- Atomizer: `table_target()` mendeteksi tabel `GAMBARAN MASALAH/RUMUSAN PENGUATAN/URGENSI`.
- Generator: menolak fuzzy label `Sub bidang …` tanpa `naskah_asli_ref`.
- Idempoten: plan kedua **0 field**; record lain **0** berubah; teks **0** berubah.

## Render

- Bagian I **316**, Lampiran **259** (belum terpetakan 0), Kajian **73**, total **776**.
- G **11 baris/7 warning**; 10 KL-07 pindah ke Bagian II-C.
- HTML storage = public `a466ab19…` (1.405.016 B); arsip paritas **776 ID** (sidebar).
- PII **0**; publik `manifest.json` **v1.0.8**; snapshot master identik.

## Artefak

- `storage/reports/task-232_inventory.json` / `.md`
- `storage/reports/task-232_dryrun.json`
- `storage/reports/task-232_apply_manifest.json`
- `storage/reports/task-232_idempotence.json`
- `storage/reports/task-232_audit_report.md`
- `storage/reports/task-232_redact_report.md`
- Backup: `storage/backups/task-232-narrative-kl07-20261019-142114/`

## Approval

Owner: `SETUJU TASK-232 <token>`  
Token SHA256: direkam di `task-232_apply_manifest.json`.

## Tests & Gates

- `pytest tests/test_task_232_narrative_kl07.py` + TASK-226..231: **33 passed**.
- Linter skema: **788 record LOLOS**.
- `make tasks-check`: hijau.
- `make lint`: hijau.

## Residual

- Lampiran I (matriks Kemnaker) tidak tersedia; 10 record tetap rekomendasi naratif.
- `16_Bappenas` 0 record dan `17_Bappenas` BATANG diparkir (tidak menunjukkan misklasifikasi LAMPIRAN).

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
