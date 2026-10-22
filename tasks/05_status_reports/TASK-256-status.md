# TASK-256 Status

**Task:** [Pembersihan Bagian I](../01_active/TASK-256-bersihkan-bagian-i.md)
**Last Updated:** 2026-10-22
**Updated By:** agent

---

## Current Status: DONE — seluruh HITL diputuskan; Bagian I 158 → 83

## Progress Checklist
- [x] Audit 158 baris Bagian I
- [x] Bersihkan 48 label → `teks_bersih` (dilanjutkan TASK-260: +41)
- [x] Pindahkan 23 non-normatif ke K2
- [x] Ekspor 39 baris HITL + peta keputusan
- [x] Ledger storage + validator lokal (gate LULUS)
- [x] Applier aman (tanpa regenerasi peta strict) + uji dry-run
- [x] Keputusan 39 baris: **33 `PINDAH_K2` · 5 `PERTAHANKAN_I` · 1 `PINDAH_K4`**
- [x] Review manual lanjutan (TASK-259/260): 8 baris tambahan → K2, 6 dipertahankan
- [ ] Gate validator I (masih backlog — lihat catatan)

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | I 83 · II 224 · K1 75 · K2 196 · K3 99 · K4 101 = 778 |
| Ledger | ✅ | 33 `PINDAH_K2` · 5 `PERTAHANKAN_I` · 1 `PINDAH_K4`; task-259: 17 baris |
| Tests | ✅ | pytest 56 passed · ruff bersih |
| Kanal | ✅ | 778 ID · PII 0 · footer internal-only |

## Blockers
None.

## Next Steps
1. Gate validator I — **selesai** di TASK-262 (fase 1–3; `make test-bagian-i` mode strict).
2. Opsional: perkecil baseline 33 WARN lewat telaah lanjutan.
