# TASK-173 Status

**Task:** [TASK-173: Packaging `smolagents`/`langgraph`/`langchain` ke Requirements & Manifest](../02_completed/TASK-173-packaging-smolagents-deps.md)
**Last Updated:** 2026-10-13 10:35
**Updated By:** Command Code Agent

---

## Current Status: COMPLETED

## Ringkasan

Dependensi framework agentic yang sebelumnya hanya terpasang di `.venv` (tidak tercatat)
kini **di-pin** di `core/mcp-unified/requirements.txt`, dan reproduksibilitasnya diverifikasi
di **venv bersih** via `scripts/smoke_test_clean_venv.sh`.

## Perubahan (TASK-173)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/requirements.txt` | Seksi "Agentic Framework" dengan pin: `smolagents==1.26.0`, `langgraph==1.2.9`, `langchain==1.3.11`, `langchain-core==1.5.2`, `langchain-openai==1.3.4` |
| B | `scripts/smoke_test_clean_venv.sh` | **Baru** — smoke test venv bersih (profil `agentic`/`full`), tanpa sudo, auto-cleanup |

## Deviasi / Item Tertunda (jujur)

- Smoke test venv bersih **selesai** untuk profil `agentic` (dependensi inti TASK-173).
- Profil `full` (torch/doctr/opencv) tersedia di skrip namun **tidak dijalankan** (berat/jaringan).
- Resolusi penuh `requirements.txt` via `pip --dry-run --ignore-installed` lambat karena pip backtracking (`mcp>=1.0.0` belum di-pin) — tidak diselesaikan; kandidat perbaikan: pin `mcp`.
- `requirements-ci.txt` **sengaja tidak** ditambahi (dokumennya menyatakan "deliberately lightweight").

## Bukti Verifikasi

```
$ bash scripts/smoke_test_clean_venv.sh agentic
[smoke] profil=agentic venv=/tmp/mcp-smoke-venv.XXXX
[smoke] versi terpasang:
  smolagents==1.26.0
  langgraph==1.2.9
  langchain==1.3.11
  langchain-core==1.5.2
  langchain-openai==1.3.4
[smoke] import check:
  imports OK
[smoke] SELESAI — profil=agentic bersih (venv sementara dibersihkan).

$ /home/aseps/MCP/.venv/bin/python3 -c "import importlib.metadata as m; print([m.version(p) for p in ('smolagents','langgraph','langchain')])"
['1.26.0', '1.2.9', '1.3.11']
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Packaging | ✅ | 5 paket di-pin di requirements.txt |
| Import (in-place) | ✅ | smolagents/langgraph/langchain OK |
| Clean venv | ✅ | profil `agentic` lulus (venv baru) |
| Docs | ✅ | komentar seksi + rationale requirements-ci |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Sinkronisasi manifest.
2. Lanjut TASK-172 (wiring `FullstackAgenticWorkflow` ke registry MCP + e2e test).
