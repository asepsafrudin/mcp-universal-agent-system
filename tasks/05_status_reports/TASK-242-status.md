# TASK-242 Status

**Task:** [Matriks K4 5 Kolom](../01_active/TASK-242-matriks-k4-5-kolom.md)
**Last Updated:** 2026-10-21
**Updated By:** agent

---

## Current Status: ACTIVE — terbit; menunggu verifikasi visual owner

## Progress Checklist
- [x] Profil data K4 (124 baris)
- [x] Renderer 5 kolom via `kajian_table` + `k4_content_cell`
- [x] Perbaikan label `RELOKASI`
- [x] Bersihkan kode mati (`group_by_lokus`, `badge_cell`, `kajian_cell`, dll.)
- [x] Gate + publikasi

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `k4_table`, `k4_content_cell`, `TIPE_AKSI["RELOKASI"]`; K1–K4 memakai `kajian_table`/`k1_table` |
| Tests | ✅ | pytest 33 passed · ruff bersih · gate G1–G10 (`storage/reports/task-242-gate-k4.md`) |
| Docs | ✅ | TASK-242 + laporan gate |

## Blockers
None.

## Next Steps
1. Owner membuka `#bagian-k4-status-tindak-lanjut`.
2. Seluruh K1–K4 kini konsisten; kandidat lanjutan: audit 48 baris K4 tanpa naskah eksisting (45 tanpa lokus + 3 bidang tak terpetakan).
