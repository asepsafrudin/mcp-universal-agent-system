# TASK-172: Wiring `FullstackAgenticWorkflow` ke Registry MCP + E2E Test

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`servers/orchestrator/workflows/fullstack_graph.py` mendefinisikan state machine `ARCHITECT → BACKEND → FRONTEND → QA → DONE` dengan agen `smolagents` di `fullstack_agents.py` dan tool binding di `tool_bindings.py`. Namun workflow ini **diekspor saja**; tidak ada `@register_tool`/entrypoint MCP yang memanggilnya, dan **tidak ada e2e test**. Akibatnya "full-stack orchestrator" hanya ada di kode, tak dapat dipakai lewat MCP, dan tak tervalidasi.

> Catatan drift: `TASK-147` & `AUDIT-REPORT-...by-kimi` menyebut berkas ini berisi 9 TODO & placeholder `not_implemented` — itu warisan lineage eksternal. Berkas saat ini **tidak** mengandung TODO tersebut. Task ini fokus **wiring + test**, bukan menulis ulang node. **Drift TASK-147 kini ditutup** (lihat TASK-147 → COMPLETED).

## Dampak

- ❌ Fitur fullstack tak dapat dijangkau klien MCP.
- ❌ Tanpa e2e test, klaim "full-stack orchestrator" tak tervalidasi.

## Acceptance Criteria

- [x] Tool `fullstack_run` terdaftar via `@registry.register(category="code")` dan ter-expose ke MCP.
- [x] Registrasi via **auto-discovery** (tanpa entri `core/bootstrap.py`) — terverifikasi `registry.get_tool("fullstack_run")`.
- [x] Kontrak input: `task_description`, `hitl_enabled`, `dry_run` (workspace tetap = WORKSPACE_ROOT).
- [x] E2E test deterministik: agen-kunci (`create_*_agent`) dipatch dengan fake deterministik; seluruh fase dijalankan & di-assert (6/6).
- [x] Integrasi tool eksekusi Wave 1 (`run_tests`) ke fase QA: binding di `tool_bindings.py`, dipakai QA agent (`fullstack_agents.py`) + prompt graph; fallback `run_sandbox_command`.
- [x] `semif_validation_gate()` terbukti menolak blueprint pendek/placeholder (test).
- [x] Docstring tool diperbarui; **entri drift TASK-147/AUDIT ditutup** (TASK-147 → COMPLETED).
- [x] Konsisten dengan pola fail-fast: `unavailable`/`rejected`/`error` eksplisit (tanpa silent success).

## Catatan Implementasi (deviasi jujur)

- "Mock LLM" diimplementasikan sebagai **patch pada factory agen** (bukan model LLM palsu) → deterministik, tanpa jaringan.
- Registrasi lewat auto-discovery `execution/tools/` (bukan bootstrap).
- Integrasi `run_tests` dilakukan sebagai binding smolagents (`@tool run_tests`) yang mendelegasikan ke tool MCP Wave 1 (`execution/tools/test_runner_tools.py`).

## Subtasks

- [x] 172-A: Inventarisasi API `FullstackAgenticWorkflow`/`fullstack_agents`/`tool_bindings`.
- [x] 172-B: Buat wrapper tool `fullstack_run` + registrasi (auto-discovery).
- [x] 172-C: Tulis e2e test deterministik (`tests/test_orchestrator_fullstack.py`).
- [x] 172-D: Sinkronkan dokumentasi; tutup drift TASK-147/AUDIT.
- [x] 172-E: Integrasi `run_tests` ke QA + verifikasi smoke registry.

## Dependensi

- Depends on: TASK-165 (tanpa fallback palsu), TASK-173 (dependensi terpasang)
- Related: TASK-147 (parent klaim lama — kini ditutup), TASK-143 (fail-fast), TASK-167/168/169 (perkakas fase)
- Blocks: Adopsi produksi workflow fullstack

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| E2E test rawan (bergantung LLM jaringan) | Mock LLM deterministik ber-seed; tanpa panggilan jaringan pada CI |
| Beban fase besar / lambat | Sediakan `dry_run` + timeout per fase |
| Drift dokumentasi berulang | Satu sumber kebenaran: deskripsi tool + test sebagai kontrak |

## Catatan untuk Agent

- File target: `servers/orchestrator/workflows/*`, `core/bootstrap.py`, `tests/test_orchestrator_fullstack.py`.
- **WAJIB** baca via `semantic_analyze_file` sebelum memodifikasi berkas >100 baris (aturan template).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G7) |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi `execution/tools/fullstack_tools.py` (`fullstack_run`) + e2e test deterministik (5/5). Auto-discovery; item lanjutan (integrasi run_tests ke QA, drift TASK-147) dicatat. Bukti: `tasks/05_status_reports/TASK-172-status.md` |
| 2026-10-13 | COMPLETED | Command Code Agent | 172-D/172-E tuntas: binding `run_tests` di QA (tool_bindings + fullstack_agents + prompt graph); drift TASK-147 ditutup. E2E 6/6. |
