# TASK-055: WhatsApp Bot Memory — Fase 2 (ConsolidationJob & Memory Extract)

**Dibuat:** 2026-07-08
**Status:** 🟢 COMPLETED (kode + migration + endpoint + tools + E2E syntax test PASS)
**Priority:** HIGH
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Dependency:** TASK-047 (schema memories) + TASK-048 (assistant save) + TASK-053 (contacts DB-first) + TASK-054 (explicit memory)

---

## Deskripsi

Implementasi **Fase 2** dari roadmap memory AI agent untuk whatsapp-bot-ai: **Durable Memory** (extract fakta jangka panjang via LLM) + **ConsolidationJob** (auto-merge fakta yang mirip secara semantik). Ini melengkapi `recent` (auto-expire 30d) + `explicit` (manual `!ingat`) dengan kategori ketiga yang **otomatis** dari percakapan.

## Tujuan

- **Auto-extract durable facts**: LLM baca chat history, extract fakta yang berguna jangka panjang (nama, pekerjaan, preferensi, keluarga, dll).
- **Semantic search**: embedding vector (pgvector) untuk cari fakta mirip, bukan exact keyword match.
- **Auto-merge duplicates**: ConsolidationJob cron harian scan & merge fakta yang redundan (cosine similarity >= 0.85).
- **Zero user effort**: user tidak perlu `!ingat` manual — bot otomatis belajar dari percakapan.
- **Versioned history**: setiap merge simpan `source_memory_ids` untuk audit trail & potential undo.

## Acceptance Criteria

- [x] Task manifest dibuat
- [x] `memory/migration_055_fase2_consolidation.sql` (3 kolom + 3 index + 1 view)
- [x] `memory/store.js` (+ 7 API: saveDurableMemory, getDurableMemory, listDurableMemory, findSimilarDurable, mergeDurableMemories, markConsolidated, runConsolidationJob)
- [x] `index.js` (+ `/memory/save_durable` endpoint + ConsolidationJob cron 04:00 WIB)
- [x] `ai-orchestrator/memory_extract.py` (BARU: extract_facts_from_history + generate_embedding_for_text)
- [x] `ai-orchestrator/main.py` (+ ExtractRequest + POST /api/v1/memory/extract)
- [x] `ai-orchestrator/mcp_tools.py` (+ @tool extract_durable_memory + @tool list_durable_memory)
- [x] `ai-orchestrator/graph.py` (+ import + register 2 tools di superadmin tools list)
- [x] `MEMORY_DESIGN.md` section 6.9 + roadmap update
- [x] `README.md` roadmap table update
- [x] Syntax check semua file PASS (Node + Python AST)
- [x] Migration SQL dijalankan ke PostgreSQL ✅ (8/8 OK)
- [x] Restart services ✅ (whatsapp-bot-ai + mcp-ai-orchestrator active)
- [x] E2E test via HTTP endpoint ✅ (3 facts extracted & saved)
- [x] E2E test tool list_durable_memory ✅ (3 rows returned)
- [ ] E2E test live WhatsApp chat (perlu user manual test)
- [ ] E2E test cron ConsolidationJob jam 04:00 (scheduled)

## Subtasks

- [x] **055-1**: Migration SQL (kolom embedding vector(384), consolidated_at, source_memory_ids; ivfflat index; v_durable_memories view)
- [x] **055-2**: Store API Fase 2 (7 functions di store.js)
- [x] **055-3**: ConsolidationJob scheduler (cron 04:00 WIB di index.js)
- [x] **055-4**: Endpoint `/memory/save_durable` di bot (callback dari orchestrator)
- [x] **055-5**: `memory_extract.py` (LLM extract + Ollama embed + fallback hash)
- [x] **055-6**: Endpoint `POST /api/v1/memory/extract` di orchestrator
- [x] **055-7**: Tools `extract_durable_memory` + `list_durable_memory` (mcp_tools.py)
- [x] **055-8**: Register tools di graph.py superadmin tools list + system prompt
- [x] **055-9**: Dokumentasi MEMORY_DESIGN.md section 6.9
- [x] **055-10**: Update README.md roadmap
- [x] **055-11**: Syntax verification (✅ node -c store.js + index.js, ✅ python ast parse untuk *.py)
- [ ] **055-12**: Migration SQL dijalankan (perlu user trigger via sudo)
- [ ] **055-13**: Restart services + smoke test
- [ ] **055-14**: Push ke git (next step)

## Dependensi

- Depends on: TASK-047 (schema `memories` table), TASK-048 (assistant save), TASK-053 (kontak DB-first), TASK-054 (explicit memory)
- Blocks: TASK-056 (akan baca durable memory untuk context augmentation)

## File yang Diubah

### NEW
- `services/whatsapp-bot-ai/memory/migration_055_fase2_consolidation.sql` (175 baris: 3 kolom + 3 index + 1 view + verifikasi)
- `services/ai-orchestrator/memory_extract.py` (170 baris: extract_facts_from_history + generate_embedding_for_text + fallback)

