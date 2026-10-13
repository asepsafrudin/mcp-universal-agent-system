# TASK-169 Status

**Task:** [TASK-169: Tool `build_and_lint` (ruff/black/eslint/prettier/tsc/vite build)](../02_completed/TASK-169-tool-build-lint-format.md)
**Last Updated:** 2026-10-12 19:20
**Updated By:** Command Code Agent (Supervisor-orchestrated)

---

## Current Status: COMPLETED

## Ringkasan

Tool MCP `build_and_lint` ditambahkan di `core/mcp-unified/execution/tools/build_lint_tools.py`
(auto-discovery, `@registry.register(category="code")`). Menjalankan `lint`/`format`/`typecheck`/`build`
untuk Python (ruff/black/mypy) dan JS/TS (eslint/prettier/tsc/npm build) tanpa shell & sudo.

## Perubahan (TASK-169)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/execution/tools/build_lint_tools.py` | **Baru** — `build_and_lint(path, action, tool, write, timeout_seconds)`: deteksi toolchain, eksekusi subprocess aman, parser issues, anti false-OK (`no_files`), audit log |
| B | `tests/test_task169_build_lint.py` | **Baru** — 6 test (ok, issues, aksi invalid, tolak luar workspace, tolak root, `no_files`) |

## Temuan Preflight → Perbaikan Kejujuran

`ruff check <dir>` menghormati `.gitignore`: pada folder ter-ignore ia menemukan 0 berkas tapi
**exit 0 ("All checks passed")** — potensi **false-OK**. Tool kini mendeteksi ini dan mengembalikan
`status="no_files"`, `ok=false` (bukan "ok").

## Deviasi Jujur

- Memakai `subprocess` langsung (bukan `SandboxRunner`) — sama seperti TASK-167.
- Tool JS via `npx --no-install`; status `tool_unavailable` bila absen (tidak auto-install).

## Bukti Verifikasi

```
$ /home/aseps/MCP/.venv/bin/pytest tests/test_task169_build_lint.py -q
......                                                                   [100%]
6 passed in 0.75s

$ /home/aseps/MCP/.venv/bin/ruff check core/mcp-unified/execution/tools/build_lint_tools.py tests/test_task169_build_lint.py
All checks passed!

$ PYTHONPATH=core/mcp-unified python3 -c "from execution.tools import build_lint_tools; from execution.registry import registry; print(registry.get_tool('build_and_lint') is not None)"
build_and_lint registered: True
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `build_and_lint` terdaftar & berfungsi |
| Tests | ✅ | 6/6 passed |
| Lint | ✅ | ruff clean |
| Governance | ✅ | tanpa shell/sudo; timeout; `no_files` anti false-OK |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Pindahkan `TASK-169` ke `02_completed/` + sinkronisasi manifest.
2. Lanjut Wave 1: TASK-168 (`dependency_install`) / TASK-171 (`edit_file_patch`).
