# TASK-143: Fix Silent Dummy Mock Fallback di Orchestrator

**Dibuat:** 2026-09-29  
**Status:** BACKLOG (pola fail-fast sudah diimplementasi di **hub** `servers/orchestrator/` sebagai Phase 8 TASK-115; target asli = orkestrator repo publik kim — lihat catatan 2026-09-29)  
**Priority:** CRITICAL  
**Assignee:** TBD (claimed Cline IDE)  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #1 (CRITICAL):** Orchestrator server (`servers/orchestrator/main.py`) saat ini menggunakan pola **silent dummy mock fallback** — jika dependency (LLM provider, vector DB, model checkpoint) tidak tersedia, server tetap start dan jalan dengan mock object yang return string kosong / dict kosong. Ini menyebabkan **silent failure** dimana client tidak tahu mereka dapat hasil mock vs hasil real.

## Dampak

- **Data corruption risk:** Client percaya hasil mock adalah real, bikin keputusan salah
- **Debug nightmare:** Production issue tidak muncul sampai masalah besar terjadi
- **Security risk:** Attacker bisa exploit fallback untuk bypass logic
- **Compliance:** Audit trail tidak akurat (mock response masuk log)

## Acceptance Criteria

- [ ] **WAJIB** baca `servers/orchestrator/main.py` via `semantic_analyze_file` (Serena) sebelum edit
- [ ] Setiap fallback path **harus raise exception** (`RuntimeError`/`ImportError`/`ConfigurationError`) bukan return mock
- [ ] Tambahkan explicit `health_check` endpoint yang verify dependencies tersedia
- [ ] Tambahkan `preflight_check()` function yang dipanggil saat server start
- [ ] Jika dependency missing, server **exit non-zero** dengan error message jelas
- [ ] Tests baru: `tests/test_orchestrator_fallback.py` verifying error raised (bukan silent mock)
- [ ] Update dokumentasi: orchestrator sekarang **fail-fast** philosophy

## Subtasks

- [ ] **143-A:** Audit semua import + fallback di `servers/orchestrator/main.py`
- [ ] **143-B:** Replace dummy mock dengan explicit exception raise
- [ ] **143-C:** Implementasi `preflight_check()` di `shared/server_runner.py`
- [ ] **143-D:** Tambah `health_check` tool di orchestrator server
- [ ] **143-E:** Tests verifying fail-fast (dependency missing → exit code != 0)

## Dependensi

- **Depends on:** None
- **Blocks:** TASK-147 (workflow TODOs lebih aman kalau fail-fast sudah ada)
- **Related:** `shared/server_runner.py`, `servers/orchestrator/main.py`

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Breaking change untuk existing users | Tambah `ALLOW_MOCK_FALLBACK=1` env var untuk backward compat (default off) |
| False positive saat testing lokal | Tests boleh set env var, tapi production default off |
| Orchestrator tidak start di Docker | Update `docker-compose.yml` healthcheck untuk fail-fast exit |

## Catatan untuk Agent

- File target: `servers/orchestrator/main.py`, `shared/server_runner.py`
- Pattern fail-fast Pythonic: `raise RuntimeError("OpenAI API key required")` saat startup, bukan lazy fallback
- Referensi: lihat TASK-138 (sudah patch sandbox path) untuk contoh fail-fast pattern
- Workspace: `/tmp/mcp-audit-kimi/multiple-mcp-server-by-kimi` (re-clone jika perlu)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #1 |
| 2026-09-29 | PATTERN-PORTED | Cline IDE | Pola fail-fast TASK-143 diimplementasi di **hub** `servers/orchestrator/` (Phase 8, TASK-115-S): `executor.preflight()` saat startup, `ServerUnreachable` di-raise saat Decision Server tak terjangkau (tidak mengarang plan), `ORCH_REQUIRE_DEPS=1` → exit non-zero, `/health`+`/dependencies` laporkan dependensi, 17 test fail-fast. Target asli (repo publik kim) masih terbuka. |
