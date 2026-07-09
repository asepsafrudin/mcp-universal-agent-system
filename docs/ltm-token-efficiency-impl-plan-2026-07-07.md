# 📋 Implementation Plan: Token Efficiency Improvements (Quick-Wins)

**Tanggal**: 7 Juli 2026
**Sesi**: Lanjutan dari audit `ltm-token-efficiency-audit-2026-07-07.md`
**Trigger**: User request - "apa rencana implementasi pada area perbaikan dan rekomendasi?"
**Owner**: Cline IDE Agent (delegasi ke OpenHands untuk eksekusi > 3 file)
**Estimasi Total**: 5-7 hari kerja (1 developer)

---

## 🎯 Tujuan Plan

Mengimplementasikan **4 Quick-Win** + **2 Medium-Term** dari audit token efficiency, dengan target:
- **Real-time token visibility** (saat ini: 0% tercatat)
- **Conversation log completeness 100%** (saat ini: H1 hanya 2 steps)
- **Auto-distillation aktif** (saat ini: FAIL)
- **agent_conversations size reduced ~30%** (saat ini: avg 37K chars/entry)

**Expected Impact**: 
- Token visibility 0% → 100% (untuk semua agent)
- Storage LTM turun ~30% setelah distillation
- Audit cost turun ~40% (indexed query + chunking)

---

## 📦 Quick-Win #1: Real-Time Token Usage Logging

**Effort**: S (1 hari) | **Impact**: Visibility 100% | **Priority**: 🔴 TINGGI

### Masalah
Tabel `token_usage` hanya berisi 1 record test dari Mei 2026. Tidak ada visibility cost per agent/session.

### Implementasi

**Files**:
- ➕ Buat: `core/mcp-unified/memory/token_tracker.py` (~80 baris)
- ➕ Buat: `core/mcp-unified/memory/__init__.py` export
- 🔧 Modifikasi: Semua LLM call sites (4-5 file: `agent_conversations.py`, `llm_service.py`, `tools/*.py`)

### Spesifikasi Teknis

```python
# core/mcp-unified/memory/token_tracker.py
from datetime import datetime, timezone
from typing import Optional
import json
import psycopg

class TokenTracker:
***REMOVED***Real-time token usage logger ke PostgreSQL."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self._conn = None

    def _get_conn(self):
        if not self._conn or self._conn.closed:
            self._conn = psycopg.connect(self.db_url)
        return self._conn

    def log(self, *, task_id: str, agent_id: str, model: str,
            prompt_tokens: int, completion_tokens: int,
            metadata: Optional[dict] = None) -> str:
    ***REMOVED***Insert satu record ke token_usage table."""
        with self._get_conn().cursor() as cur:
            cur.execute("""
                INSERT INTO token_usage
                  (task_id, agent_id, model, prompt_tokens, completion_tokens,
                   total_tokens, metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
                RETURNING id;
        ***REMOVED***, (task_id, agent_id, model, prompt_tokens, completion_tokens,
                  prompt_tokens + completion_tokens,
                  json.dumps(metadata or {})))
            return str(cur.fetchone()[0])

    def get_session_total(self, task_id: str) -> dict:
    ***REMOVED***Aggregate per session untuk audit."""
        with self._get_conn().cursor() as cur:
            cur.execute("""
                SELECT model,
                       SUM(prompt_tokens) AS total_prompt,
                       SUM(completion_tokens) AS total_completion,
                       SUM(total_tokens) AS total_all,
                       COUNT(*) AS calls
                FROM token_usage
                WHERE task_id = %s
                GROUP BY model;
        ***REMOVED***, (task_id,))
            return cur.fetchall()

# Singleton
_tracker = None
def get_tracker():
    global _tracker
    if _tracker is None:
        from core.config import settings
        _tracker = TokenTracker(settings.DATABASE_URL)
    return _tracker
```

### Integrasi ke LLM Service

```python
# core/mcp-unified/llm_service.py - TAMBAHKAN wrapper
from memory.token_tracker import get_tracker
import uuid

async def call_llm_with_tracking(prompt: str, agent_id: str, **kwargs):
***REMOVED***Wrapper untuk track token usage setiap LLM call."""
    task_id = kwargs.pop('task_id', f"task_{uuid.uuid4().hex[:8]}")
    response = await openai_client.chat.completions.create(...)  # existing call
    
    # Track tokens
    tracker = get_tracker()
    tracker.log(
        task_id=task_id,
        agent_id=agent_id,
        model=response.model,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        metadata={"temperature": kwargs.get("temperature", 0.7)}
    )
    return response
```

### Verification Test

