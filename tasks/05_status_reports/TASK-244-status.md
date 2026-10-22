# TASK-244 Status

**Task:** [Preamble K4 + Audit Lokus Madiun/BPOM](../01_active/TASK-244-preamble-dan-audit-lokus.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: ACTIVE — diterapkan & terbit; menunggu verifikasi owner

## Progress Checklist
- [x] Kenali jenis `preamble` dan tampilkan konsiderans
- [x] Terbitkan perbaikan preamble
- [x] Audit 16 baris Madiun + 9 BPOM
- [x] Terapkan reklasifikasi pipeline (dengan 2 pengecualian kualitas)
- [x] Gate + publikasi

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `apply_lokus_madiun_bpom.py`, `_preamble_eksisting_cell`, `load_preamble` |
| Data | ✅ | 25 baris: 17→II · 1→K2 · 7 tetap K4; K4 tanpa lokus 45→20 |
| Tests | ✅ | pytest 33 passed · ruff bersih · gate `storage/reports/task-244-gate-migrasi.md` |
| Docs | ✅ | Audit `task-244-audit-madiun-bpom.md` + gate |

## Blockers
None.

## Next Steps
1. Owner memeriksa II (17 baris baru), K2-117, dan K4-106.
2. Bila disetujui, TASK-244 dapat dipindah ke `tasks/02_completed/`.
