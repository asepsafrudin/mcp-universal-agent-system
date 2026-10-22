# TASK-259 Status

**Task:** [Rekomendasi Kebijakan Kab. Bandung](../01_active/TASK-259-rekomendasi-kebijakan-bandung.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: DONE — audit 32 HITL diterapkan; Bagian I 123 → 97; terbit

## Progress Checklist
- [x] Bagian IV Bandung: 6 baris I → K2
- [x] Audit 32 baris HITL → `storage/reports/task-259-audit-32-hitl.md`
- [x] `04-012` (Bali) I → K4 `BUKAN_USULAN`
- [x] Batch 25 baris I → K2 (19 rekomendasi + 6 instruksi draf)
- [x] 6 baris draft normatif dipertahankan di I
- [x] Skrip `--target K4`; applier HITL mendukung `PINDAH_K4`
- [x] Regenerasi matriks + HTML + publikasi + arsip
- [x] Gate 778 · tes 33 · ruff · PII

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Data | ✅ | I 97 · II 224 · K1 75 · K2 182 · K3 99 · K4 101 = 778 |
| Ledger | ✅ | task-256: 32 `PINDAH_K2` · 6 `PERTAHANKAN_I` · 1 `PINDAH_K4`; task-259: 4 |
| Rendering | ✅ | `/arsip/` Bagian I 97 ID; 30 badge rekomendasi + 6 badge instruksi di K2 |
| Tests | ✅ | pytest 33 passed · ruff bersih |
| Kanal | ✅ | PII 0 · sha256 manifest disegarkan |

## Blockers
None.

## Next Steps
1. Telaah lanjutan 6 baris draft normatif yang dipertahankan
   (`08-007`, `08-015`, `10-001`, `KL-05-001`, `KL-05-002`, `KL-05-003`).
2. Perbaiki klasifikator: lepas label `**…:**` sebelum cek cue, bedakan instruksi draf,
   dan tambahkan cek restatement terhadap `naskah_asli` — **selesai di TASK-260**
   (45 tes passed; dry-run: 3 kandidat K2, 1 restatement, 42 usul label, 18 ambigu).
3. Terapkan pola audit yang sama pada blok sumber lain yang masih menyisakan baris di I.
