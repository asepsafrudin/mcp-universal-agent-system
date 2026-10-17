# TASK-213 Status

**Task:** [TASK-213: Perbaikan Scanner `task_health.py` — `status_mismatch` Palsu & Regex AC Tanpa MULTILINE](../04_backlog/TASK-213-perbaikan-scanner-task-health.md)  
**Last Updated:** 2026-10-17 15:23  
**Updated By:** agent

---

## Current Status: BACKLOG

Temuan pre-existing terverifikasi; siap dieksekusi pada sesi lanjutan.

## Progress Checklist
- [x] Persiapan: task `04_backlog/TASK-213-…` + status report + reproduksi awal
- [ ] Fase A — Reproduksi 3 cacat + definisi perilaku benar (read-only)
- [ ] Fase B — Perbaikan scanner + `tests/test_task_health.py`

## Bukti awal (read-only)
`scripts/task_health.py`:
- `_check_status_file`: `re.search(r"## Current Status:\s*(.+)", …)` → `\s*` **melintasi newline** ⇒ menangkap baris berikutnya.
- `get_health_issues`: `normalize_status` **lokal naive** (`.strip().upper()`), bukan pemetaan ke `STATUS_*`.
- `_parse_task_file`: `re.findall(r"^- \[[ x]\] (.+)", …)` **tanpa `re.MULTILINE`** ⇒ AC selalu 0.

Dampak terukur: **159/159 task** melaporkan `status_mismatch` palsu (termasuk TASK-208/209/211/212); `missing_acceptance_criteria` juga massal. `task-manager.py audit` justru "No issues" ⇒ inkonsistensi antar-tool.

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum diperbaiki (`scripts/task_health.py`) |
| Tests | ⏳ | `tests/test_task_health.py` belum dibuat |
| Docs | ✅ | Task + status + reproduksi tercatat |

## Blockers
None (bukan blocker teknis; menunggu sesi eksekusi).

## Next Steps
1. Fase A: reproduksi + definisi perilaku benar (sudah sebagian di atas).
2. Fase B: satu `normalize_status` kanonik; regex status satu-baris; regex AC `re.MULTILINE`; tambah `tests/test_task_health.py`.
3. Verifikasi: target `status_mismatch 159 → 0`; mismatch nyata tetap terdeteksi; `make tasks-check` + audit hijau.
