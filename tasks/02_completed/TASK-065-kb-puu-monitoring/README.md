# TASK-065: Hardening/Observability Fase 4 — Monitoring KB PUU

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** HIGH (Quality-of-Life Fase 4, lanjutan TASK-064)
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## 🎯 Tujuan

Instrumentasi monitoring untuk Knowledge Base PUU:
- Hit rate / miss rate query regulasi
- Fallback rate (LLM tidak panggil `search_mcp_knowledge` meski keyword terdeteksi)
- Top pasal yang dikembalikan + similarity score
- Response time per query

## 🔧 Solusi

### 1. Migration SQL
`services/ai-orchestrator/migrations/001_kb_puu_observability.sql`
- Tabel `kb_puu_query_logs` (user_id, platform, query, namespace, keyword_detected, tool_called, result_count, top_pasal, top_similarity, fallback_reason, response_time_ms, raw_user_message)
- View `kb_puu_daily_stats` (hit_rate_pct, fallback_rate_pct per hari)

### 2. Logging di `mcp_tools.py`
- Thread-local context via `set_kb_query_context(...)`
- `_log_kb_query(...)` best-effort INSERT ke `kb_puu_query_logs`
- Dipanggil di setiap path `search_mcp_knowledge` (success, empty, embedding fail, db error)

### 3. Fallback detection di `graph.py`
- Setelah `agent.invoke()`, jika keyword regulasi match tapi response tidak mengandung `<function=search_mcp_knowledge>`, log `fallback_reason=llm_did_not_call_search_mcp_knowledge`

## ✅ Verifikasi

```sql
SELECT * FROM kb_puu_daily_stats LIMIT 3;
-- date | total_queries | tool_called_count | fallback_count | hit_count | miss_count | hit_rate_pct | fallback_rate_pct
-- 2026-07-09 | 11 | 11 | 0 | 9 | 2 | 81.82 | 0.00
```

## 📂 File

| File | Status |
|------|--------|
| `services/ai-orchestrator/migrations/001_kb_puu_observability.sql` | NEW |
| `services/ai-orchestrator/mcp_tools.py` | MODIFIED |
| `services/ai-orchestrator/graph.py` | MODIFIED |

---

*Status: 🟢 COMPLETED*
