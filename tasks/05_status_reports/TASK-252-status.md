# TASK-252 Status

**Task:** [Lokus Kemendukbangga](../01_active/TASK-252-lokus-kemendukbangga.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: ACTIVE — terbit; menunggu verifikasi owner

## Progress Checklist
- [x] Verifikasi bidang N dan 4 sub-urusan baseline
- [x] Petakan 35-001 (rename bidang) & 35-002 (restrukturisasi sub-urusan)
- [x] Patch batch/master/strict
- [x] Gate + publikasi

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | Lokus bidang N; target LAMPIRAN_URUSAN |
| Tests | ✅ | pytest 33 passed · ruff bersih |
| Kanal | ✅ | K4 103 · 778 ID · PII 0 · TANPA LOKUS 10 sel |

## Blockers
None.

## Next Steps
1. Owner memeriksa K4-075/076.
2. Sisa 5 baris K4 tanpa lokus.
