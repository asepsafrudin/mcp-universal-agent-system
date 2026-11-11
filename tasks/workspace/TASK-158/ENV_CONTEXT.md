# TASK-158 Runtime Context Snapshot

**Generated:** 2026-10-05 (Cline IDE Agent)

## Target Files

| File | Role |
|------|------|
| `core/mcp-unified/integrations/whatsapp/legal_madya_handler.py` | `_retrieve_rag_legal_knowledge` (~L583-699, `active_namespaces`), prompt butir 8 (~L107-110), titik panggil RAG di pipeline |
| `tests/test_satria_rag_citation.py` | Test baru (unit: namespace tuple, validator sitasi, threshold) |

## RAG Wiring (existing, diverifikasi)

```
_retrieve_rag_legal_knowledge(query)
 ├─ DIM trigger → _retrieve_dim_uu23_data
 ├─ LTM trigger → _check_ltm_memory_status
 ├─ pgvector semantic (Ollama nomic-embed-text, LIMIT 3, content[:950]) → "NASKAH PERATURAN & KNOWLEDGE BASE TERVERIFIKASI"
 ├─ keyword fallback (LIMIT 3) → sama
 └─ general fallback (LIMIT 2, content[:650]) → "NASKAH REGULASI TERKAIT"
search_srikandi_rag(query, top_k=3, threshold=0.55) — SQLite SRIKANDI, TIDAK diubah
```

## Env Knobs

Tidak ada env baru pada task ini (threshold/namespace tetap di kode agar deterministik).

## Constraints

- Jangan ubah LIMIT 3 / truncation [:950]/[:650] (budget token model 7B/8B).
- Validator sitasi: penanda saja (tidak regenerasi — hemat latensi, selaras TASK-160).
- Guardrail anti-halusinasi: bila retrieval kosong → kembalikan "" (existing) + prompt tegaskan "nyatakan tidak menemukan sumber".
