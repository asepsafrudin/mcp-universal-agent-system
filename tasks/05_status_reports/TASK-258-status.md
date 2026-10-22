# TASK-258 Status

**Task:** [Bukan Usulan Bagian II Sulsel](../01_active/TASK-258-bukan-usulan-bagian-ii-sulsel.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: DONE — diterapkan & terbit; menunggu verifikasi visual owner

## Progress Checklist
- [x] Verifikasi sumber (BAGIAN II vs BAGIAN III, `Batang Tubuh: -`)
- [x] Backup snapshot sebelum patch
- [x] Skrip patch terarah 5 ID (dry-run → apply)
- [x] Ledger HITL: 5 baris `PERTAHANKAN_I` → `PINDAH_K2`
- [x] Renderer v4 + HTML + publikasi + arsip
- [x] Gate 778 · tes 33 · ruff · PII

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | I 129 · II 224 · K1 75 · K2 151 · K3 99 · K4 100 = 778 |
| Ledger | ✅ | 39 baris: 34 `PERTAHANKAN_I` · 5 `PINDAH_K2`; 0 inkonsistensi |
| Rendering | ✅ | Bagian I 129 baris; K2 151 baris; 5 badge arahan kebijakan |
| Tests | ✅ | pytest 33 passed · ruff bersih |
| Kanal | ✅ | PII 0 · footer internal 0 · sha256 manifest disegarkan |

## Blockers
None.

## Next Steps
1. Owner memeriksa anchor `#bagian-k2-kajian-permasalahan` (K2-017, K2-031, K2-062, K2-063, K2-075).
2. Gate validator I yang menolak teks non-normatif (sisa TASK-256) dapat dipasang setelah
   baris ambigu lain ditelaah.
