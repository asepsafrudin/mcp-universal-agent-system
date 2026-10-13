# TASK-136 Status

**Task:** [TASK-136: Rotasi & Penghapusan Kredensial dari LTM Publik dan Ruang Kerja](../02_completed/TASK-136-rotasi-purge-kredensial-ltm-publik.md)
**Last Updated:** 2026-10-13 11:45
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Rotasi kredensial (sesi sebelumnya) dilengkapi dengan **purge LTM riil**: `purge_ltm()` yang dulu
stub kini benar-benar meredaksi kredensial dari penyimpanan LTM. Submodule `core` diverifikasi bersih.

## Perubahan

| # | Item | Perubahan |
|---|------|-----------|
| A | `scripts/rotate_credentials.py` | `purge_ltm()` riil: redaksi in-place (memories/knowledge_documents/ltm_memory/project_memories), JSON-aware, per-baris, `dry_run`+`confirm` |
| B | LTM DB (`mcp_knowledge`) | 6 baris di-redaksi → `[REDACTED-TASK136]` |
| C | Submodule `core` | Diverifikasi bersih (tidak ada token history/tracked); config script-only |

## Hasil Verifikasi

```
$ python scripts/rotate_credentials.py purge            # dry-run
total_matches: 11 | to_redact: 6

$ python scripts/rotate_credentials.py purge --confirm  # eksekusi (disetujui user)
redacted: 6 | tables: {memories: 2, knowledge_documents: 3, ltm_memory: 1, project_memories: 0} | errors: []

$ python scripts/rotate_credentials.py purge            # verifikasi ulang
remaining to_redact: 0

$ (core) git log --all -S 'ghp_' ; git grep -I ghp_ → (bersih; hanya placeholder your_password)
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `purge_ltm` riil (bukan stub) |
| DB | ✅ | 6 baris teredaksi; 0 sisa kredensial nyata |
| Submodule core | ✅ | bersih (history/tracked/config) |
| Governance | ✅ | AGENTS.md §1 (impact analysis + konfirmasi) |

## Blockers
None.

## Next Steps

1. **[KONFIRMASI]** Sinkronisasi manifest.
2. Epic TASK-135/lineage hardening dapat ditutup sepenuhnya.
