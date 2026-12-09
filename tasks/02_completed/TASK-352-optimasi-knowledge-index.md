# TASK-352: Optimasi Knowledge Index — Report v2, Manifest Incremental, Idempotensi, Ambang Anomali, Audit

**Dibuat:** 2026-12-08
**Status:** SELESAI — Fase A–E merged via PR #7 (`6c57296d`); Fase F dipisah ke TASK-353
**Priority:** HIGH
**Assignee:** Cline IDE Agent
**Terkait:** TASK-344 (namespace korpus), TASK-353 (remediasi artefak build), `docs/04-operations/12-namespace-korpus-knowledge.md`
**Sumber pekerjaan:** `storage/reports/laporan-lengkap-knowledge-index-20261208.md` (Quick Wins §6 butir 1–5)

---

## 1. Latar

Laporan 3 periode (04–07 Dec 2026) menunjukkan `PASS 9/9`, `0 error`, dan total chunk
`33.864 → 34.168 → 43.261` (durasi 63 → 4 → 89 menit). Laporan menyimpulkan **kemajuan**,
tetapi menandai tiga hal yang belum terbukti:

1. lonjakan `puu:sipdades:app` **+8.554** chunk belum dijelaskan;
2. idempotensi hanya *terindikasi* pada 6 korpus stabil, belum diuji;
3. laporan JSON tidak memuat perubahan sumber, mode scan, delta, atau config hash.

## 2. Temuan terukur saat implementasi (8 Des 2026, read-only)

| Temuan | Bukti |
|---|---|
| **Penyebab +8.554 = artefak build `.next`** | `.next/server` 6.817 + `.next/static` 1.128 + sisanya = **8.103 chunk (81,5%)** dari 411 berkas; `.next` = 32 MB; `discover_files` hanya mengecualikan `dist`/`build`, **bukan** `.next`. Sisa korpus nyata hanya **1.839 chunk** |
| Lonjakan = cakupan scan, bukan dokumen baru | 06 Dec: `files_scanned=105` → 1.388 chunk; 07 Dec: `533` file → 9.942 |
| Bukan duplikasi | fingerprint `(project, file_path, chunk_index)` duplikat = **0**; isi identik 11,4% (sipdades), 3,3% (ghs) |
| `ghs:keuangan:app` +536/+839 wajar | `backend/app` 1.249 · `tests` 732 · `scripts/migrations` 352 chunk / 245 berkas |
| `totals.chunks` bukan total index | 43.261 = Σ 9 korpus terpilih; DB nyata **50.813** (14 namespace) |
| Tidak ada pembersihan chunk berkas terhapus | hanya ada `forget_project()`; tidak ada mekanisme prune |

## 3. Fase & status

### Fase A — Report JSON v2 (aditif) — SELESAI
`scripts/ops/index_knowledge_corpora.py` + `servers/knowledge/tools/database.py`.

- Field baru: `report_version`, `run_id`, `scan_mode`, `chunk_config`/`chunk_config_hash`,
  `source_commit`/`dirty`, `files_new/changed/unchanged/skipped_other`,
  `deleted_files_count`/`deleted_files`, `previous_chunk_count`, `chunk_delta`,
  `embedding_delta`, `duration_breakdown`, `idempotency_check`, `totals.db_total_chunks`.
- `chunk_delta` = selisih `get_stats()` sebelum vs sesudah run (deterministik).
- **AC:** test `tests/test_knowledge_index_report_v2.py`; `build_message()` diuji untuk
  report v1 **dan** v2 di `tests/test_nightly_knowledge_index_wa.py`.

### Fase B — Manifest incremental formal — SELESAI
`database.py`: kolom aditif `mtime`, `chunk_config_hash`; skip hanya bila isi **dan**
konfigurasi chunk sama; klasifikasi `new/changed/forced/unchanged`; guard
`path_collision`; `find_deleted_files()`, `scan_manifest()`, `prune_deleted_files()`
(dry-run default + manifest + abort `EMPTY_MANIFEST`/`TARGET_STILL_EXISTS` + verifikasi
non-kosong). CLI: `--prune-deleted` / `--apply-prune`.

- **AC:** `servers/tests/test_knowledge_incremental_manifest.py` (9 tes).

### Fase C — Tes idempotensi dua run — SELESAI
Dua run berurutan tanpa perubahan sumber (embedding fake, DB tmp): `chunk_count` identik,
`chunk_delta == 0`, `idempotency_check == "pass"`, `< 30` detik.

- **AC:** `tests/test_knowledge_index_report_v2.py::test_dua_run_berurutan_idempoten`.

### Fase D — Ambang anomali + alert — SELESAI
`config/knowledge-namespaces.json` (`anomaly_thresholds`, v1.1.0) +
`servers/knowledge/namespace.py` (`anomaly_thresholds()`, `absolute_threshold()`,
`is_anomaly()`, validasi + fallback) + report (`anomaly`, `anomalies`) + pesan WA
(maks 2 baris tambahan).

- **AC:** `tests/test_knowledge_index_anomaly.py` (batas absolut/relatif, config rusak).

### Fase E — Audit dua korpus — SELESAI
`scripts/ops/audit_knowledge_index.py` (read-only `mode=ro` + `PRAGMA query_only=1`) →
`storage/reports/knowledge-index-audit-20261208.md` + `.json`.

- **AC:** skrip menolak menulis ke DB; angka reprodusibel; **tanpa** mutasi produksi
  (diverifikasi: total chunk tetap 50.813 sebelum/sesudah audit).

### Fase F — Remediasi artefak build — DIPISAH
Lihat **TASK-353**. Perlu backup DB + manifest prune + `--apply` eksplisit karena
menghapus ±7.945 chunk stale dari index produksi.

## 4. Definition of Done

- [x] Fase A–E lulus AC, satu commit atomik per fase.
- [x] Tes baru: report v2, manifest incremental, idempotensi 2-run, ambang anomali.
- [x] `docs/04-operations/12-namespace-korpus-knowledge.md` §8.1–§8.4 diperbarui.
- [x] Jejak artefak: TASK-352 + TASK-353 + `sync_tasks_manifest.py`.
- [x] `make gate` exit 0 (1236 passed, 4 skipped) & `make pr-gate PR=7` **LULUS**;
      PR #7 di-merge fast-forward (rebase) → `6c57296d`.

## 5. Catatan utang teknis (dicatat, belum diubah)

- `indexed_files.file_path` masih `UNIQUE` **global**; manifest per-`project` idealnya
  memakai `UNIQUE(project, file_path)`. Perubahan ini menuntut rebuild tabel 250 MB →
  dijadwalkan terpisah dengan backup + manifest.
- `totals.chunks` dipertahankan demi kompatibilitas; konsumen baru wajib memakai
  `totals.db_total_chunks`.
