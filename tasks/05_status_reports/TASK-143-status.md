# TASK-143 Status

**Task:** [Remove Silent Dummy Mock Fallback in Orchestrator](../04_backlog/TASK-143-fix-silent-dummy-mock-orchestrator.md)
**Last Updated:** 2026-09-29 08:15 WIB
**Updated By:** Cline IDE Agent

---

## Current Status: COMPLETED ✅ (verified)

> **Correction notice.** An earlier revision of this file reported COMPLETED
> based only on a syntax check and a claimed "6 tests". That was overclaiming:
> one of the six tests could never pass, and `preflight_check()` did not
> validate what the file said it validated. Both issues are now fixed and
> re-verified. See "Corrections" below.

## Progress Checklist

- [x] TASK-143-A: Audit silent fallback locations in `servers/orchestrator/main.py`
- [x] TASK-143-B: Refactor `_maybe_mock_dependencies()` with `ALLOW_MOCK_FALLBACK` opt-in
- [x] TASK-143-C: `preflight_check()` — validates **both** `OPENAI_BASE_URL` and `OPENAI_API_KEY`
- [x] TASK-143-D: Wrap `main()` in try/except for non-zero exit on startup failure
- [x] TASK-143-E: Tests `tests/test_orchestrator_fail_fast.py` — 10/10 pass
- [x] TASK-143-F: Push to `asepsafrudin/multiple-mcp-server-by-kimi`

## Corrections made after review

| # | Issue found in review | Fix |
|---|----------------------|-----|
| 1 | `preflight_check()` only validated `OPENAI_API_KEY`. `OPENAI_BASE_URL` was read but never checked — a typo surfaced later as an opaque connection error. | Added `_resolve_base_url()` which validates scheme (`http`/`https`) **and** netloc, and raises `RuntimeError` naming `OPENAI_BASE_URL`. |
| 2 | `test_missing_dependency_exits_nonzero` always failed (`assert 0 != 0`). Clearing `PYTHONPATH` does not hide an installed package, so the child process started fine. | Replaced with `test_import_failure_exits_nonzero`, which runs a subprocess bootstrap that forces `import agent_framework` to raise. Also added 3 parametrized malformed-URL cases. |

## Verification (executed, not assumed)

| Aspek | Perintah | Hasil |
|-------|----------|-------|
| Tests | `pytest tests/test_orchestrator_fail_fast.py -q` | **10 passed** |
| Full suite | `pytest tests/ -q` | **116 passed** (was 106; +10) |
| Lint | `ruff check shared servers tests scripts` | All checks passed |
| Format | `ruff format --check ...` | 88 files already formatted |
| CI shape | `make lint` with no `.venv` present | exit 0 |
| Workflows | `yaml.safe_load` on all 5 files | 0 failed |

## Commits

```
5403331  fix(ci): correct YAML syntax error and strengthen entrypoint check
5403331  (follow-up, also touches ci.yml)
aee6bc2  fix(ci): make CI/lint/typecheck actually pass (TASK-143, TASK-145 follow-up)
d4f92cc  test(orchestrator): add fail-fast tests (TASK-143)
dfa1dc5  fix(orchestrator): remove silent dummy mock fallback (TASK-143)
```

## Blockers

None.

## Remaining scope (deferred, tracked elsewhere)

- `ALLOW_MOCK_FALLBACK=1` escape hatch is intentionally kept for v0.x and
  should be removed in v1.0 (documented in the module docstring).
- mypy strict still reports ~125 errors across the codebase — that is
  **TASK-148**, not this task.

## Handover Note

The orchestrator refuses to start with a clear `RuntimeError` when
`agent_framework` is missing, when `OPENAI_BASE_URL` is malformed, or when
`OPENAI_API_KEY` is absent for a non-local provider. Startup failures exit
with code 1. Legacy mock behaviour is preserved behind `ALLOW_MOCK_FALLBACK=1`
with a loud stderr warning.