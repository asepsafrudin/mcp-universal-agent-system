# TASK-176 Status

**Task:** [TASK-176: Perluas Profil `tool_dump` (Discoverability Tool Coding via MCP)](../02_completed/TASK-176-profil-tool-dump-discoverability.md)
**Last Updated:** 2026-10-12 20:35
**Updated By:** Command Code Agent (Supervisor-orchestrated)

---

## Current Status: COMPLETED

## Ringkasan

Ditambahkan profil `coding` di `tool_dump.py` (`CODING_DUMP_TOOLS`) yang dapat diaktifkan via
`MCP_TOOL_DUMP_PROFILE=fullstack` atau `coding`. Profil `ide-core` tetap ringkas (default).

## Perubahan

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/execution/tool_dump.py` | `CODING_DUMP_TOOLS` + `get_dump_profile`/`should_dump_tool`/`filter_dumped_tools` mendukung profil `coding` |
| B | `tests/test_task175_176_registry_dump.py` | Test profil coding/ide-core/full (bagian dari 7) |

## Deviasi / Item Lanjutan (jujur)

- `git_write` (TASK-170, blocked) belum ada → belum masuk profil.
- `CODING_DUMP_TOOLS` masih daftar eksplisit (belum otomatis dari `registry_health`).

## Bukti Verifikasi

```
$ pytest tests/test_task175_176_registry_dump.py -q → 7 passed
$ MCP_TOOL_DUMP_PROFILE=fullstack (get_dump_profile → 'coding', should_dump_tool('run_tests') → True)
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | profil coding aktif, ide-core utuh |
| Tests | ✅ | 7 (gabungan TASK-175/176) |

## Blockers
None.

## Next Steps
1. **[KONFIRMASI]** Finalisasi (02_completed) + manifest.