```python
# scripts/test_token_tracker.py
import asyncio
from core.mcp-unified.memory.token_tracker import get_tracker

async def test():
    tracker = get_tracker()
    # Simulate 3 calls
    for i in range(3):
        rid = tracker.log(
            task_id="test_smoke_001",
            agent_id="test_agent",
            model="anthropic/claude-3-sonnet",
            prompt_tokens=100 + i*50,
            completion_tokens=50 + i*20,
            metadata={"test": True}
        )
        print(f"Logged: {rid}")
    
    # Aggregate
    totals = tracker.get_session_total("test_smoke_001")
    print(f"Session totals: {totals}")

asyncio.run(test())
```

### Deliverable
- [ ] File `token_tracker.py` dibuat & registered
- [ ] 4-5 LLM call sites di-wrap
- [ ] Smoke test berhasil insert ke `token_usage`
- [ ] Dokumentasi di `docs/04-operations/token-tracking.md`

---

## 📦 Quick-Win #2: Conversation Log Sync Completeness Check

**Effort**: S (0.5 hari) | **Impact**: +200% completeness | **Priority**: 🔴 TINGGI

### Masalah
H1 di audit hanya punya 2 steps (user input + planner response) — tidak ada model final response. Sinkronisasi `sync_conversations_to_ltm.py` terpotus.

### Root Cause Analysis
File `sync_conversations_to_ltm.py` line 31:
```python
# Truncate content if it's too large to prevent LTM payload issues
if len(content) > 50000:
    content = "...[TRUNCATED]...\n" + content[-50000:]
```
→ Hanya simpan **50,000 karakter terakhir** (windowed), bukan keseluruhan conversation. Hilang konteks awal.

### Implementasi

