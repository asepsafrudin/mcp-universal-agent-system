# TASK-167: Tool `run_tests` (pytest/jest/npm test) untuk Runner MCP

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

Hub belum memiliki tool test-runner terdaftar; whitelist `run_shell` (`execution/tools/shell_tools.py`) tidak memuat `pytest`/`npm test`/`jest`. Akibatnya agen tidak dapat memvalidasi hasil kerjanya sendiri — langkah wajib dalam loop fullstack (QA). Task ini menambahkan tool `run_tests` yang aman (sandbox, timeout, tanpa `sudo`) dan mengembalikan hasil terstruktur.

## Dampak

- ❌ Agen mengubah kode tanpa dapat menjalankan test → regresi tidak terdeteksi.
- ❌ QA node pada `FullstackAgenticWorkflow` tidak punya perkakas nyata.

## Acceptance Criteria

- [x] Tool `run_tests` terdaftar via `@registry.register(category="code")`, ter-expose ke MCP (auto-discovery `execution/tools/`; smoke `registry.get_tool("run_tests")` OK).
- [x] Mendukung `pytest` (Python) & `npm test` (JS/TS), deteksi otomatis dari `pyproject.toml`/`pytest.ini`/`tests/`/`package.json` bila `framework="auto"`.
- [x] Eksekusi aman: subprocess **tanpa `shell=True`**, venv `.venv/bin/python`, `timeout`, larangan `sudo`, audit log.
- [x] Output **terstruktur**: `{status, framework, exit_code, passed, failed, errors, skipped, duration_ms, summary, stdout_tail}`.
- [x] Validator path sendiri: tolak path di luar `WORKSPACE_ROOT` & root-spill; `no_tests` bila tak ada konfigurasi test.
- [x] Unit + integrasi (repo mini): 5 test (pass, fail, tolak luar workspace, tolak root, tolak pola `sudo`).
- [x] Registrasi terverifikasi via auto-discovery (tanpa entri `core/bootstrap.py`).

## Catatan Implementasi (deviasi jujur)

- **Bukan `SandboxRunner`:** `SandboxRunner` hanya menjalankan skrip `.py`, bukan runner `pytest`/`npm`. `run_tests` memakai `subprocess` langsung dengan jaminan setara (tanpa shell, timeout, no-sudo, venv).
- **Cakupan path lebih luas** dari write-allowlist (`scripts/storage/scratch/brain`): validator `run_tests` mengizinkan seluruh `WORKSPACE_ROOT` (kecuali root-spill) karena test berada di `tests/`, `core/mcp-unified/tests/`, `servers/tests/`.

## Subtasks

- [x] 167-A: Rancang kontrak tool (input: `path`, `framework`, `pattern`, `timeout_seconds`).
- [x] 167-B: Implementasi runner + parser output pytest (`--tb=short -q`).
- [x] 167-C: Integrasi governance (`EnforcementMiddleware`: path validator, no-sudo, audit log).
- [x] 167-D: Registrasi (auto-discovery) + dokumentasi tool (docstring).
- [x] 167-E: Test unit & integrasi.

## Dependensi

- Depends on: None
- Related: TASK-149 (sandbox path hardening), TASK-150 (rate limit/circuit breaker), TASK-172
- Blocks: TASK-172 (QA node)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Test suite jangka panjang memblokir | Wajib `timeout`, proses dibunuh saat lewat batas |
| Output test sangat besar | Ambil `stdout_tail` + summary terstruktur, bukan seluruh output |
| Injeksi argumen shell | Tanpa `shell=True`; argumen sebagai list |

## Catatan untuk Agent

- Referensi pola sandbox: `core/mcp-unified/execution/sandbox_runner.py`, `execution/middleware.py`.
- **WAJIB** baca berkas target via `semantic_analyze_file` sebelum mengubah (aturan template).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G3) |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi `execution/tools/test_runner_tools.py` (`run_tests`): deteksi pytest/npm, subprocess aman, parser terstruktur, validator path. 5/5 test pass, ruff clean, tool terdaftar. Deviasi (bukan SandboxRunner; cakupan path WORKSPACE_ROOT) dicatat. Bukti: `tasks/05_status_reports/TASK-167-status.md` |
