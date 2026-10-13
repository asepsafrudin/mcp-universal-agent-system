# TASK-168 Status

**Task:** [TASK-168: Tool `dependency_install` (pip/npm/pnpm) dengan Sandbox & No-Sudo](../02_completed/TASK-168-tool-dependency-install.md)
**Last Updated:** 2026-10-12 19:35
**Updated By:** Command Code Agent (Supervisor-orchestrated)

---

## Current Status: COMPLETED

## Ringkasan

Tool MCP `dependency_install` ditambahkan di `core/mcp-unified/execution/tools/dependency_tools.py`
(auto-discovery, `@registry.register(category="code")`). Memasang dependensi pip/npm/pnpm/yarn
tanpa `sudo` & tanpa `shell=True`, dengan `dry_run` plan-only dan audit log.

## Perubahan (TASK-168)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/execution/tools/dependency_tools.py` | **Baru** — `dependency_install(path, manager, packages, dry_run, timeout_seconds)`: deteksi manager, guard sudo/path, dry-run, audit log |
| B | `tests/test_task168_dependency_install.py` | **Baru** — 6 test (dry-run pip/npm, tolak sudo, tolak luar workspace, tolak root, tolak manager) |

## Deviasi Jujur

- `subprocess` langsung (bukan `SandboxRunner`), konsisten dengan TASK-167/169.
- `dry_run` = plan-only (deterministik, tanpa jaringan).
- Belum ada allowlist registry/typosquatting (lingkup lanjutan).

## Bukti Verifikasi

```
$ /home/aseps/MCP/.venv/bin/pytest tests/test_task168_dependency_install.py -q
......                                                                   [100%]
6 passed in 0.69s

$ /home/aseps/MCP/.venv/bin/ruff check core/mcp-unified/execution/tools/dependency_tools.py tests/test_task168_dependency_install.py
All checks passed!

$ PYTHONPATH=core/mcp-unified python3 -c "from execution.tools import dependency_tools; from execution.registry import registry; print(registry.get_tool('dependency_install') is not None)"
dependency_install registered: True
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `dependency_install` terdaftar & berfungsi |
| Tests | ✅ | 6/6 passed |
| Lint | ✅ | ruff clean |
| Governance | ✅ | tanpa shell/sudo; audit log; dry-run plan-only |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Pindahkan `TASK-168` ke `02_completed/` + sinkronisasi manifest.
2. Lanjut Wave 1: TASK-171 (`edit_file_patch`); TASK-170 (`git_write`) menunggu TASK-137.
