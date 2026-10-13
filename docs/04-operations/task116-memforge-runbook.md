# Runbook: MemForge Native Integration (TASK-116)

> **Status:** `ACTIVE` | Versi: 1.0 | Diperbarui: 2026-10-01

## Ringkasan Arsitektur

```
┌─────────────────────────────────────────────────────────────┐
│                  AI Orchestrator (LangGraph)                │
│  graph.py                                                   │
│  ┌──────────────┐   ┌──────────────┐   ┌────────────────┐  │
│  │ router_node  │──>│complex_task  │──>│context_memory  │  │
│  │              │   │_node         │   │_node           │  │
│  └──────────────┘   └──────────────┘   └───────┬────────┘  │
│                           │ recall_context     │            │
│                           ▼                   │ remember   │
│  ┌────────────────────────────────────────────▼───────────┐│
│  │              memory/hooks.py                           ││
│  │  recall_context_hook()  │  remember_result_background()││
│  └─────────────────────────┼──────────────────────────────┘│
│                            ▼                               │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              memory/native_memory_client.py         │   │
│  │  NativeMemoryClient (caller: orchestrator)          │   │
│  └─────────────────────┬───────────────────────────────┘   │
└────────────────────────┼────────────────────────────────────┘
                         ▼ Direct Import (in-process)
┌─────────────────────────────────────────────────────────────┐
│              core/mcp-unified/tools/agent_memory_tools.py  │
│  agent_remember │ agent_recall │ agent_forget │ agent_stats │
└─────────────────────────────────────────────────────────────┘
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         PostgreSQL 16 — mcp_knowledge (localhost:5433)     │
│  Table: memories (namespace, key, content, embedding,       │
│                   importance, memory_type, agent_id)        │
│  Table: puu_agent_audit_log (action trail)                 │
│  Table: graph_nodes / graph_edges (entity graph)           │
└─────────────────────────────────────────────────────────────┘
```

---

## Konvensi Namespace

| Agen | Namespace | Domain |
|---|---|---|
| `pencari` / `search_regulation` | `puu:regulasi:pencari` | Pencarian regulasi |
| `verifikator` / `document_verifier` | `puu:dokumen:verifikator` | Verifikasi dokumen |
| `penyusun` / `drafter` | `puu:naskah:penyusun` | Penyusunan naskah |
| `koordinator` / `srikandi` | `puu:surat:koordinator` | Korespondensi |
| `legal` / `legal_analyst` | `puu:legal:analyst` | Telaah hukum |
| `orchestrator` (super) | `puu:orchestrator:main` | Akses lintas domain |
| — | `shared_legal` | Pengetahuan hukum lintas-agen |

> **Rule:** Namespace `default` **DILARANG**. Hanya `orchestrator` yang boleh lintas namespace.

---

## API Tools MCP Unified

### `agent_remember`
```python
result = await agent_remember(
    namespace="puu:regulasi:pencari",  # WAJIB
    content="Observasi teks...",        # maks 2000 char
    importance=0.8,                    # 0.0–1.0
    agent_id="orchestrator",
    memory_type="episodic",            # episodic|semantic|procedural
)
# Returns: {status, memory_id, key, namespace, importance, quantized_content}
```

### `agent_recall`
```python
result = await agent_recall(
    namespace="puu:regulasi:pencari",
    query="Pasal 5 UU 23/2014",
    token_budget=500,                  # chars (1 token ≈ 4 chars)
    top_k=5,
    strategy="hybrid",                 # hybrid|semantic|keyword
)
# Returns: {status, context_document, memories, total_retrieved, token_used_approx}
```

### `agent_forget`
```python
result = await agent_forget(
    memory_id="uuid-...",
    namespace="puu:regulasi:pencari",
    agent_id="orchestrator",
)
# Returns: {status, memory_id, edges_removed, namespace}
```

### `agent_memory_stats`
```python
result = await agent_memory_stats(namespace="puu:regulasi:pencari")
# Returns: {status, total_memories, avg_importance, last_written, by_type}
```

---

## Cara Inject Konteks ke LLM (Penggunaan Hooks)

```python
# Di dalam complex_task_node atau general_chat_node:
from memory.hooks import recall_context_sync

# Ambil konteks memori (synchronous, non-blocking)
memory_context = recall_context_sync(
    user_message=last_message,
    tool_domain="regulasi",
)

# Inject ke system prompt
if memory_context:
    system_prompt = memory_context + "\n\n" + base_persona
```

---

## Monitoring & Observability

