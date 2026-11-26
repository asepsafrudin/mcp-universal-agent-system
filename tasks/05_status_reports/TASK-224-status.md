# TASK-224 Status

**Task:** [TASK-224: Penerapan Remap PDO & Publikasi Matriks Lampiran UU 23/2014](../02_completed/TASK-224-penerapan-pdo-dan-publikasi-matriks-uu23.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Fase 0–4 selesai. Token owner diterima dan dicatat; 7 remap field-level diterapkan
(10 field writes), 3 record mendapat `sub_urusan_multi`, dan matriks resmi diregenerasi
dengan backup. Dua paket restrukturisasi serta 08-176 tidak dimutasi.

## Progress Checklist
- [x] Fase 0 — Paket keputusan 7 remap + 2 restrukturisasi + 1 tanpa usulan
- [x] Fase 1 — Dry-run apply + collision check
- [x] Fase 2 — Apply master + audit
- [x] Fase 3 — Regenerasi matriks resmi
- [x] Fase 4 — Verifikasi & laporan

## Hasil akhir

| Metrik | Nilai |
| :--- | ---: |
| Token owner | `SETUJU TASK-224 7f3c9a` |
| SHA256 token | `94e98edd3ca7be32a745b3914e4c7e04c8e4523b01379b7e1630e3f6eda3a6ed` |
| Remap terpasang | 7/7 |
| Field writes | 10 |
| Multi-sub terisi | 3/3 |
| Record master | 787 |
| Record berubah | 7 (tepat target) |
| Field tak disengaja | 0 |
| Collision | 0 |
| Teks rekomendasi/norma berubah | 0 |
| Restrukturisasi dimutasi | 0/2 |
| 08-176 dimutasi | Tidak |
| Master SHA256 sebelum | `47927e63e8cf98b5fdf0cc2ba3e753a35c164b690ac9e1dc94578e25244dc195` |
| Master SHA256 sesudah | `9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8` |
| Matriks resmi SHA256 | `feaddcae116729bcd8ac5bc4f2c524e914515c7d9a1e5d7cac11a65d2aadddd4` |
| Residu SHA256 (tetap) | `22eab2d2f561df4e17433a0a8abc2d881dd7c5a3e3e218cfb5bddc7f0d647e45` |
| Baseline SHA256 (tetap) | `27ea2b4cd06e2a23f0e8bd8c5261bb206f3ac0b5d928d27ad35f3d8729e913b1` |
| Diff vs dry-run TASK-223 | 270 tetap · 4 pindah · 0 baru · 0 hilang |
| Audit `--strict` | exit 0; P1=0 (P2=2, P3=37) |
| Test resolver | 9 passed |
| `make tasks-check` | 3 passed |
| `make lint` | All checks passed |

## Perubahan yang diterapkan

| ID | Bidang | Sub / Multi-sub |
| :--- | :--- | :--- |
| `SARM-DAERAH-08-173` | KOMINFO → M | Penyediaan Anggaran Sarana dan Prasarana Desa |
| `SARM-DAERAH-08-174` | KOMINFO → M | Peningkatan Kapasitas dan Penyuluhan Pemerintahan Desa |
| `SARM-DAERAH-08-175` | KOMINFO → M | Pengembangan Kelembagaan Usaha Ekonomi Desa |
| `SARM-DAERAH-10-018` | O (tetap) | Multi-sub: LLAJ + Pelayaran + Penerbangan |
| `SARM-DAERAH-10-020` | AA (tetap) | Multi-sub: AA/Sarana Pertanian + Y/Pengembangan SDM |
| `SARM-DAERAH-14-033` | CC (tetap) | Multi-sub: Mineral dan Batubara + EBT |
| `SARM-KL-03-001` | X (tetap) | Pengelolaan Arsip |

## Non-mutasi yang dikonfirmasi

- `SARM-KL-01-001` dan `SARM-KL-33-001`: tetap paket keputusan restrukturisasi skema.
- `SARM-DAERAH-08-176`: tetap `TIDAK_DIUSULKAN` tanpa mutasi.
- 30 kelompok `BARU`: tetap read-only; tidak ada sub BARU yang ditambahkan ke Lampiran.
- Baseline 33 bidang/164 sub dan residu terbit tidak berubah.

## Bukti artefak

- Paket keputusan: `storage/reports/task-224_paket_keputusan.json`
- Dry-run apply: `storage/reports/task-224_apply_dryrun.json`
- Manifest apply: `storage/reports/task-224_apply_manifest.json`
- Laporan apply: `storage/reports/task-224_apply_report.md`
- Diff publikasi: `storage/reports/task-224_matriks_publish_diff.json` + `.md`
- Audit: `storage/reports/task-224_audit_fragmen.json` + `.csv`
- Hasil sesi: `workspace/evaluasi-uu23-2014/docs/sesi-224-hasil.md`
- Backup master: `storage/backups/task-224-master-20261019_070951/`
- Backup matriks/residu: `storage/backups/task-224-matriks-20261019_071024/`

## Next Steps

- Lanjutkan paket restrukturisasi KL-01-001 (7 sub Sosial) dan KL-33-001 (10 sub PU)
  melalui task skema terpisah.
- 30 kelompok `BARU` tetap menjadi bahan keputusan; tidak dieksekusi pada sesi ini.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
