# TASK-147: Complete Orchestrator Workflow TODOs (Architect/Backend/Frontend/QA)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #5 (HIGH):** File `servers/orchestrator/workflows/fullstack_graph.py` mengandung **9 TODO markers** untuk role agents yang belum diimplementasi:
- **Architect** (system design)
- **Backend** (API/server implementation)
- **Frontend** (UI/UX implementation)
- **QA** (testing & validation)

Sebagian workflow nodes adalah **placeholder** yang hanya return `{"status": "not_implemented"}`. Ini membuat klaim "full-stack orchestrator" di README misleading.

## Dampak

- ❌ Real workflow execution tidak terjadi — hanya mock pass-through
- ❌ Klaim fitur di README tidak sesuai implementasi
- ❌ User expectations mismatch → trust issue
- ❌ TODO rot (TODO yang tidak pernah selesai)

## Acceptance Criteria

- [ ] **WAJIB** baca `servers/orchestrator/workflows/fullstack_graph.py` via `semantic_analyze_file`
- [ ] Setiap TODO di-replace dengan implementation nyata, ATAU explicit error raise
- [ ] **TIDAK BOLEH** silent return `{"status": "not_implemented"}` — ganti dengan `raise NotImplementedError` atau implement real
- [ ] Minimal viable implementation untuk tiap role:
  - **Architect:** Use LLM (GPT/Claude/Gemini) untuk system design suggestions
  - **Backend:** Generate code skeleton via LLM
  - **Frontend:** Generate UI mockup (HTML/React) via LLM
  - **QA:** Generate test cases via LLM
- [ ] Tambahkan integration test: end-to-end workflow run dengan mock LLM
- [ ] Update `README.md`: klaim fitur harus match implementasi
- [ ] Push commit: `feat: complete orchestrator workflow roles (TASK-147)`

## Subtasks

- [ ] **147-A:** Inventory semua TODO di `fullstack_graph.py` (9 total)
- [ ] **147-B:** Implement Architect node (LLM-based system design)
- [ ] **147-C:** Implement Backend node (LLM-based code generation)
- [ ] **147-D:** Implement Frontend node (LLM-based UI generation)
- [ ] **147-E:** Implement QA node (LLM-based test generation)
- [ ] **147-F:** Tambah integration test e2e dengan mock LLM
- [ ] **147-G:** Update README klaim fitur
- [ ] **147-H:** Update TASKS.md (existing) — remove "TODO" entries

## Dependensi

- **Depends on:** TASK-143 (silent mock fallback harus fixed dulu — kalau tidak, refactor ini meaningless)
- **Blocks:** Production adoption orchestrator
- **Related:** `servers/orchestrator/main.py`, `servers/orchestrator/workflows/`

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| LLM-based nodes lambat (network round-trip) | Tambahkan caching layer untuk repeated prompts |
| LLM hallucination → generated code invalid | Validation step sebelum return ke user |
| Biaya API tinggi | Rate limit per user, batching |
| Integration test brittle (mock LLM) | Pakai deterministic mock dengan seed |

## Pola Implementasi (Template untuk Semua Role)

```python
async def architect_node(state: WorkflowState) -> WorkflowState:
    """LLM-based system design suggestions."""
    if not settings.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY required for Architect node")
    try:
        client = OpenAI(api_key=settings.LLM_API_KEY)
        response = await client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "system", "content": "You are a software architect..."},
                      {"role": "user", "content": state.requirements}]
        )
        state.design = response.choices[0].message.content
        return state
    except Exception as e:
        logger.error(f"Architect node failed: {e}")
        raise  # TASK-143: fail-fast, bukan silent fallback
```

## Catatan untuk Agent

- File target: `servers/orchestrator/workflows/fullstack_graph.py`
- **WAJIB** konsisten dengan TASK-143 (fail-fast pattern)
- LLM provider flexibility: dukung OpenAI, Anthropic, Gemini (lihat `shared/`)
- Integration test: `tests/test_orchestrator_fullstack.py`
- **BESAR task** — mungkin butuh breakdown lanjutan setelah diskusi user

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #5 |
