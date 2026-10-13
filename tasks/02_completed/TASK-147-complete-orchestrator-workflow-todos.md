# TASK-147: Complete Orchestrator Workflow TODOs (Architect/Backend/Frontend/QA)

**Dibuat:** 2026-09-29  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

> **Rekonsiliasi drift (2026-10-13):** Premis task ini — "9 TODO markers & node placeholder `{"status": "not_implemented"}` di `servers/orchestrator/workflows/fullstack_graph.py`" — berasal dari lineage eksternal ("by-kimi") dan **sudah tidak berlaku**. Berkas saat ini **tidak** memuat TODO/placeholder: state machine `ARCHITECT → BACKEND → FRONTEND → QA` diimplementasikan penuh via agen `smolagents` (`fullstack_agents.py`) + tool MCP `fullstack_run` (TASK-172). Item integrasi QA (`run_tests`) juga dituntaskan (TASK-172/172-D). Drift ditutup di sini.

**Finding #5 (HIGH, historis):** File `servers/orchestrator/workflows/fullstack_graph.py` dilaporkan mengandung 9 TODO markers untuk role agents (Architect/Backend/Frontend/QA). Sebagian node diklaim placeholder yang hanya return `{"status": "not_implemented"}`.

## Dampak

- ❌ Real workflow execution tidak terjadi (klaim historis)
- ❌ Klaim fitur di README tidak sesuai implementasi
- ❌ TODO rot

## Acceptance Criteria

- [x] 9 TODO/placeholder → **tidak ada lagi** (verifikasi: `fullstack_graph.py` tanpa `TODO`/`not_implemented`).
- [x] Node roles diimplementasikan nyata via agen smolagents (`servers/orchestrator/workflows/fullstack_agents.py`).
- [x] Tidak ada silent return `{"status": "not_implemented"}` — konsisten pola fail-fast (TASK-143).
- [x] Minimal viable implementation tiap role: Architect/Backend/Frontend/QA (smolagents agents).
- [x] Integration test e2e dengan "mock LLM" deterministik: `tests/test_orchestrator_fullstack.py` (6 test).
- [x] Fase QA memakai tool Wave 1 `run_tests` (TASK-172/172-D), fallback `run_sandbox_command`.
- [~] Update `README.md` klaim fitur — direkonsiliasi via dokumen epik/status (bukan diubah di sini).

## Catatan Rekonsiliasi

- Drift ditemukan oleh audit Epic TASK-164 (temuan G7) dan dicatat di `TASK-172` sebagai "catatan drift": berkas tidak mengandung TODO; fokus task berpindah ke **wiring + test**.
- Penutupan drift ini = pemindahan `04_backlog → 02_completed` + status `COMPLETED`, agar peta task tidak lagi memuat klaim usang.

## Subtasks

- [x] 147-A: Inventory TODO di `fullstack_graph.py` (verifikasi: **0 TODO** saat ini).
- [x] 147-B: Architect node (design) — diimplementasikan via smolagents.
- [x] 147-C: Backend node — idem.
- [x] 147-D: Frontend node — idem.
- [x] 147-E: QA node — idem + `run_tests`.
- [x] 147-F: Integration test e2e (`tests/test_orchestrator_fullstack.py`).
- [~] 147-G: Update README klaim fitur (direkonsiliasi via dokumen).
- [x] 147-H: Tidak ada lagi entri "TODO" pada berkas workflow.

## Dependensi

- **Depends on:** TASK-143 (fail-fast) — **selesai**.
- **Blocks:** Production adoption orchestrator.
- **Related:** TASK-172 (wiring MCP + e2e), `servers/orchestrator/main.py`.

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Drift dokumentasi berulang | Satu sumber kebenaran: deskripsi tool + test sebagai kontrak |
| E2E test brittle (mock LLM) | Patch factory agen (deterministik, tanpa jaringan) |

## Catatan untuk Agent

- File target: `servers/orchestrator/workflows/*`
- Konsisten dengan TASK-143 (fail-fast pattern).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #5 |
| 2026-10-13 | COMPLETED | Command Code Agent | **Drift ditutup**: berkas `fullstack_graph.py` tanpa TODO/placeholder; diimplementasikan via smolagents (TASK-164 wave / TASK-172). Fase QA kini memakai `run_tests`. Pindah ke `02_completed`. |
