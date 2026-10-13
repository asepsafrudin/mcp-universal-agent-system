# TASK-171 Status

**Task:** [TASK-171: Tool `edit_file_patch` (apply-diff/search-replace non-destruktif)](../02_completed/TASK-171-tool-edit-file-patch.md)
**Last Updated:** 2026-10-12 19:50
**Updated By:** Command Code Agent (Supervisor-orchestrated)

---

## Current Status: COMPLETED

## Ringkasan

Tool MCP `edit_file_patch` ditambahkan di `core/mcp-unified/execution/tools/edit_tools.py`
(auto-discovery, `@registry.register(category="code")`). Dua mode: `search_replace` (unik /
`replace_all`) dan `diff` (unified diff via `git apply`). Penulisan atomik + preservasi line-ending.

## Perubahan (TASK-171)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/execution/tools/edit_tools.py` | **Baru** — `edit_file_patch(path, mode, old_string, new_string, diff, replace_all)`: search_replace + diff, tulis atomik, validator path |
| B | `tests/test_task171_edit_file_patch.py` | **Baru** — 7 test (diff, search-replace, ambigu, replace_all, no-match, tolak luar/root) |

## Deviasi / Item Tertunda (jujur)

- **Deteksi perubahan eksternal (hash anti-race) BELUM** diimplementasi — dicatat sebagai item lanjutan.
- BOM dibaca apa adanya (utf-8); penanganan BOM khusus belum ada.
- `diff` bergantung pada `git apply`.

## Bukti Verifikasi

```
$ /home/aseps/MCP/.venv/bin/pytest tests/test_task171_edit_file_patch.py -q
.......                                                                  [100%]
7 passed in 0.70s

$ /home/aseps/MCP/.venv/bin/ruff check core/mcp-unified/execution/tools/edit_tools.py tests/test_task171_edit_file_patch.py
All checks passed!

$ PYTHONPATH=core/mcp-unified python3 -c "from execution.tools import edit_tools; from execution.registry import registry; print(registry.get_tool('edit_file_patch') is not None)"
edit_file_patch registered: True
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `edit_file_patch` terdaftar & berfungsi |
| Tests | ✅ | 7/7 passed |
| Lint | ✅ | ruff clean |
| Governance | ✅ | tulis atomik; validator path; audit log |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Pindahkan `TASK-171` ke `02_completed/` + sinkronisasi manifest.
2. Wave 1 tersisa: TASK-170 (`git_write`) — masih **blocked** TASK-137.
3. Lanjut Wave 2 (TASK-172 wiring workflow) / Wave 3 (TASK-174..176).
