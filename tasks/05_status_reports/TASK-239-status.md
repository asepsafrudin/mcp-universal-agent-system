# TASK-239 Status

**Task:** [Rencana Renderer K1 Matriks 6 Kolom](../01_active/TASK-239-rencana-renderer-k1-matriks-6-kolom.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: ACTIVE — semua fase selesai, terbit; menunggu verifikasi visual owner

## Progress Checklist
- [x] Audit tampilan K1 (75 kartu) + kuantifikasi field hilang
- [x] Uji kelayakan join baseline (bidang 74/75; sub-bidang tidak layak)
- [x] Task + rencana fase F1–F4 disusun
- [x] 239-F1 Kontrak kolom + aturan lokus/inferensi — disetujui owner (4 keputusan)
- [x] 239-F2 Join baseline + penanda tingkat kewenangan
- [x] 239-F3 Renderer tabel 6 kolom tanpa pemotongan
- [x] 239-F4 Gate 75 baris + regresi 778 — G1–G8 lulus; terbit 2026-10-21 09:15

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | Generator: `k1_table` 5 kolom, `k1_lokus` (badge tipe), `k1_eksisting_cell`, `k1_pertimbangan_cell` (substansi unik + kolom asli); `k1_kajian_cell` dihapus; renderer CSS 5 kolom + responsif/print |
| Tests | ✅ | pytest `workspace/evaluasi-uu23-2014/tests` → 30 passed; gate G1–G12 lulus (`storage/reports/task-239-gate-k1.md`); ruff bersih |
| Docs | ✅ | Kontrak kolom: `workspace/evaluasi-uu23-2014/docs/239-F1-kontrak-kolom-k1.md` |

## Blockers
None — publikasi selesai; tinggal verifikasi visual owner.

## Next Steps
1. Owner membuka `http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html#bagian-k1-kajian-eksplisit`.
2. Jika tampilan disetujui, TASK-239 dapat dipindah ke `tasks/02_completed/`.
3. (Opsional) force-add generator/tests karena `workspace/` di-ignore git.
