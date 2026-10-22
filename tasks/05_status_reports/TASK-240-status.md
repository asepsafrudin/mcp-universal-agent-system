# TASK-240 Status

**Task:** [Matriks K2 5 Kolom](../01_active/TASK-240-matriks-k2-5-kolom.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: ACTIVE — terbit; menunggu verifikasi visual owner

## Progress Checklist
- [x] 240-A Studi kelayakan (profil data + pemetaan kolom)
- [x] 240-B Renderer K2 5 kolom (pasal/BAB/bidang, dedup, sumber)
- [x] 240-C Gate + publikasi (G1–G10)

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `k2_lokus_parts`, `k2_table`, `_pasal_eksisting_cell`, `_bab_eksisting_cell`, `_k2_bidang_cell`, `k2_kajian_cell`, `k2_no_cell`; `_eksisting_subs` dipakai bersama K1/K2 |
| Tests | ✅ | pytest 31 passed · ruff bersih · gate G1–G10 (`storage/reports/task-240-gate-k2.md`) |
| Docs | ✅ | TASK-240 + laporan gate |

## Blockers
None.

## Next Steps
1. Owner membuka `#bagian-k2-kajian-permasalahan`.
2. Bila disetujui, TASK-240 dipindah ke `tasks/02_completed/`.
3. Evaluasi lanjutan: apakah K3/K4 perlu format serupa.
