# TASK-207 Status

**Task:** [TASK-207: Redefinisi Metrik Gerbang Konformansi Atomik (3 Kelas) — Lampiran UU 23/2014](../02_completed/TASK-207-redefinisi-metrik-gerbang-konformansi.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED — Fase 1–3 selesai

## Progress Checklist
- [x] Fase 1 — Definisi 3 kelas + peta aditif 891 + keputusan C1–C5
- [x] Fase 2 — Implementasi pelaporan per kelas (metrik lama dipertahankan)
- [x] Fase 3 — Laporan gerbang baru + keputusan go/no-go

## Keputusan final

| # | Keputusan |
| :-: | :--- |
| C1 | `KUTIPAN_SEBAGIAN` → **`VERBATIM_SEBAGIAN`** (sub-kelas `VERBATIM`, tetap denominator) |
| C2 | `TANPA_BASELINE` → **`USULAN_BARU`** |
| C3 | `PLACEHOLDER`/`KOSONG` → **coverage-only**, tanpa duplikasi |
| C4 | `TIDAK_BERUBAH` = carve-out **6 sel** (`TETAP_DIPERTAHANKAN` + penanda eksplisit) |
| C5 | Kelas **tidak disimpan** ke dataset |

Dokumen definisi: [`docs/definisi-metrik-gerbang-3-kelas.md`](../../workspace/evaluasi-uu23-2014/docs/definisi-metrik-gerbang-3-kelas.md).

## Baseline Fase 1 (master 825)

| Metrik | Nilai |
| :--- | ---: |
| Peta aditif | **891** = 61 + 42 + 182 + 271 + 6 + 42 + 287 |
| Denominator gate M2 | **75 atom** (41 `VERBATIM` + 33 `VERBATIM_SEBAGIAN` + 1 `TIDAK_BERUBAH`) |
| Quote-fidelity (gate) | **100,0%** (75/75) |
| Strict whole-cell (pendamping) | **56,0%** (42/75) |
| Manual review | `DAERAH-06-051`, `DAERAH-02-093` (masing-masing 23% token baseline hilang); bila gagal → 73/75 = **97,3%** |

## Implementasi Fase 2 (2026-10-17)

| Metrik | Nilai |
| :--- | ---: |
| Sumber klasifikasi tunggal | `classify_cell()` di `audit_atom_lampiran_uu23.py`, dipakai kedua skrip |
| Klasifikasi sel | **891/891** — `VERBATIM` 61 · `VERBATIM_SEBAGIAN` 42 · `TIDAK_BERUBAH` 6 · `USULAN_BARU` 453 · `COVERAGE` 329 |
| Denominator gerbang | **75 atom** (41 + 33 + 1 komparabel) |
| Gate M2 (quote-fidelity) | **100,0%** (75/75) — lulus target 0,90 |
| Strict whole-cell | **56,0%** (42/75) |
| `USULAN_BARU` | 140 atom · 453 sel (62 atom komparabel) |
| Coverage-only | 275 atom · 329 sel (`KOSONG` 287 · `PLACEHOLDER` 42) |
| Regresi metrik lama | **identik** — 30,7% (43/140) · 54,3% (76/140) · 140 atom |
| Regresi klasifikasi lama | **identik** — 61/42/271/182/48/287; proyeksi 140 → 74 / 56,8% |
| Lint | `ruff` bersih; `make lint` + `make tasks-check` hijau |

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `classify_cell()` + blok `metrik_gerbang_3_kelas`; read-only terhadap dataset |
| Data | ✅ | Tidak ada mutasi; master 825 / LAMPIRAN 297 / 492 atom |
| Docs | ✅ | Definisi + handoff + task + laporan audit + keputusan M2 diperbarui |
| Gate Fase 1 | ✅ | Total 891 utuh; C1–C5 eksplisit |
| Gate Fase 2 | ✅ | Skrip jalan; kedua metrik terbit; regresi identik; `ruff` bersih |
| Gate Fase 3 | ✅ | Laporan sebelum/sesudah + keputusan **GO** ([`keputusan-gerbang-m2.md`](../../workspace/evaluasi-uu23-2014/docs/keputusan-gerbang-m2.md)); keputusan **#29**; tahanan Fase 5 TASK-206 dilepas |
| `make gate` | ✅ | lint + 99 tests + 12 hook + 3 tasks + 5 global-rules |

## Blockers
None.

## Next Steps
1. Fase 5 TASK-206 dapat dijalankan dengan metrik M2 (tahanan sudah dilepas).
2. Tinjauan manual `DAERAH-06-051` & `DAERAH-02-093` sebelum model komparasi dibangun (skenario terburuk tetap 97,3%).
3. Ajukan task implementasi model komparasi 3-tingkat setelah Fase 5 selesai.