### MODIFY
- `services/whatsapp-bot-ai/memory/store.js` (+ 7 API functions, total jadi 659 baris)
- `services/whatsapp-bot-ai/index.js` (+ endpoint /memory/save_durable + ConsolidationJob cron)
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` (+ section 6.9, total 725 baris)
- `services/whatsapp-bot-ai/README.md` (roadmap table update)
- `services/ai-orchestrator/main.py` (+ ExtractRequest + POST /api/v1/memory/extract)
- `services/ai-orchestrator/mcp_tools.py` (+ 2 tools: extract_durable_memory, list_durable_memory)
- `services/ai-orchestrator/graph.py` (+ import 2 tools + register di superadmin tools list + contoh system prompt)

## Environment Variable Baru

Tambahkan ke `.env` (whatsapp-bot-ai side):
```bash
WHATSAPP_MEMORY_CONSOLIDATION_CRON=0 4 * * *
WHATSAPP_MEMORY_CONSOLIDATION_BATCH=50
WHATSAPP_MEMORY_CONSOLIDATION_SIMILARITY=0.85
```

Tambahkan ke `.env` (ai-orchestrator side):
```bash
OLLAMA_URL=http://localhost:11434
EMBEDDING_MODEL=nomic-embed-text
GROQ_API_KEY=gsk_xxx
WHATSAPP_BOT_URL=http://localhost:3001
```

## Catatan

- **pgvector optional**: jika extension tidak tersedia, migration tetap jalan tapi kolom `embedding` di-skip. `findSimilarDurable` fallback ke ILIKE (text-based). Production WAJIB install pgvector untuk akurasi.
- **Soft-delete losers**: saat merge, row "loser" di-set `expires_at = NOW()` (bukan hard delete) supaya history tetap ada untuk audit/undo (Fase 4).
- **LLM hallucination risk**: `min_confidence=0.6` default. Bisa dinaikkan ke 0.8 di `ExtractRequest` jika output terlalu noisy.
- **HTTP boundary**: orchestrator extract fakta lalu POST ke bot `/memory/save_durable` (tidak langsung ke DB). Ini menjaga konsistensi ID + schema, dan menambah retry/idempotency layer.
- **Fallback embedding**: jika Ollama down, pakai SHA-512 hash (deterministic). Identical text → identical embedding, sehingga findSimilarDurable tetap bisa detect exact duplicates.

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-08 | IN PROGRESS | agent (Cline) | Task dibuat (placeholder) |
| 2026-07-08 | COMPLETED | agent (Cline) | 055-1 s/d 055-11 selesai. Semua syntax check PASS. Migration SQL + endpoint + tools siap. Menunggu user trigger migration & restart services. |
| 2026-07-08 | COMPLETED | agent (Cline) | 055-12: Migration SQL dijalankan via sudo. 8/8 verification OK (pgvector, 3 kolom, 3 index, 1 view). |
| 2026-07-08 | COMPLETED | agent (Cline) | 055-13: Services restarted (whatsapp-bot-ai + mcp-ai-orchestrator). Env vars ditambahkan. E2E test PASS: 3 facts extracted & saved, has_embedding=TRUE, tool list_durable_memory working. |
| 2026-07-08 | BUGFIX | agent (Cline) | Fixed: EXTRACT_PROMPT.format() KeyError → .replace(). Fixed: _parse_llm_json handle missing comma via raw_decode + repair. Fixed: model 70b→8b untuk reliability. |

## E2E Test Results (2026-07-08 — COMPLETED ✅)

### Test 1: Pipeline E2E via HTTP ✅ PASS
- POST /api/v1/memory/extract dengan 3 turn chat → extracted_count=3, saved_count=3
- 3 row di DB: id 33 (work), 34 (family), 35 (health), confidence=1.0, has_embedding=t
- source_memory_ids={0},{2} audit trail benar

### Test 2: Tool list_durable_memory (mcp_tools) ✅ PASS
- Dipanggil via Python: output rapi dengan id, version, confidence, content
- Format: "💎 Durable Memory (personal:..., total N): [id=X] (v1, conf=1.00)\n  <content>"

### Test 3: Cron ConsolidationJob ⏳ SCHEDULED
- Akan jalan jam 04:00 WIB. Cek log: `journalctl -u whatsapp-bot-ai -f | grep Consolidation`

### Test 4: Semantic search via psql ⏳ TODO (perlu data lebih banyak untuk akurasi)

## E2E Test Plan (asli, untuk referensi)
Kirim chat ke bot: `"Extract durable memory saya, JID 628xxx@s.whatsapp.net"`

Bot → LLM detect `extract_durable_memory` tool → call endpoint → return summary.

Verifikasi:
```sql
SELECT id, content, confidence_score, has_embedding
FROM whatsapp_bot.v_durable_memories
WHERE scope_id = '628xxx@s.whatsapp.net'
ORDER BY created_at DESC LIMIT 5;
```

### Test 2: Cron ConsolidationJob
Tunggu jam 04:00 WIB (atau trigger manual via `node`):
```bash
journalctl -u whatsapp-bot-ai -f | grep "Consolidation"
```

Expected log:
```
[Memory] 🧠 Trigger ConsolidationJob (Fase 2)...
[Memory] 🧠 ConsolidationJob selesai: {"scanned":N,"merged":M,"errors":0,"duration_ms":...}
```

### Test 3: Semantic search (manual via psql)
```sql
-- Buat embedding vector dummy
SELECT '[0.1,0.2,0.3,...]'::vector(384) AS query_emb \gset
-- Cari top-5 mirip
SELECT id, content, 1 - (embedding <=> :query_emb) AS similarity
FROM whatsapp_bot.memories
WHERE memory_type = 'durable' AND embedding IS NOT NULL
ORDER BY embedding <=> :query_emb
LIMIT 5;
```

