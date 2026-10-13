# TASK-173 Status

**Task:** [TASK-173: Packaging `smolagents`/`langgraph`/`langchain` ke Requirements & Manifest](../02_completed/TASK-173-packaging-smolagents-deps.md)
**Last Updated:** 2026-10-12 20:00
**Updated By:** Command Code Agent (Supervisor-orchestrated)

---

## Current Status: COMPLETED

## Ringkasan

Dependensi framework agentic yang sebelumnya hanya terpasang di `.venv` (tidak tercatat)
kini **di-pin** di `core/mcp-unified/requirements.txt`.

## Perubahan (TASK-173)

| # | File | Perubahan |
|---|------|-----------|
| A | `core/mcp-unified/requirements.txt` | Tambah seksi "Agentic Framework" dengan pin: `smolagents==1.26.0`, `langgraph==1.2.9`, `langchain==1.3.11`, `langchain-core==1.5.2`, `langchain-openai==1.3.4` |

## Deviasi / Item Tertunda (jujur)

- Smoke test **venv bersih dari nol** belum dijalankan (berat/jaringan); verifikasi = import in-place + pin sesuai `.venv`.
- `requirements-ci.txt` **sengaja tidak** ditambahi (dokumennya menyatakan "deliberately lightweight"; tidak mengeksekusi workflow).

## Bukti Verifikasi

```
$ /home/aseps/MCP/.venv/bin/python3 -c "import importlib.metadata as m; print([m.version(p) for p in ('smolagents','langgraph','langchain')])"
['1.26.0', '1.2.9', '1.3.11']

$ /home/aseps/MCP/.venv/bin/python3 -c "import smolagents, langgraph, langchain; print('imports OK')"
imports OK

$ grep -nE "smolagents|langgraph|langchain" core/mcp-unified/requirements.txt
38:smolagents==1.26.0
39:langgraph==1.2.9
40:langchain==1.3.11
41:langchain-core==1.5.2
42:langchain-openai==1.3.4
```

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Packaging | ✅ | 5 paket di-pin di requirements.txt |
| Import | ✅ | smolagents/langgraph/langchain OK |
| Docs | ✅ | komentar seksi + rationale requirements-ci |

## Blockers

None.

## Next Steps

1. **[KONFIRMASI]** Pindahkan `TASK-173` ke `02_completed/` + sinkronisasi manifest.
2. Lanjut TASK-172 (wiring `FullstackAgenticWorkflow` ke registry MCP + e2e test).
