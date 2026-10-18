# TASK-224 Status

**Task:** [TASK-224: Penerapan Remap PDO & Publikasi Matriks Lampiran UU 23/2014](../04_backlog/TASK-224-penerapan-pdo-dan-publikasi-matriks-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** Command Code Agent

---

## Current Status: BACKLOG

Task disiapkan dari hasil TASK-223. Belum ada eksekusi dan belum ada mutasi master/matriks.
Sesi berikutnya harus berhenti di Gate 0 sampai owner memberikan token persetujuan.

## Progress Checklist
- [ ] Fase 0 — Paket keputusan 7 remap + 2 restrukturisasi + 1 tanpa usulan
- [ ] Fase 1 — Dry-run apply + collision check
- [ ] Fase 2 — Apply master + audit
- [ ] Fase 3 — Regenerasi matriks resmi
- [ ] Fase 4 — Verifikasi & laporan

## Klasifikasi 9 PDO `DIUSULKAN`

| Kelas | ID | Tindakan TASK-224 |
| :--- | :--- | :--- |
| Remap field | 08-173, 08-174, 08-175 | Bidang KOMINFO → M; sub desa baru (non-baseline) |
| Remap field | 10-018 | O; tambah `sub_urusan_multi` LLAJ/Pelayaran/Penerbangan |
| Remap field | 10-020 | AA; tambah `sub_urusan_multi` AA + Y |
| Remap field | 14-033 | CC; tambah `sub_urusan_multi` Mineral/EBT |
| Remap field | KL-03-001 | X/Pengelolaan Arsip |
| Restrukturisasi | KL-01-001 | Paket 7 subbidang Sosial; **jangan mutasi master** |
| Restrukturisasi | KL-33-001 | Paket 10 sub PU; **jangan mutasi master** |
| Tidak diusulkan | 08-176 | Tidak ada mutasi |

## Basis data

- Katalog TASK-223: `storage/reports/task-223_validasi_katalog.json`
- Regression TASK-223: `storage/reports/task-223_resolver_regression.json`
- Dry-run diff: `storage/reports/task-223_matriks_dryrun_diff.json`
- Ringkasan prioritas: `storage/reports/task-223_ringkasan_prioritas.md`
- Patch resolver: `storage/reports/task-223_resolver.patch`
- Patch CLI: `storage/reports/task-223_outputdir.patch`
- Backup generator: `storage/backups/task-223-generator-20261018_192441/`,
  `storage/backups/task-223-generator-cli-20261018_192921/`

## Kondisi awal terverifikasi

- Master 787 record, SHA256 `47927e63e8cf98b5fdf0cc2ba3e753a35c164b690ac9e1dc94578e25244dc195`.
- Baseline 33 bidang/164 sub, SHA256 `27ea2b4cd06e2a23f0e8bd8c5261bb206f3ac0b5d928d27ad35f3d8729e913b1`.
- Matriks terbit `1f9386c9…e4338`; residu terbit `22eab2d2…647e45`.
- Generator terpatch `12a14825…c373`; regression TASK-223 lulus (9 perubahan disengaja, 0 tak disengaja).
- Dry-run TASK-223: 248 tetap, 26 pindah, 0 baru, 0 hilang.

## Guardrail

- Jangan apply/publish tanpa token owner.
- Jangan memutasi KL-01-001 dan KL-33-001; keduanya paket keputusan skema.
- Jangan mengubah baseline/skema Lampiran atau menambah 30 sub BARU.
- Backup master dan matriks terbit sebelum menulis.
- Gunakan generator TASK-223; jangan membuat resolver baru.
- Tanpa `sudo`; Python lewat `.venv/bin/python`.
- Jangan mencampur TASK-221 atau membuka kembali TASK-222.

## Next Steps

0. Gunakan prompt sesi: `workspace/evaluasi-uu23-2014/docs/prompt-sesi-224-penerapan-pdo-publikasi.md`.
1. Susun paket keputusan Fase 0 dan minta token owner.
2. Setelah token: dry-run apply, apply 7 remap, regenerasi matriks.
3. Verifikasi audit + test + delta coverage, lalu perbarui laporan.

## Blockers

Menunggu token persetujuan owner untuk Fase 0 (7 remap + 2 paket skema + publikasi).
