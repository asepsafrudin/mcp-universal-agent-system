# TASK-260 Status

**Task:** [Perbaikan Klasifikator Bagian I](../01_active/TASK-260-klasifikator-bagian-i.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: DONE — review batch 1–3 diterapkan; antrean review selesai

## Progress Checklist
- [x] Analisis 3 akar masalah dari audit TASK-259
- [x] `strip_label()` sebelum cek cue (penjaga `… meliputi:`)
- [x] Rujukan pasal tidak lagi menandai norma
- [x] Kategori `instruksi` + deteksi teks di dalam instruksi
- [x] `restatement_score()` + `has_new_list_item()` (kutip + butir baru = redline sah)
- [x] `clean_label()` menolak sisa pecahan angka (`Pasal 11-14 …`)
- [x] `main()` DRY-RUN default + `--apply`
- [x] 15 tes baru; 48 passed; ruff bersih
- [x] Terapkan 3 kandidat K2 + 41 label; regenerasi & terbit

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | I 86 · II 224 · K1 75 · K2 193 · K3 99 · K4 101 = 778 |
| Aksi | ✅ | batch 1–2: 6 baris → K2 · batch 3: `08-024`, `02-025` → K2 |
| Perbaikan | ✅ | `teks_bersih` `02-004` & `02-025` dikembalikan ke `null` (sebelumnya terpotong) |
| Ledger | ✅ | task-256: 5 `PERTAHANKAN_I` · 33 `PINDAH_K2` · 1 `PINDAH_K4`; task-259: 14 baris |
| Rendering | ✅ | `/arsip/` Bagian I 86; `KL-05-*` ada; `KL-10-003` tetap I |
| Tests | ✅ | 50 passed · ruff bersih |
| Kanal | ✅ | PII 0 · sha256 manifest disegarkan |

## Blockers
None.

## Next Steps
1. ~~Selesaikan catatan UI~~ — **selesai di TASK-261** (kutipan ekspand + tautan rujukan + sorot tujuan).
2. Antrean review batch 1–3 selesai; tidak ada baris tertunda.