### Endpoint Metrics (di ai-orchestrator)
```
GET /api/v1/memory/metrics?namespace=puu:regulasi:pencari
```
Response:
```json
{
  "namespace": "puu:regulasi:pencari",
  "total_memories": 42,
  "avg_importance": 0.73,
  "last_written": "2026-10-01T10:15:00+07:00",
  "by_type": {"episodic": 35, "semantic": 7}
}
```

### Query Manual via psql
```sql
-- Statistik per namespace
SELECT namespace, COUNT(*), AVG(importance), MAX(updated_at)
FROM memories
WHERE namespace LIKE 'puu:%'
GROUP BY namespace ORDER BY COUNT(*) DESC;

-- Audit log operasi
SELECT action, namespace, agent_id, created_at
FROM puu_agent_audit_log
ORDER BY created_at DESC LIMIT 20;

-- Cek integritas indeks
SELECT indexname, idx_scan FROM pg_stat_user_indexes
WHERE tablename='memories' ORDER BY idx_scan DESC;
```

---

## Export & Storage Isolation (116-L)

### Manual Export
```bash
# Export semua namespace
cd /home/aseps/MCP
/home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py

# Export namespace spesifik
/home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py \
    --namespace puu:regulasi:pencari

# Dry run (simulasi tanpa tulis file)
/home/aseps/MCP/.venv/bin/python scripts/export_ltm_snapshots.py --dry-run
```

### Lokasi File
```
/home/aseps/MCP/storage/admin_data/ltm_snapshots/
├── puu_regulasi_pencari_20261001_101500.json.gz
├── puu_dokumen_verifikator_20261001_101500.json.gz
└── snapshot_index.json          ← index semua snapshot
```

### Format File (JSONL.gz)
```
Baris 1:  {"_meta": {"namespace": "puu:...", "total_records": 42, ...}}
Baris 2+: {"id": "uuid", "key": "...", "content": "...", "importance": 0.8, ...}
```

---

## Konfigurasi Cron (Opsional)

Untuk ekspor otomatis harian pukul 02:00:
```bash
# Tambahkan ke crontab (cek config/cron-registry.json dulu!)
0 2 * * * /home/aseps/MCP/.venv/bin/python \
    /home/aseps/MCP/scripts/export_ltm_snapshots.py \
    >> /home/aseps/MCP/logs/ltm_export.log 2>&1
```

---

## Troubleshooting

| Masalah | Diagnosis | Solusi |
|---|---|---|
| `NativeMemoryClient` tools unavailable | `_MEMFORGE_HOOKS_AVAILABLE=False` | Cek `core/mcp-unified` di `sys.path` |
| Namespace validation error | `ValueError: Namespace 'X' tidak valid` | Ikuti pola `puu:{domain}:{agent}` |
| Embedding unavailable | `EmbeddingUnavailableError` | Cek Ollama: `curl http://localhost:11434/api/tags` |
| Graph entity insert gagal | Log `graph_entity_upsert_failed` | Non-fatal, memory tetap tersimpan tanpa graf |
| Export gagal | `psycopg.OperationalError` | Cek koneksi DB: `pg_isready -h localhost -p 5433` |

---

## File Terkait

| File | Fungsi |
|---|---|
| [`core/mcp-unified/tools/agent_memory_tools.py`](file:///home/aseps/MCP/core/mcp-unified/tools/agent_memory_tools.py) | 4 MCP tools native |
| [`core/mcp-unified/migrations/task116_agent_memory_extend.sql`](file:///home/aseps/MCP/core/mcp-unified/migrations/task116_agent_memory_extend.sql) | SQL migration |
| [`services/ai-orchestrator/memory/namespace_map.py`](file:///home/aseps/MCP/services/ai-orchestrator/memory/namespace_map.py) | Registry namespace |
| [`services/ai-orchestrator/memory/native_memory_client.py`](file:///home/aseps/MCP/services/ai-orchestrator/memory/native_memory_client.py) | Async wrapper client |
| [`services/ai-orchestrator/memory/hooks.py`](file:///home/aseps/MCP/services/ai-orchestrator/memory/hooks.py) | LangGraph hooks |
| [`services/ai-orchestrator/tests/test_memory_isolation.py`](file:///home/aseps/MCP/services/ai-orchestrator/tests/test_memory_isolation.py) | 33 unit tests |
| [`scripts/export_ltm_snapshots.py`](file:///home/aseps/MCP/scripts/export_ltm_snapshots.py) | Export periodik |
