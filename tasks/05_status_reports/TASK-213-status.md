# TASK-213 Status

**Task:** [TASK-213: Perbaikan Scanner `task_health.py` — `status_mismatch` Palsu & Regex AC Tanpa MULTILINE](../02_completed/TASK-213-perbaikan-scanner-task-health.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED

## Progress Checklist
- [x] Persiapan: task + status report + reproduksi awal
- [x] Fase A — Reproduksi 3 cacat + definisi perilaku benar (read-only)
- [x] Fase B — Perbaikan scanner + `tests/test_task_health.py`

## Perbaikan yang diterapkan (`scripts/task_health.py`)

| Cacat | Sebelum | Sesudah |
| :--- | :--- | :--- |
| Regex status file | `r"## Current Status:\\s*(.+)"` (double-escape di raw string ⇒ **tidak pernah match**) | `r"## Current Status:[ \t]*(.+)"` + fallback `## Status` + `**Status:**` (legacy) |
| Normalizer | definisi lokal naive `.strip().upper()` di `get_health_issues` | `normalize_status()` kanonik (konstanta `STATUS_*`, strip emoji & anotasi) |
| Regex AC | `re.findall(r"^- \[[ x]\] (.+)", ...)` tanpa flag | `re.MULTILINE` |

## Bukti (sebelum → sesudah)

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| `status_mismatch` | **162 / 162 task** | **0** |
| `missing_acceptance_criteria` | 162 | **5** (task yang memang tidak punya AC) |
| `tests/test_task_health.py` | belum ada | **6 passed** |
| `make tasks-check` | 3 passed | 3 passed |
| `task-manager.py audit` | 0 temuan | **0 temuan** |

Mismatch nyata tetap terdeteksi — dikunci oleh test negatif
(`test_real_mismatch_still_detected`). Sisa 5 `missing_acceptance_criteria`
(`TASK-109/136/137/181/196`) adalah true positive: berkas task-nya memang tanpa bullet AC.

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/task_health.py` — 3 perbaikan terfokus |
| Tests | ✅ | `pytest tests/test_task_health.py tests/test_tasks_manifest.py` → 9 passed |
| Gate | ✅ | `make tasks-check` hijau · `task-manager.py audit` 0 temuan |
| Docs | ✅ | Task diarsipkan ke `02_completed/`; manifest tersinkron |

## Blockers
None.
