# TASK-222 Status

**Task:** [TASK-222: Remediasi 43 Record `SALAH_SEGMENTASI`](../02_completed/TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Fase 0–3 selesai. Owner menyetujui paket lengkap dengan token `94cc1e1436694c06`.
Apply 28 remap terpasang; 15 record tanpa target tetap tanpa mutasi.

## Progress Checklist
- [x] Fase 0 — Manifest remediasi 43 record (43/43, 0 kosong)
- [x] Fase 1 — Dry-run + collision check (0 tabrakan, 28/28 target valid)
- [x] Fase 2 — Paket persetujuan + persetujuan eksplisit owner
- [x] Fase 3 — Backup + apply + audit + laporan sebelum/sesudah

## Hasil akhir

| Metrik | Nilai |
| :--- | ---: |
| Manifest | 43/43 record |
| Remap terpasang | 28 record / 44 field |
| Tanpa target (keputusan eksplisit) | 15 |
| Tabrakan identitas | 0 |
| Master sebelum/sesudah | 787 / 787 |
| Teks rekomendasi/norma berubah | 0 |
| Field di luar segmentasi berubah | 0 |
| Target cocok pasca-apply | 28/28 |
| Audit `--strict` | P1 0 · P2 2 · P3 37 · exit 0 |
| Coverage record terpetakan | 189 → 206 (+17) |
| Sub tercakup | 94 → 98 (+4) |
| Sub kosong | 70 → 66 (−4) |

Keputusan 15 record tanpa target: `BIARKAN` 3, `REKLASIFIKASI_KAJIAN` 2,
`PERLU_DECISION_OWNER` 10 (ditindaklanjuti di TASK-223/owner).

## Artefak

- Manifest & paket persetujuan: `storage/reports/remediasi_salah_segmentasi_manifest.json`
- Dry-run: `storage/reports/remediasi_salah_segmentasi_dryrun.json`
- Laporan Fase 0–2: `storage/reports/remediasi_salah_segmentasi_laporan.md`
- Apply log: `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.json`
- Laporan sebelum/sesudah: `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.md`
- Backup: `storage/backups/task-222-remediasi-segmentasi-20261018_183931/`
- Skrip: `workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py`
- Hasil sesi: `workspace/evaluasi-uu23-2014/docs/sesi-222-hasil.md`

## Catatan insiden & koreksi

Percobaan apply pertama menulis **46 field**, bukan 44: `patch_map` memakai nama
kanonik target sehingga dua bidang yang hanya berbeda kapitalisasi ikut berubah.
Dataset segera dipulihkan dari backup pra-apply (hash master kembali
`c814ecd0…bbd5f5`), `patch_map` diperbaiki agar memakai `nilai_baru` manifest, lalu
apply diulang dan menghasilkan **44 field**. Log percobaan pertama disimpan sebagai
`remediasi_salah_segmentasi_apply_20261018_183844_GAGAL_46field.*`.

## Guardrail

- Hanya `bidang_urusan`/`sub_bidang_urusan` yang berubah; `naskah_asli_ref` dan
  `sub_urusan_baseline` tetap `null`.
- Teks rekomendasi/norma tidak berubah (diverifikasi hash untuk seluruh 787 record).
- Matriks terbit tidak diregenerasi pada sesi ini.

## Next Steps

1. Tindak lanjuti 10 `PERLU_DECISION_OWNER` melalui TASK-223/owner.
2. Regenerasi matriks terbit hanya bila diminta terpisah.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
