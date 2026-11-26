# TASK-223 Status

**Task:** [TASK-223: Katalog Usulan BARU & Perbaikan Resolver](../02_completed/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Fase 0–3 selesai. Katalog BARU dan 10 record `PERLU_DECISION_OWNER` berdisposisi final;
resolver dipatch dengan backup + patch file; regression test lulus; dry-run matriks
menghasilkan diff tanpa menimpa matriks terbit, baseline, atau master.

## Progress Checklist
- [x] Fase 0 — Validasi 30 kelompok BARU + 10 PDO
- [x] Fase 1 — Ringkasan 8 usulan prioritas
- [x] Fase 2 — Patch resolver + regression test
- [x] Fase 3 — Dry-run diff matriks

## Hasil akhir

| Metrik | Nilai |
| :--- | ---: |
| Kelompok BARU berdisposisi | 30/30 |
| PDO berdisposisi | 10/10 |
| Menggantung | 0 |
| Disposisi grup | 8 prioritas · 14 diusulkan · 8 parking lot |
| Disposisi PDO | 9 diusulkan · 1 tidak diusulkan |
| Ringkasan prioritas | 8/8 |
| Record regression | 274 |
| Tetap | 265 |
| Berubah disengaja | 9 |
| Berubah tak disengaja | 0 |
| Kasus konflik stabil | 7/7 |
| Test resolver | 9 passed |
| Diff matriks: tetap / pindah / baru / hilang | 248 / 26 / 0 / 0 |
| Diff tak terklasifikasi | 0 |
| Perubahan master/baseline/matriks terbit | 0 |

## Disposisi final yang berubah

- `SARM-KL-03-003` (X — Pengembangan Sumber Daya Kearsipan): `DIUSULKAN` → `PARKING_LOT`
  karena tumpang tindih dengan `X/Akreditasi dan Sertifikasi` dan `X/Formasi Arsiparis`.
- `SARM-DAERAH-08-176` (PDO): `TIDAK_DIUSULKAN` karena teks menyatakan
  "Tidak Ada Usulan Khusus" dan tipe `TETAP_DIPERTAHANKAN`.

## Patch resolver

- Backup: `storage/backups/task-223-generator-20261018_192441/` (pra-patch)
- Backup CLI: `storage/backups/task-223-generator-cli-20261018_192921/`
- Patch: `storage/reports/task-223_resolver.patch`, `storage/reports/task-223_outputdir.patch`
- Perbaikan: sub-global hanya saat bidang `None`; `AMBIGU` eksplisit; multi-sub
  non-breaking; `lookup_sub` tidak lintas bidang; `--dry-run --output-dir`.
- Patch diverifikasi mereproduksi hash generator saat ini dari backup.

## Artefak

- `storage/reports/task-223_validasi_katalog.json`
- `storage/reports/task-223_ringkasan_prioritas.md`
- `storage/reports/task-223_resolver_baseline.json`
- `storage/reports/task-223_resolver_regression.json`
- `storage/reports/task-223_resolver.patch`
- `storage/reports/task-223_outputdir.patch`
- `storage/reports/task-223-dryrun/`
- `storage/reports/task-223_matriks_dryrun_diff.json`
- `storage/reports/task-223_matriks_dryrun_diff.md`
- `workspace/evaluasi-uu23-2014/tests/test_resolver_regression.py`
- `workspace/evaluasi-uu23-2014/docs/sesi-223-hasil.md`

## Gate

- `make tasks-check`: 3 passed.
- `make lint`: All checks passed.
- `audit_fragmen_lanjutan.py --strict`: P1 0 · P2 2 · P3 37 · exit 0.
- `pytest workspace/evaluasi-uu23-2014/tests -q`: 9 passed.
- Hash master `47927e63…dc195` dan baseline `27ea2b4c…e913b1` tidak berubah.

## Next Steps

1. Owner memutuskan publikasi/regenerasi matriks resmi (di luar sesi ini).
2. Keputusan skema untuk 9 PDO `DIUSULKAN` dan representasi multi-sub.
3. Tindak lanjut TASK-221 untuk atomisasi hulu 41 sub prioritas.

## Blockers

Tidak ada. Publikasi matriks menunggu persetujuan eksplisit owner.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
