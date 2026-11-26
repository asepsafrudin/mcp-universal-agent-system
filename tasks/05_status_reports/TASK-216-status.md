# TASK-216 Status

**Task:** [TASK-216: Pemetaan Sub-Urusan Baseline & Makna Kolom Naskah Asli pada Matriks Redline UU 23/2014](../02_completed/TASK-216-pemetaan-sub-urusan-baseline-dan-makna-kolom-matriks.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED (Fase 5 selesai; publikasi terbit 2026-10-17)

## Progress Checklist
- [x] Fase 0 — Baseline hash, regenerasi ke temp, inventaris baris ⚠/fuzzy (read-only)
- [x] Fase 1 — Keputusan model kolom (A minimal vs B struktural)
- [x] Fase 2 — Patch data terarah + field skema opsional
- [x] Fase 3 — Perbaikan renderer, placeholder netral, guard `_best_sub`
- [x] Fase 4 — Regenerasi & diff gate
- [x] Fase 5 — Publikasi, backup/rollback, verifikasi ulang Jatim

## Hasil Fase 0 (read-only)

| Item | Nilai |
| :--- | ---: |
| Drift MD/HTML | **0** (identik setelah normalisasi timestamp) |
| Record / baris arsip | 825 / 825 |
| Baris `⚠` di Bagian II | **87** |
| Match non-exact | **60** (55 word-contain, 4 fuzzy, 1 global-word-contain) |
| Jatim non-exact | **27** |
| Global-override salah | **5** (`06-123`, `KL-05-005`, `KL-05-006`, `KL-24-007`, `08-177`) |
| Label generik salah | **2** (`10-014`, `10-017`) |

Laporan: [`task-216-fase0-baseline-inventaris.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase0-baseline-inventaris.md)  
CSV: `task-216-fase0-warn-rows.csv` · `task-216-fase0-non-exact.csv` · JSON: `task-216-fase0-inventory.json`

## Keputusan Fase 1 (2026-10-17)

| Kode | Keputusan |
| :--- | :--- |
| D1 | **B+** — Kesehatan (`02-088`–`091`, `10-015`) + 5 global-override (`06-123`, `KL-05-005`, `KL-05-006`, `KL-24-007`, `08-177`) + 2 label generik (`10-014`, `10-017`) |
| D2 | **A** — 7 kolom; konten kolom diperbaiki, bukan menambah kolom |
| D3 | **Triase Kesehatan** (`02-088`–`091`); 83 baris ⚠ lain dibiarkan sampai audit terpisah |

## Hasil Fase 2 (2026-10-17)

| Item | Hasil |
| :--- | ---: |
| Record master | 825 |
| Record diubah | **12** |
| Field ditambah | `sub_urusan_baseline`, `naskah_asli_ref` |
| Record lain berubah | **0** |
| Baris JSONL berubah | **12 / 825** |
| Error skema | **0** |
| Lint master / batch | **825 LOLOS / 8/8 OK** |

Laporan: [`task-216-fase2-patch-data.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase2-patch-data.md)  
Kurasi: `task-216-mapping-kurasi.json`  
Rollback: `storage/backups/task-216-fase2-20261017/` (`pre-fase2.json` sha `1992b9ca…`; `pre-fase2.jsonl` sha `3ba12ae9…`)

## Hasil Fase 3–4 (2026-10-17)

| Item | Hasil |
| :--- | ---: |
| Unit test | **15 passed** |
| Record identik | **684** |
| Record mapped | **12** |
| Placeholder-only | **109** |
| Perpindahan section | **5** |
| Perubahan nomor baris | **20** |
| Perubahan isi di luar 12+5 | **0** |
| Baris ⚠ | **87 → 83** |
| PII | **0** |
| 99/99 ID Jatim | **terjaga** (147 kemunculan) |

Laporan: [`task-216-fase3-4-renderer-diff.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase3-4-renderer-diff.md)  
Preview: `storage/reports/task-216-fase4-preview/`  
Patch: `task-216-fase3-renderer.patch` · Diff: `task-216-fase4-diff.json`

## Hasil Fase 5 — Publikasi (2026-10-17)

| Item | Hasil |
| :--- | ---: |
| Total record | **802** (rekon 802 = 802) |
| KL-28 | **7 record** (030–036); fragmen lama **0** |
| 99 ID Jatim | **99/99** · **147** kemunculan |
| PII | **0** (public + arsip) |
| Base vs public | **identik** (`af0d3b44…`) |
| `<main>` arsip vs base | **identik** (1.321.897 char) |
| HTTP arsip | **200** |
| Arsip / public | 1.354.619 / 1.346.811 byte |
| Checklist Jatim | 69 `html_line` bergeser; CSV lama dibackup |

Laporan: [`task-216-fase5-publikasi-20261017.md`](../../workspace/evaluasi-uu23-2014/storage/reports/task-216-fase5-publikasi-20261017.md)  
Backup/rollback: `storage/backups/task-217-fase4-20261017/`.

## Baseline Temuan

| ID | Klasifikasi | Ringkas |
| :--- | :--- | :--- |
| `SARM-DAERAH-02-088` | `TEMUAN[MAKNA_KOLOM]` | Kolom naskah asli berisi pesan sub-urusan; klausul `Upaya Kesehatan` (izin RS kelas B / C dan D) tidak tampil |
| `SARM-DAERAH-10-015` | `TEMUAN[MAPPING_GAP]` | Label `Sediaan Farmasi…` hasil word-contain dari master `Kesehatan`; naskah asli tidak terkait usulan SPM/RS/Puskesmas |

Bukti: [`temuan-makna-kolom-naskah-asli-kesehatan.md`](../../workspace/evaluasi-uu23-2014/storage/reports/temuan-makna-kolom-naskah-asli-kesehatan.md)  
Checklist: `verifikasi_jatim_matriks.csv` (baris `02-088`) · Atestasi: `storage/attestations/verifikasi_manual_jatim_matriks.jsonl`

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | Renderer + guard; patch 146 baris |
| Tests | ✅ | 15 unit test; skema **802** valid; lint master **802**; batch squad4 **21** |
| Docs | ✅ | Laporan Fase 0, 2, 3–4, 5 + task/status |
| Dataset | ✅ | 12 record; hanya dua field; diff terbatas |
| HTML/arsip/public | ✅ | Terbit 2026-10-17; base=public; `<main>` arsip=base; HTTP 200; PII 0 |

## Blockers

Tidak ada. Tahanan publikasi **dilepas 2026-10-17** setelah TASK-217 menyelesaikan KL-28.

## Next Steps

1. Verifikasi visual pemilik untuk `SARM-DAERAH-02-088` (status tetap `TEMUAN` sampai dicek).
2. Verifikasi manual 99 record Jatim memakai `html_line` baru di checklist.
3. Higiene data lanjutan (TASK-206): placeholder/drift/PG mismatch.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