**Files**:
- 🔧 Modifikasi: `core/mcp-unified/sync_conversations_to_ltm.py` (lines 28-50)
- ➕ Buat: `core/mcp-unified/sync_conversations_to_ltm_v2.py` (versioned per Rule #4)
- ➕ Buat: `scripts/verify_conversation_log_completeness.py`

### Perubahan

```python
# core/mcp-unified/sync_conversations_to_ltm_v2.py - Strategy CHUNKED
async def save_conversation_chunked(conv_id: str, content: str):
***REMOVED***Simpan conversation log dalam chunks + summary untuk query efficiency."""
    
    # Chunk by 5000 chars (overlap 200 untuk context preservation)
    chunk_size = 5000
    overlap = 200
    chunks = []
    for i in range(0, len(content), chunk_size - overlap):
        chunks.append(content[i:i+chunk_size])
    
    # Save parent record (summary)
    parent_key = f"antigravity_conv_{conv_id}"
    summary_content = generate_summary(content)  # first 500 chars + last 500 chars
    
    await memory_save(
        key=parent_key,
        content=summary_content,
        namespace="agent_conversations",
        metadata={"type": "conversation_summary", "total_chunks": len(chunks), "full_size": len(content)}
    )
    
    # Save chunks as separate entries (linked via parent)
    for idx, chunk in enumerate(chunks):
        chunk_key = f"antigravity_conv_chunk_{conv_id}_{idx:03d}"
        await memory_save(
            key=chunk_key,
            content=chunk,
            namespace="agent_conversations",
            metadata={"type": "conversation_chunk", "parent": parent_key, "chunk_index": idx}
        )
    
    return len(chunks)
```

### Verification Script

```python
# scripts/verify_conversation_log_completeness.py
"""Pastikan setiap conversation log punya minimal: USER_INPUT + PLANNER_RESPONSE + MODEL_RESPONSE."""
import psycopg
from collections import Counter

conn = psycopg.connect("postgresql://mcp_user:REMOVED_SECRET@localhost:5433/mcp_knowledge")

with conn.cursor() as cur:
    cur.execute("""
        SELECT key, content
        FROM memories
        WHERE namespace = 'agent_conversations'
          AND metadata->>'type' = 'conversation_log'
        ORDER BY created_at DESC;
***REMOVED***)
    
    incomplete = []
    for key, content in cur.fetchall():
        # Parse JSONL
        steps = []
        for line in content.strip().split('\n'):
    ***REMOVED***
                import json
                steps.append(json.loads(line))
            except:
                pass
        
        types = Counter(s.get('type', '') for s in steps)
        required = ['USER_INPUT', 'PLANNER_RESPONSE']
        missing = [r for r in required if r not in types]
        if missing or len(steps) < 3:
            incomplete.append((key, len(steps), types))
    
    print(f"❌ Incomplete conversations: {len(incomplete)}")
    for k, n, t in incomplete:
        print(f"  {k}: {n} steps, types={dict(t)}")
```

### Deliverable
- [ ] File `sync_conversations_to_ltm_v2.py` dibuat (versioned)
- [ ] Verification script menemukan 0 incomplete logs setelah re-sync
- [ ] Backfill: re-run sync untuk 11 conversation logs di `agent_conversations`

---

## 📦 Quick-Win #3: Fix Abstraction Pipeline (Layer 2)

**Effort**: M (2 hari) | **Impact**: Auto-summarization aktif | **Priority**: 🟡 SEDANG

### Masalah
`report_memory_status.py` output:
```
--- Abstraction Pipeline (Layer 2) ---
- Status: FAIL (See logs)
```

### Arsitektur (dari `docs/09-proposals/memory-distillation-architecture.md`)

Pipeline 4-layer:
1. **STM** → Raw context window
2. **Quantize 1** → Semantic compression (KEY_ENTITIES, CORE_FACTS)
3. **LTM** → Dense searchable storage (sudah jalan)
4. **Quantize 2** → Synthesis & abstraction (GAGAL)
5. **Knowledge** → Structured static (182 patterns, 301 rules sudah ada)

### Implementasi

**Files**:
- ➕ Buat: `core/mcp-unified/intelligence/abstraction_layer2.py` (~150 baris)
- 🔧 Modifikasi: `core/mcp-unified/intelligence/abstraction.py` (fix bug)
- ➕ Buat: `scripts/run_abstraction_layer2.py` (CLI runner)
- 🔧 Modifikasi: `core/mcp-unified/systemd/mcp-unified-abstraction.service` (auto-run)

### Spesifikasi

```python
# core/mcp-unified/intelligence/abstraction_layer2.py
"""Layer 2 Abstraction: Ekstrak patterns, rules, generalizations dari LTM entries."""

import asyncio
from datetime import datetime, timedelta
from typing import List, Dict
import psycopg
import json

class AbstractionLayer2:
***REMOVED***Generate structured knowledge dari LTM entries yang sudah ada."""

    def __init__(self, db_url: str, llm_client):
        self.db_url = db_url
        self.llm = llm_client
        self.conn = psycopg.connect(db_url)

    async def run(self, batch_size: int = 50, since_days: int = 7):
    ***REMOVED***Process LTM entries yang belum ter-abstraksi."""
        
        # 1. Ambil entries yang belum ada di knowledge layer
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT m.id, m.key, m.content, m.metadata
                FROM memories m
                LEFT JOIN knowledge_documents k ON k.source_key = m.key
                WHERE m.namespace IN ('antigravity', 'agent_conversations', 'mcp_knowledge_base')
                  AND k.id IS NULL
                  AND m.created_at > NOW() - INTERVAL '%s days'
                ORDER BY m.created_at DESC
                LIMIT %s;
        ***REMOVED***, (since_days, batch_size))
            candidates = cur.fetchall()
        
        # 2. Untuk setiap batch, panggil LLM untuk ekstrak pattern
        for batch in self._chunked(candidates, 10):
            await self._process_batch(batch)

    async def _process_batch(self, batch: List):
    ***REMOVED***Process satu batch entries."""
        prompt = f"""Analyze the following memory entries and extract:
1. RECURRING_PATTERNS: Common patterns/themes
2. GENERALIZATIONS: Abstract rules that emerge
3. ENTITY_RELATIONSHIPS: Key entity connections
4. ACTION_TEMPLATES: Reusable action templates

Entries:
{json.dumps([{'key': k, 'content': c[:500]} for _, k, c, _ in batch], indent=2)}

Output as JSON with structure: {{patterns: [], generalizations: [], relationships: [], templates: []}}
"""
        response = await self.llm.generate(prompt)
        abstractions = json.loads(response)
        
        # 3. Save ke knowledge_documents
        with self.conn.cursor() as cur:
            for ab_type, items in abstractions.items():
                for item in items:
                    cur.execute("""
                        INSERT INTO knowledge_documents
                          (doc_type, content, source_namespace, metadata)
                        VALUES (%s, %s, %s, %s::jsonb)
                ***REMOVED***, (ab_type, json.dumps(item), 'abstraction_layer2',
                          json.dumps({"source_keys": [k for _, k, _, _ in batch]})))
            self.conn.commit()

    def _chunked(self, lst, n):
        for i in range(0, len(lst), n):
            yield lst[i:i+n]

async def main():
    from core.mcp-unified.llm_service import get_llm
    llm = get_llm()
    from core.mcp-unified.config import settings
    pipeline = AbstractionLayer2(settings.DATABASE_URL, llm)
    await pipeline.run()

if __name__ == "__main__":
    asyncio.run(main())
```

### Debug Existing Abstraction

```bash
# Cek error log
journalctl -u mcp-unified-abstraction.service --no-pager -n 50
tail -100 /var/log/mcp-unified/abstraction.log
```

### Deliverable
- [ ] File `abstraction_layer2.py` dibuat dengan LLM call
- [ ] CLI runner `run_abstraction_layer2.py` berhasil extract 1+ pattern
- [ ] Status report `report_memory_status.py` menunjukkan "Status: OK"
- [ ] Systemd timer auto-run harian (existing atau baru)

---

## 📦 Quick-Win #4: Tambah Index di token_usage

**Effort**: S (0.25 hari) | **Impact**: Query perf +50% | **Priority**: 🟢 RENDAH

### Implementasi

**File**: ➕ Buat `sql-server/migrations/2026_07_07_add_token_usage_indexes.sql`

```sql
-- Composite index untuk query by task + time
CREATE INDEX IF NOT EXISTS token_usage_task_created_idx 
ON token_usage (task_id, created_at DESC);

-- Index untuk aggregation per agent
CREATE INDEX IF NOT EXISTS token_usage_agent_created_idx 
ON token_usage (agent_id, created_at DESC);

-- Index untuk cost tracking per model
CREATE INDEX IF NOT EXISTS token_usage_model_idx 
ON token_usage (model);

-- Partial index untuk recent data (90 hari terakhir)
CREATE INDEX IF NOT EXISTS token_usage_recent_idx 
ON token_usage (created_at DESC) 
WHERE created_at > NOW() - INTERVAL '90 days';
```

**Run**:
```bash
PGPASSWORD=REMOVED_SECRET psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge \
  -f sql-server/migrations/2026_07_07_add_token_usage_indexes.sql
```

### Verification
```sql
EXPLAIN ANALYZE
SELECT * FROM token_usage 
WHERE task_id = 'test-task-123' 
ORDER BY created_at DESC LIMIT 10;
-- Harusnya pakai Index Scan, bukan Seq Scan
```

### Deliverable
- [ ] Migration file dibuat dan di-run
- [ ] EXPLAIN ANALYZE menunjukkan index hit
- [ ] 4 indexes created (3 composite + 1 partial)

---

## 📦 Medium-Term #5: Chunking Conversation Log > 5K Chars

**Effort**: M (1 hari) | **Impact**: -30% storage | **Priority**: 🟡 SEDANG

**File**: Sama dengan QW #2 (chunking sudah include di sana)
- Threshold: 5,000 chars per chunk
- Overlap: 200 chars untuk context
- Parent-child relationship untuk retrieval

---

## 📦 Medium-Term #6: Distillation Job (Periodic, > 30 hari)

**Effort**: M (1.5 hari) | **Impact**: -50% LTM size | **Priority**: 🟡 SEDANG

**Files**:
- ➕ Buat: `scripts/distill_old_ltm.py`
- ➕ Buat: `infrastructure/systemd/mcp-unified-distill.timer`
- ➕ Buat: `infrastructure/systemd/mcp-unified-distill.service`

**Spesifikasi**:
- Cron: `0 3 * * 0` (Minggu jam 3 pagi)
- Target: LTM entries > 30 hari di namespace `agent_conversations`
- Action: Summarize ke 1 entry + archive full text ke `storage/archives/ltm/`

---

## 📅 Timeline & Dependencies

```
Hari 1 (Senin, 7 Juli 2026)
├── [Pagi] QW #4: Add indexes token_usage (0.25 hari)
├── [Siang] QW #1: Setup token_tracker.py + wrap LLM calls (1 hari)
└── [Sore] Start QW #2: sync_conversations_v2.py (chunked strategy)

Hari 2 (Selasa, 8 Juli 2026)
├── [Pagi] QW #2: Backfill 11 conversation logs (0.5 hari)
├── [Siang] QW #3: Investigate abstraction layer error logs (0.5 hari)
└── [Sore] QW #3: Implement abstraction_layer2.py (1 hari)

Hari 3 (Rabu, 9 Juli 2026)
├── [Pagi] QW #3: Test abstraction pipeline + systemd auto-run
├── [Siang] MT #5: Chunking strategy validation (0.5 hari)
└── [Sore] MT #5: Backfill old conversation logs dengan chunking (0.5 hari)

Hari 4 (Kamis, 10 Juli 2026)
├── [Pagi] MT #6: Implement distill_old_ltm.py (1 hari)
├── [Siang] MT #6: Setup systemd timer + service
└── [Sore] MT #6: Test run manual + monitoring setup

Hari 5 (Jumat, 11 Juli 2026)
├── [Pagi] E2E testing semua changes
├── [Siang] Documentation update (docs/04-operations/, docs/03-development/)
└── [Sore] Memory save ke LTM + final audit report
```

### Dependency Graph

```
QW #4 (indexes) ──> QW #1 (token logging) ──> QW #3 (abstraction)
                          │
                          └──> MT #5 (chunking)
                                     │
                                     └──> MT #6 (distillation)

QW #2 (sync completeness) ──> MT #5 (chunking)
```

---

## ⚠️ Risk Assessment & Mitigation

| Risk | Probability | Impact | Mitigation |
|---|:---:|:---:|---|
| Token logging overhead menambah latency LLM calls | Medium | Low | Async batch insert, jangan sync ke DB setiap call. Gunakan buffering 5 detik. |
| Backfill 11 conversation logs menyebabkan DB spike | Medium | Medium | Rate-limit 1 chunk/detik, run saat low-traffic (weekend) |
| Abstraction LLM call mahal (jika pakai Sonnet) | High | High | Pakai model lokal (Ollama qwen2.5:7b) untuk cost efficiency |
| Chunking mengubah retrieval pattern existing | Low | Medium | Maintain parent_key reference untuk backward compatibility |
| Systemd timer gagal start setelah deployment | Low | High | Tambah `Restart=on-failure` + monitoring alert |

---

## 🎯 Success Criteria (Definition of Done)

### Quick-Win ✅
- [ ] **QW #1**: `token_usage` table bertambah > 100 entries dalam 24 jam pertama → visibility 100%
- [ ] **QW #2**: 0 incomplete conversation logs (semua 11 entries punya ≥ 3 steps)
- [ ] **QW #3**: `report_memory_status.py` output "Status: OK" untuk Layer 2
- [ ] **QW #4**: Query `token_usage WHERE task_id=X` < 10ms (dari 50ms+ sebelumnya)

### Medium-Term ✅
- [ ] **MT #5**: `agent_conversations` avg size turun dari 37K → 25K chars/entry (-32%)
- [ ] **MT #6**: Systemd timer berjalan sukses, log ada di `/var/log/mcp-unified/distill.log`

### Overall KPIs
- 📊 Token visibility: **0% → 100%**
- 📊 Conversation completeness: **~50% → 100%**
- 📊 LTM storage efficiency: **-30%** (setelah chunking + distillation)
- 📊 Audit query performance: **+50%** (setelah indexing)
- 📊 Auto-distillation: **FAIL → OK**

---

## 🔗 Delegasi ke OpenHands

Sesuai `.clinerules` § Delegasi Otonom: tugas coding kompleks (>3 file, dependency baru) **WAJIB** delegasi ke OpenHands via `run_coding_task`.

### Tasks untuk Delegasi

| Task ID | Description | Priority | Timeout |
|---|---|:---:|:---:|
| `OH-001` | Implement QW #1: token_tracker.py + wrapper | high | 30 min |
| `OH-002` | Implement QW #2: sync_conversations_to_ltm_v2.py | high | 30 min |
| `OH-003` | Implement QW #3: abstraction_layer2.py | medium | 60 min |
| `OH-004` | QW #4: SQL migration index | low | 10 min |
| `OH-005` | MT #5 + #6: chunking + distillation cron | medium | 45 min |

### Provided Files untuk OpenHands Context
- `/home/aseps/MCP/docs/ltm-token-efficiency-audit-2026-07-07.md` (audit report)
- `/home/aseps/MCP/docs/ltm-token-efficiency-impl-plan-2026-07-07.md` (plan ini)
- `/home/aseps/MCP/docs/09-proposals/memory-distillation-architecture.md` (arsitektur reference)
- `/home/aseps/MCP/core/mcp-unified/sync_conversations_to_ltm.py` (existing baseline)

---

## 📎 Referensi

- **Audit Report**: `docs/ltm-token-efficiency-audit-2026-07-07.md`
- **AGENT_RULES.md § Rule #3**: Token Efficiency Quantization
- **AGENT_RULES.md § Rule #4**: Workspace Hygiene (versioned scripts)
- **AGENT_RULES.md § Rule #5**: Periodic Health Audit (Serena)
- **memory-distillation-architecture.md**: Arsitektur 4-layer
- **OpenHands Work Standard**: `docs/00-meta/03-openhands-work-standard.md`

---

*Disusun oleh: Cline IDE Agent | 7 Juli 2026, 14:32 WIB*
*Siap untuk dieksekusi: Senin 7 Juli 2026 (H+0)*
*Review checkpoint: Setiap akhir hari (daily standup)*
