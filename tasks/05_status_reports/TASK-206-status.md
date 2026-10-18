# TASK-206 Status

**Task:** [TASK-206: Remediasi Konformansi Atomik Ekstraksi Kewenangan UU 23/2014 (Gerbang Ketat ≥ 0.90)](../04_backlog/TASK-206-remediasi-konformansi-atomik-uu23.md)  
**Status:** BACKLOG — Fase 1 selesai; **tahanan Fase 5 dilepas (#29)**  
**Last Updated:** 2026-10-17  
**Updated By:** agent

> **Provenance:** berkas ini dibuat 2026-10-17 karena status report untuk task ini belum pernah ada.
> Seluruh isinya **diturunkan dari berkas task** (../04_backlog/TASK-206-remediasi-konformansi-atomik-uu23.md) — status dan checklist bukan penilaian baru,
> dan tidak ada klaim verifikasi yang ditambahkan di sini.

---

## Current Status: BACKLOG — Fase 1 selesai; Fase 5 dapat dimulai

## Progress Checklist
Checklist lengkap ada di berkas task. Rekap per bagian:

- Fase 1 — Audit Klasifikasi Sumber `kewenangan_*` (read-only): **2/2 selesai**
- Fase 2 — Normalisasi Placeholder & Penanganan Sel Kosong (mutasi dataset): 0/3 selesai
- Fase 3 — Mitigasi Level Drift & Bucket `tingkat_tidak_spesifik` (mutasi dataset + skema): 0/3 selesai
- Fase 4 — Sinkronisasi Baseline JSON ↔ PostgreSQL (mutasi DB/baseline): 0/2 selesai
- Fase 5 — Re-run Audit Gerbang & Laporan **(tahanan dilepas #29)**: 0/3 selesai
- 5. Acceptance Criteria (Definisi Selesai): 1/7 selesai
- 6. Subtasks: 1/5 selesai (`TASK-206-A` selesai)

## Verification
- **Fase 1 ✅** — `scripts/classify_kewenangan_sources.py` + `storage/reports/klasifikasi_sumber_kewenangan_uu23.{json,md}`;
  klasifikasi **891 sel** = 61/42/271/182/48/287; proyeksi 140 → 74 / 56,8%. Read-only.
- **Tahanan Fase 5 dilepas** — TASK-207 selesai; gate M2 LULUS (quote-fidelity 100,0%, 75/75;
  terburuk 97,3%). Lihat [`docs/keputusan-gerbang-m2.md`](../../workspace/evaluasi-uu23-2014/docs/keputusan-gerbang-m2.md).

## Blockers
None (tahanan Fase 5 sudah dilepas).

## Next Steps
1. Fase 5 dapat dijalankan dengan metrik M2; atau
2. Lanjutkan Fase 2–4 untuk higiene data (placeholder, drift, sinkronisasi JSON↔PG).
3. Bila gate tetap lulus → ajukan task implementasi model komparasi 3-tingkat.
