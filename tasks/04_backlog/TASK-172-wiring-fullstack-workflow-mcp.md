# TASK-172: Wiring `FullstackAgenticWorkflow` ke Registry MCP + E2E Test

**Dibuat:** 2026-10-12
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`servers/orchestrator/workflows/fullstack_graph.py` mendefinisikan state machine `ARCHITECT → BACKEND → FRONTEND → QA → DONE` dengan agen `smolagents` di `fullstack_agents.py` dan tool binding di `tool_bindings.py`. Namun workflow ini **diekspor saja**; tidak ada `@register_tool`/entrypoint MCP yang memanggilnya, dan **tidak ada e2e test**. Akibatnya "full-stack orchestrator" hanya ada di kode, tak dapat dipakai lewat MCP, dan tak tervalidasi.

> Catatan drift: `TASK-147` & `AUDIT-REPORT-...by-kimi` menyebut berkas ini berisi 9 TODO & placeholder `not_implemented` — itu warisan lineage eksternal. Berkas saat ini **tidak** mengandung TODO tersebut. Task ini fokus **wiring + test**, bukan menulis ulang node.

## Dampak

- ❌ Fitur fullstack tak dapat dijangkau klien MCP.
- ❌ Tanpa e2e test, klaim "full-stack orchestrator" tak tervalidasi.

## Acceptance Criteria

- [ ] Tool `fullstack_run` (nama final bebas, konsisten) terdaftar via `@registry.register` dan ter-expose ke MCP.
- [ ] Bootstrap memuat tool workflow (pola `try/except → logger.warning` yang konsisten).
- [ ] Kontrak input jelas: `requirements`/`blueprint`, `workspace_path`, `phases`, `dry_run`.
- [ ] E2E test deterministik dengan **mock LLM** (seed tetap): menjalankan seluruh fase dan meng-assert transisi state & artefak per fase.
- [ ] Memakai tool eksekusi Wave 1 (mis. `run_tests`/`write_workspace_file`) dengan benar pada fase yang relevan.
- [ ] `semif_validation_gate()` terbukti menolak blueprint placeholder/terlalu pendek (test).
- [ ] Update dokumentasi agar klaim match implementasi (hilangkan drift TASK-147/AUDIT).
- [ ] Konsisten dengan pola fail-fast TASK-143 (tanpa silent success).

## Subtasks

- [ ] 172-A: Inventarisasi API `FullstackAgenticWorkflow`/`fullstack_agents`/`tool_bindings`.
- [ ] 172-B: Buat wrapper tool `fullstack_run` + registrasi + bootstrap.
- [ ] 172-C: Tulis e2e test dengan mock LLM deterministik (`tests/test_orchestrator_fullstack.py`).
- [ ] 172-D: Sinkronkan dokumentasi & tutup entri drift.
- [ ] 172-E: Verifikasi manual via MCP client (list_tools + call).

## Dependensi

- Depends on: TASK-165 (tanpa fallback palsu), TASK-173 (dependensi terpasang)
- Related: TASK-147 (parent klaim lama), TASK-143 (fail-fast), TASK-167/168/169 (perkakas fase)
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
