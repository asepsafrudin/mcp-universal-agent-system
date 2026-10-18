# TASK-212 Status

**Task:** [TASK-212: Investigasi & Remediasi Record Ganda pada Dataset Atomik SARM (KL-17 & KL-26)](../02_completed/TASK-212-investigasi-record-ganda-dataset-atomik.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED

## Progress Checklist
- [x] Fase A — Investigasi akar record ganda (read-only)
- [x] Fase B — Dedup deterministik + re-baseline + penyegaran turunan

## Akar & perbaikan

- **Akar:** `build()` fallback mengiterasi `atomize + narrative` tanpa dedup; `KL-17`/`KL-26` ada di kedua daftar → pass kedua menerbitkan ID baru.
- **Fix:** `fallback_files = list(dict.fromkeys(out["atomize"] + out["narrative"]))` (kedua fallback).

## Bukti eksekusi

| Item | Hasil |
| :--- | :--- |
| Kontrol determinisme | squad2/5 identik; squad3 **−3**, squad4 **−11**, **0 added/changed** |
| Container berubah | hanya `SARM_KL_17_Bappenas_clean.md` & `SARM_KL_26_Kemenekraf_clean.md` |
| Master | **839 → 825** (`added=0`, `removed=14`, `changed existing=0`) |
| Target | **445 BATANG_TUBUH · 297 LAMPIRAN_URUSAN · 83 KAJIAN_NARATIF** |
| Lint kanonik | **825 LOLOS** (exit 0) |
| Auditor duplikat | `audit_record_ganda.py` → **0 grup · 0 risiko laten · exit 0** |
| Baseline PG | `uu23_lampiran_kewenangan` **492 · 164/164/164** |
| Manifest | **44 dok · 825 rec · 297 lampiran** · `tak_terpetakan=0` · `nol_butir=1` |
| Snapshot | `stage_inputs.py` → **COPY 8 · SKIP 63 · ABSEN 0** |
| Kanal publik | redline MD/HTML **825 butir**; `public/manifest.json` + index; arsip `serve/` :8085; 43 halaman dokumen (KL-17=11, KL-26=3) |
| Keputusan | `docs/keputusan.md` **#27** |

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `atomize_saran_kl_squad2.py` (fix), `audit_record_ganda.py` (gate generator), `ruff` bersih |
| Data | ✅ | Diff terbatas 14 record; indeks & manifest sinkron |
| Tests | ✅ | `pytest tests/test_task_health.py tests/test_tasks_manifest.py` → 9 passed |
| Gate | ✅ | `make tasks-check` & `make lint` hijau |

## Blockers
None.
