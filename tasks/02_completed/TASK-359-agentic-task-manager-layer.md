# TASK-359: Implementasi Lapisan Agentic Task Manager (Proposal #29 Fase 1-3)

**Dibuat:** 2026-12-16  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** aseps / Antigravity

---

## Deskripsi

Membangun lapisan **Agentic Task Manager** di atas `mcp-orchestrator-server` (`:8010`) dan `services/ai-orchestrator` (`:8001`) sesuai [Proposal #29](../../docs/09-proposals/29-agentic-task-manager-layer.md), mencakup siklus penuh dari gagasan (*Stage 0*), *grounding*, *autonomous controlling process* (*closed-loop* & *suspended/resume*), *multi-tasking* terkontrol, hingga *HITL Control Plane* di `127.0.0.1:8112`.

## Acceptance Criteria

- [x] Skema PostgreSQL (`tm_*`) dan SQLite terisolasi di `apps/task_manager/schema.sql` & `store.py`, tanpa memakai namespace `default`.
- [x] Modul *Idea Capture*, *Grounding* (ke `knowledge`, `memory`, `skills`, `decision`), *Goal Decomposer*, dan *HITL Approval Gate*.
- [x] *Closed-Loop Controller* dengan batas konkurensi per kategori, *dependency resolver*, *priority preemption*, *suspended/event-driven resume*, dan *crash recovery*.
- [x] 6 kontrak tool MCP tipis (`goal_capture`, `goal_plan`, `task_list`, `task_approve`, `goal_dispatch`, `task_resume`) terdaftar di `servers/orchestrator` dan `config/modular-servers.json` (`expected_tools: 11`).
- [x] Control Plane FastAPI + Web Task Board UI (`127.0.0.1:8112`) terdaftar di `config/port-registry.json` + `AntiBloatNotifier`.
- [x] Seluruh unit test (`apps/task_manager/tests/`), `make lint`, dan `make contract-check` hijau.

## Subtasks

- [x] 359-A: Fase 1 — Persistensi `apps/task_manager/`, *Idea Capture & Grounding*, dan 4 tool MCP awal.
- [x] 359-B: Fase 2 — `ClosedLoopController`, `ConcurrencyLimits`, `OrchestratorHTTPDispatcher`, *suspend/resume*, *crash recovery*, dan 2 tool MCP lanjutan.
- [x] 359-C: Fase 3 — Control Plane API (`api.py`), Web Task Board (`board.html`), `AntiBloatNotifier`, dan registrasi port `8112`.

## Dependensi

- Depends on: TASK-358
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Konflik state dengan `apps/scheduler` atau `mcp-ula-server` | Memakai prefix tabel `tm_*` terpisah dan tidak mengubah tabel `scheduler_*` / `ula_*`. |
| Spam notifikasi WhatsApp dari perubahan status | `AntiBloatNotifier` memfilter hanya event kritis (`approval_needed`, `goal_completed`, `goal_failed`) dengan deduplikasi serta default `TASK_MANAGER_NOTIFY_ENABLED=0`. |

## Catatan

Commit implementasi: `6896ab99`, `0910251c`, `985cc424`. Verifikasi: 12 passed di `apps/task_manager/tests/`, `make lint` hijau, `make contract-check` 24 passed.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-16 | COMPLETED | aseps/Antigravity | Fase 1-3 selesai dan diverifikasi |
