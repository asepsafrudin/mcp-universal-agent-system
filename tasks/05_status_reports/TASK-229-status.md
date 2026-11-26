# TASK-229 Status

**Task:** [TASK-229: Reklasifikasi Fragmen Lanjutan Section M & BB Sulawesi Selatan](../02_completed/TASK-229-reklasifikasi-fragmen-lanjutan-m-bb-sulsel.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Empat fragmen lanjutan (`08-170/171/172/177`) direklasifikasi sebagai `FRAGMEN` dengan
`fragmen_dari` ke `08-078/079/095`. Teks tetap tersimpan; baris phantom tidak lagi dirender.

## Progress Checklist
- [x] Fase 0 — Verifikasi read-only + sampling arsip
- [x] Fase 1 — Script dry-run
- [x] Fase 2 — Apply + verifikasi 787/776/3/8
- [x] Fase 3 — Regenerasi & publikasi
- [x] Fase 4 — Laporan & gate repo

## Perubahan

| Record | `status_record` | `fragmen_dari` | Keyakinan mapping |
| :--- | :--- | :--- | :--- |
| `08-170` | `FRAGMEN` | `08-078` | tinggi |
| `08-171` | `FRAGMEN` | `08-078` | tinggi |
| `08-172` | `FRAGMEN` | `08-079` | tinggi |
| `08-177` | `FRAGMEN` | `08-095` | lebih rendah (satu kata) |

- 4 record / 8 field; record lain **0** berubah; teks **0** hilang.
- Total **787**; aktif **776**; DIGABUNG **3**; FRAGMEN **8**; ID unik 787.
- Entity guard **0 temuan**; linter skema 787 LOLOS.
- Idempoten: dry-run kedua **0 field**.

## Render

- Tiga baris hilang dari section M; satu dari section BB; matrix asal `08-078/079/095` tetap.
- G tetap **21 baris/9 warning**; total **776**; PII **0**.
- HTML `storage/reports` = `public/assets` = arsip: `a7960ac8…6649bfd1` (1.399.025 B).
- `public/manifest.json` v1.0.5; snapshot `inputs/master` disegarkan (`101d7fe7…`).

## Artefak

- `storage/reports/task-229_dryrun.json` (pre-apply; 4 record/8 field)
- `storage/reports/task-229_idempotence.json` (pasca-apply; 0 field)
- `storage/reports/task-229_apply_manifest.json`
- `storage/reports/task-229_audit_report.md`
- `storage/backups/task-229-master-20261019-095604/`
- `storage/reports/sampling_fragmen_arsip_20261019.md`

## Approval

Owner: “oke siapkan task-229, dan jalankan di sesi ini”
(SHA256 `b71c108158bfc4aa52ed27f582f8f89663b11598d1b995594e9216a23bd5203d`).

## Catatan

- `08-177` keyakinan lebih rendah; siap dikoreksi bila ada bukti section BB yang lebih kuat.
- TASK-230 memperluas `08-094` sehingga kata “Pemanfaatan” tidak lagi unik di section BB;
  heuristic uniqueness dihapus dari script, mapping `08-177 → 08-095` tetap berlabel low confidence.
- `08-178` diselesaikan **TASK-231**: `DIGABUNG` ke `08-110`; note 2 ke `08-111`.
- **TASK-231** menambah `08-179` (Infrastruktur) dan mengembalikan `08-115..120` ke matriks;
  total kini **788** (776 aktif, 4 DIGABUNG, 8 FRAGMEN).
- `08-078/079` dirender di bucket “belum terpetakan” karena gap resolver lama; di luar scope.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
