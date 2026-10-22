# TASK-261 Status

**Task:** [Renderer — Kutipan Ekspand & Tautan Rujukan](../01_active/TASK-261-renderer-kutipan-dan-rujukan.md)
**Last Updated:** 2026-10-22
**Updated By:** agent

---

## Current Status: DONE — diterapkan & terbit

## Progress Checklist
- [x] `truncate()` → `<details class="kutipan">` dengan teks utuh
- [x] Jangkar baris `i-<ID>` dan `ii-<ID>`
- [x] `link_refs()` untuk "(Sesuai usulan pada BAB/Pasal …)"
- [x] CSS renderer untuk kutipan & tautan
- [x] Regenerasi + render + publikasi + arsip
- [x] 2 tes baru; 50 passed; ruff; PII

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | I 88 · K2 191 · total 778 (tidak berubah) |
| Kutipan | ✅ | 102 details (61 di Bagian I) |
| Rujukan | ✅ | `08-026` → `#i-SARM-DAERAH-08-003` |
| Tests | ✅ | 50 passed · ruff bersih |
| Kanal | ✅ | PII 0 · sha256 manifest disegarkan |

## Blockers
None.

## Next Steps
1. Owner memverifikasi klik ekspand & tautan di `/arsip/` (uji Playwright sudah lolos).
2. `08-026` diputuskan **tetap I** (norma belum sempurna) — tautan rujukan tetap dipakai.
