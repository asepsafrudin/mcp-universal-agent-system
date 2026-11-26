# TASK-225 Status

**Task:** [TASK-225: Audit & Regenerasi HTML Arsip Matriks — Klaster 2 Huruf G](../02_completed/TASK-225-audit-regenerasi-html-klaster2-huruf-g-uu23.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

Seluruh fase (0–4) selesai. HTML diregenerasi dari Markdown pasca-TASK-224, dipublikasikan,
disalin byte-identik ke arsip, dan diaudit 24 baris Huruf G. Master, Markdown, dan baseline
tidak berubah.

## Progress Checklist
- [x] Fase 0 — Audit rekonsiliasi Huruf G (read-only)
- [x] Fase 1 — Regenerasi HTML + diff
- [x] Fase 2 — Publikasi + arsip + manifest
- [x] Fase 3 — Audit 24 baris G
- [x] Fase 4 — Laporan & papan task

## Keputusan Gate 0

| Kode | Keputusan | Status |
| :--- | :--- | :--- |
| P1 | Regenerasi HTML dari Markdown terbaru | DISETUJUI |
| P2 | Publikasi `public/assets` + arsip byte-identik + update manifest | DISETUJUI |
| P3 | Konsekuensi 25 → 24 dan perpindahan `10-016`/`KL-35-004`/`10-019` | DISETUJUI |
| P4 | 9 warning sah dipertahankan; `KL-18-007` dijelaskan | DISETUJUI |
| P5 | Token `SETUJU TASK-225 <token>` | DITERIMA (SHA256 `3ae1ed90ad20539169d7e9bd414d3dd68db5883505bf8ed795fc32496ba07210`) |

## Hasil eksekusi

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| SHA256 HTML | `2b948fab…4dce` | `43544cef…ae02` |
| Bytes HTML | 1.402.488 | 1.411.103 |
| Baris Huruf G | 25 | 24 |
| Warning Huruf G | 13 | 9 |
| Warning stale G | 3 | 0 |
| ID unik | 787 | 787 |

- `storage/reports`, `public/assets`, dan arsip: **sha256 identik** `43544cef5941f6196c6c0dc2ad830dd89a3097bb5bdb8b2292b4f050d4bfae02`.
- Manifest item `matriks-komparasi-perubahan-uu23-redline`: `sha256` dan `bytes` cocok; `_updated` = 2026-10-19.
- Baris 4–6: `08-160` Pelatihan Kerja dan Produktivitas Tenaga Kerja; `08-161` Penempatan Tenaga Kerja; `08-162` Pengawasan Ketenagakerjaan.
- 9 warning sah: `KL-07-001`, `KL-07-002`, `KL-18-001` s.d. `KL-18-007`.
- 24/24 baris G cocok dengan Markdown (no, ID, sub-urusan, status warning, instansi).
- PII scan: 0 email, 0 telepon, 0 NIK 16 digit.
- Master `9dcf195c…e1f8` dan Markdown `feaddcae…ddd4` tidak berubah.
- Backup: `storage/backups/task-225-html-20261019-073334/`, `storage/backups/task-225-public-20261019-073334/`.

## Gate repo

- `make tasks-check` — PASS.
- `make lint` — PASS.

## Artefak

- `storage/reports/task-225_preaudit_html_klaster2_g.json` (read-only)
- `storage/reports/task-225_html_diff.json`
- `storage/reports/task-225_html_diff.md`
- `storage/reports/task-225_audit_report.md`
- `workspace/evaluasi-uu23-2014/docs/sesi-225-hasil.md`
- `workspace/evaluasi-uu23-2014/docs/prompt-sesi-225-audit-html-klaster2-huruf-g.md`

## Catatan penutupan

- Token diterima literal sebagai `<token>` (placeholder); dicatat apa adanya beserta sha256.
- Arsip disalin byte-identik (konvensi TASK-219); `redact_html_dir.py` tidak dijalankan karena
  sidebar arsip tidak diminta.
- Penurunan warning di luar G (84 → 69 pada seksi huruf) adalah konsekuensi remap
  TASK-222/223/224 yang belum tercermin pada HTML lama, bukan penghapusan warning sah.
- `workspace/` dan `storage/` di-ignore git; tidak ada klaim commit untuk HTML hasil render.

## Blockers

Tidak ada.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
