# TASK-171 Status

**Task:** [TASK-171: Tool `edit_file_patch` (apply-diff/search-replace non-destruktif)](../02_completed/TASK-171-tool-edit-file-patch.md)
**Last Updated:** 2026-10-13 10:15
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Tool MCP `edit_file_patch` di `core/mcp-unified/execution/tools/edit_tools.py`
(auto-discovery, `@registry.register(category="code")`). Dua mode: `search_replace` (unik /
`replace_all`) dan `diff` (unified diff via `git apply`). Penulisan atomik + preservasi line-ending.
Guard anti-race: `expected_sha256` menolak edit bila berkas berubah di disk sejak dibaca.

## Perubahan (TASK-171)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/execution/tools/edit_tools.py` | `edit_file_patch(path, mode, old_string, new_string, diff, replace_all, expected_sha256)`: search_replace + diff, tulis atomik, validator path, guard hash (status `conflict`) |
| B | `tests/test_task171_edit_file_patch.py` | 9 test (diff, search-replace, ambigu, replace_all, no-match, tolak luar/root, guard hash ok/mismatch) |

## Deviasi / Item Tertunda (jujur)

- Deteksi perubahan eksternal (hash anti-race) **selesai** via `expected_sha256`.
- BOM dibaca apa adanya (utf-8); penanganan BOM khusus belum ada.
- `diff` bergantung pada `git apply`.

## Bukti Verifikasi

```
$ /home/aseps/MCP/.venv/bin/pytest tests/test_task171_edit_file_patch.py -q
.........                                                                [100%]
9 passed

$ /home/aseps/MCP/.venv/bin/ruff check core/mcp-unified/execution/tools/edit_tools.py tests/test_task171_edit_file_patch.py
All checks passed!

$ PYTHONPATH=core/mcp-unified python3 -c "from execution.tools import edit_tools; from execution.registry import registry; print(registry.get_tool('edit_file_patch') is not None)"
edit_file_patch registered: True
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `edit_file_patch` terdaftar & berfungsi + guard hash |
| Tests | ✅ | 9/9 passed |
| Lint | ✅ | ruff clean |
| Governance | ✅ | tulis atomik; validator path; audit log |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Sinkronisasi manifest.
2. Lanjut TASK-172 (wiring QA) / TASK-173 (venv smoke) / TASK-175 (bridge).
