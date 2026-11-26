# TASK-231 Status

**Task:** [TASK-231: Rekonstruksi Matriks EE Perindustrian & Rekonsiliasi Catatan DD](../02_completed/TASK-231-rekonstruksi-matriks-ee-perindustrian-dan-catatan-dd.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Matriks EE Perindustrian direkonstruksi menjadi **10 baris**, catatan DD `08-178` direkonsiliasi,
baseline baris 1–3 diperbaiki, dan guard `| 1 |` + expected-entity manifest diterapkan.

## Progress Checklist
- [x] Fase 0 — Audit read-only (PDF EE 106–117, DD notes, guard)
- [x] Fase 1 — Guard + script dry-run
- [x] Fase 2 — Apply + rekonsiliasi counts
- [x] Fase 3 — Regenerasi & publikasi
- [x] Fase 4 — Laporan & gate repo

## Hasil

| Pemeriksaan | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Total record | 787 | **788** |
| Aktif | 776 | **776** |
| DIGABUNG | 3 | **4** |
| FRAGMEN | 8 | **8** |
| Target BATANG/LAMPIRAN/KAJIAN | 444/263/69 | **444/269/63** |
| Lampiran total/aktif | 274/263 | **281/269** |

- Record baru `SARM-DAERAH-08-179` (Infrastruktur Industri).
- `08-116/117/118` teks lengkap; `08-115..120` kembali ke LAMPIRAN_URUSAN.
- `08-113` bidang dikoreksi Kearsipan → Perindustrian.
- `08-178` `DIGABUNG` ke `08-110`; note 2 → `pokok_masalah` `08-111`.
- Baseline EE baris 1–3 direkonstruksi; source EE 5–8 + DD notes diperbaiki.
- Guard: `| 1 |` + expected-entity manifest; **0 temuan**.
- Idempoten: dry-run kedua **0 field**; record lain **0** berubah.

## Render

- Huruf EE: **10 baris / 7 warning** (warning pada sub-urusan baru).
- `08-178` hilang; `08-179` muncul.
- G tetap **21 baris/9 warning**; total **776**; PII **0**.
- HTML `storage/reports` = `public/assets` = arsip: `d454b264…67f7f282` (1.410.153 B).
- `public/manifest.json` v1.0.7; snapshot master & baseline disegarkan.

## Artefak

- `storage/reports/task-231_ee_inventory.json` / `.md`
- `storage/reports/task-231_dryrun.json`, `task-231_idempotence.json`
- `storage/reports/task-231_apply_manifest.json` (+ `_stage3.json`)
- `storage/reports/task-231_audit_report.md`
- `config/sarmak_expected_entities.json`
- Backup: `storage/backups/task-231-ee-20261019-111220/`, `…-111527/`, `…-111650/`

## Approval

Owner: `SETUJU TASK-231 <token>`
(SHA256 `22c953914c07e3d004dd578037f20299398c6e251069d6b4d9c2358085a1a97f`).

## Residual

- `08-177 → 08-095` tetap low confidence.
- “Penambahan Sub Urusan” adalah penanda baris 4–10; tidak perlu 08-180.
- Gap pre-existing doc 02 dan TIK/Kominfo doc 08 diparkir via `allow_missing`.

## Blockers

Tidak ada.

## Follow-up

**TASK-232 (2026-10-19):** 10 record naratif KL-07 dipindahkan ke `KAJIAN_NARATIF`.
Angka G 21/9, target 444/269/63, dan lampiran 281/269 di atas adalah kondisi saat
TASK-231. Kondisi terkini: G **11/7**; target **444/259/73**; lampiran **271/259**;
total/aktif tetap **788/776**.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
