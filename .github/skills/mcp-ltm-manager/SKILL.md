---
name: mcp-ltm-manager
description: Pengelolaan Long Term Memory (LTM), RAG knowledge base, dan sinkronisasi memori ke pgvector.
---
# MCP Long Term Memory Manager Skill

Skill ini menjadi **SOP wajib** bagi setiap Agent yang perlu menyimpan, mengambil, atau menyinkronkan data dari sistem **Long Term Memory (LTM)** dan **Knowledge/RAG** di dalam ekosistem MCP Unified.

> ⚠️ **WAJIB BACA** sebelum melakukan operasi apapun terhadap memori/knowledge.

---

## 1. Arsitektur Memory

```
┌─────────────────────────┐
│   AI Agent              │
└────────────┬────────────┘
             │
     ┌───────┴───────┐
     ▼               ▼
┌──────────┐   ┌──────────────┐
│ Working  │   │ Long Term    │
│ Memory   │   │ Memory (LTM) │
│ (Redis)  │   │ (PostgreSQL) │
└──────────┘   └──────┬───────┘
                      │
               ┌──────┴───────┐
               │ Knowledge/   │
               │ RAG Engine   │
               │ (pgvector)   │
               └──────────────┘
```

### Komponen Utama
- **Working Memory** (`core/mcp-unified/memory/working.py`) — Redis-based, ephemeral, untuk konteks session aktif
- **Long Term Memory** (`core/mcp-unified/memory/longterm.py`) — PostgreSQL-based, persistent, untuk pengalaman & pengetahuan lintas-session
- **Knowledge/RAG** (`core/mcp-unified/knowledge/`) — Vector search via pgvector untuk Retrieval-Augmented Generation
- **Vision Repository** (`core/mcp-unified/memory/vision_repository.py`) — Penyimpanan hasil OCR/Vision

---

## 2. Memory API Reference

### 2.1 LTM Functions (dari `memory/longterm.py`)

Agent dapat memanggil fungsi-fungsi berikut melalui MCP Tools:

| Function | Deskripsi | Parameter Wajib |
|----------|-----------|-----------------|
| `memory_save` | Simpan memori baru | `key`, `content`, `namespace` |
| `memory_search` | Cari memori berdasarkan query semantik | `query`, `namespace` |
| `memory_list` | Daftar semua memori dalam namespace | `namespace` |
| `memory_delete` | Hapus memori berdasarkan key | `key`, `namespace` |
| `memory_update` | Update konten memori yang sudah ada | `key`, `content`, `namespace` |

**Contoh Penggunaan:**
```python
# Simpan pengalaman
await memory_save(
    key="etl_korespondensi_fix_2026_07",
    content="Memperbaiki bug di ETL pipeline: field 'dari' perlu strip() sebelum matching.",
    namespace="mcp_unified"
)

# Cari pengalaman serupa
results = await memory_search(
    query="bug ETL korespondensi",
    namespace="mcp_unified",
    limit=5
)
```

### 2.2 Knowledge/RAG Functions

Untuk operasi Knowledge Base yang lebih kompleks, gunakan `AgentKnowledgeBridge`:

```python
from agents.profiles.legal.connectors import get_knowledge_bridge

bridge = get_knowledge_bridge()
await bridge.initialize()

# Query dari multiple sources
result = await bridge.query(
    query="prosedur administrasi desa",
    sources=[KnowledgeSource.DATABASE, KnowledgeSource.FILE_BASED],
    namespace="legal_regulations"
)
```

### 2.3 Agentic Memory Functions (MemForge Native API — TASK-116)

Untuk interaksi memori tingkat agen dengan kuantisasi otomatis dan isolasi domain, gunakan tools `agent_*` dari `tools/agent_memory_tools.py`:

| Tool | Deskripsi | Parameter Kunci |
|---|---|---|
| `agent_remember` | Kuantisasi JSON otomatis, scoring importance, embedding vector 384-dim, simpan ke PostgreSQL | `namespace`, `content`, `importance`, `memory_type`, `agent_id` |
| `agent_recall` | Hybrid search (Cosine distance pgvector + heuristic importance + keyword fallback) | `namespace`, `query`, `token_budget`, `top_k`, `strategy` |
| `agent_forget` | Hapus memori berdasarkan UUID dan bersihkan entitas graf Apache AGE | `memory_id`, `namespace`, `agent_id` |
| `agent_memory_stats` | Statistik agregasi memori per namespace (total, avg importance, per-type count) | `namespace` |

**Contoh Pemanggilan via Native Memory Client (ai-orchestrator):**
```python
from memory.native_memory_client import NativeMemoryClient

# Inisialisasi client dengan ID agen pemanggil
client = NativeMemoryClient(caller_agent_id="pencari")

# Simpan memori dengan auto-quantization
await client.remember(
    content="Permendagri 83/2022 mengatur tata naskah dinas dengan kop kementerian standar.",
    agent_name="pencari",
    importance=0.85,
    memory_type="semantic"
)

# Recall memori relevan (siap diinjeksi ke prompt LLM)
context_doc = await client.recall(
    query="format tata naskah dinas permendagri",
    agent_name="pencari",
    token_budget=500
)
```

Referensi lengkap: lihat `docs/04-operations/task116-memforge-runbook.md`

---

## 3. Namespace Protocol & Taksonomi Resmi

### Aturan WAJIB
1. **Selalu sertakan parameter `namespace`** dalam setiap operasi memori. DILARANG menggunakan namespace `default`.
2. **Taksonomi Agentic Memory Resmi (`puu:{domain}:{agent}`):**
   - `puu:regulasi:pencari` — Agen Pencari & Analisis Regulasi (UU 23/2014, Permendagri)
   - `puu:dokumen:verifikator` — Agen Verifikasi & Uji Sahih Dokumen
   - `puu:naskah:penyusun` — Agen Perancang Naskah Dinas & Legal Drafter
   - `puu:korespondensi:koordinator` — Agen Tata Persuratan & Srikandi Bridge
   - `puu:legal:analyst` — Agen Ahli Hukum Madya (6 Dimensi BPHN & 7 Pilar DIM)
   - `puu:system:orchestrator` — Supervisor Orchestrator (akses supervisi lintas namespace)
3. **Zero-Leakage Policy:** Agen domain regulasi dilarang membaca atau menulis memori agen korespondensi/verifikator.
4. **Namespace Bersama (`shared_*`):**
   - `shared_legal` — Regulasi dan hukum publik
   - `shared_admin` — Administrasi umum
   - `shared_tech` — Konfigurasi teknis dan tools
   - `shared_general` — Informasi umum organisasi

### Validasi Namespace
```python
import re

def is_valid_agent_namespace(namespace: str) -> bool:
    """Validasi namespace puu:{domain}:{agent} atau shared_*."""
    pattern = r"^(puu:[a-z0-9_-]+:[a-z0-9_-]+|shared_[a-z0-9_-]+|[a-zA-Z0-9_-]+)$"
    return bool(re.match(pattern, namespace))
```

### Schema Database Aktual (PostgreSQL 16 + pgvector)
```sql
-- Tabel memories (LTM + MemForge Native)
CREATE TABLE memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    namespace VARCHAR(255) NOT NULL,
    key VARCHAR(512) NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB,
    embedding vector(384),
    importance FLOAT DEFAULT 0.5,
    memory_type VARCHAR(50) DEFAULT 'episodic',
    agent_id VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_memories_ns_key UNIQUE(namespace, key)
);

-- Index untuk performa & isolasi
CREATE INDEX idx_memories_ns_importance ON memories(namespace, importance DESC);
CREATE INDEX idx_memories_hnsw ON memories USING hnsw (embedding vector_cosine_ops);
```

### 3.1 Snapshot & Storage Isolation
Untuk mengekspor seluruh memori aktif ke format terkompresi `.json.gz` sesuai prinsip Storage Isolation:
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/export_ltm_snapshots.py
```
Output tersimpan di: `storage/admin_data/ltm_snapshots/` dengan rotasi otomatis 30 hari.

---

## 4. Sinkronisasi LTM

### 4.1 Auto Sync (Cron)
Script untuk sinkronisasi berkala antara file LTM dan PostgreSQL:

```bash
# Jalankan manual
/home/aseps/MCP/scripts/auto_sync_ltm.sh

# Setup cron (setiap 5 menit)
*/5 * * * * /home/aseps/MCP/scripts/auto_sync_ltm.sh
```

Proses sync:
1. `sync_ltm_to_postgres.py` — Semua file JSON di `storage/admin_data/ltm_snapshots/` → PostgreSQL tabel `ltm_memory`
2. `insert_telegram_ltm.py` — Data Telegram bot → PostgreSQL

### 4.2 Manual Sync
```bash
cd /home/aseps/MCP
python3 scripts/sync_ltm_to_postgres.py
```

### 4.3 Health Check
Gunakan tool bawaan skill ini:
```bash
/home/aseps/MCP/.agents/skills/mcp-ltm-manager/scripts/ltm_health_check.sh
```

Skrip memuat kredensial resmi (`POSTGRES_*`, `OLLAMA_URL`) lewat
`scripts/load_env.py` dan mengekspor `PGPASSWORD` hanya di dalam prosesnya —
jangan menambahkan password literal ke skrip atau perintah. Tabel `memories`
yang masih kosong dilaporkan sebagai peringatan, bukan kegagalan; kegagalan
hanya dilaporkan bila koneksi gagal atau tabel benar-benar tidak ada.

---

## 5. Guardrails & Keamanan

### DILARANG (Agent TIDAK BOLEH):
1. ❌ Menghapus seluruh isi namespace tanpa konfirmasi eksplisit dari pengguna
2. ❌ Mengubah data di namespace `shared_*` tanpa approval
3. ❌ Menjalankan `DROP TABLE` atau `TRUNCATE` pada tabel memori
4. ❌ Melewatkan parameter `namespace` (akan default ke `default` dan mencemari data)
5. ❌ Menyimpan data sensitif (password, API key) ke dalam LTM

### WAJIB (Agent HARUS):
1. ✅ Selalu gunakan `namespace` yang sesuai
2. ✅ Verifikasi koneksi database sebelum operasi batch
3. ✅ Log hasil operasi ke LTM setelah menyelesaikan tugas kompleks
4. ✅ Gunakan `memory_search` terlebih dahulu sebelum `memory_save` untuk menghindari duplikasi
5. ✅ Backup sebelum migrasi: `pg_dump -t memories mcp_knowledge > backup.sql`

---

## 6. Environment Variables

Pastikan variabel berikut tersedia di `.env`:

```bash
# PostgreSQL
POSTGRES_SERVER=localhost
POSTGRES_PORT=5433
POSTGRES_DB=mcp_knowledge
POSTGRES_USER=mcp_user
POSTGRES_PASSWORD=<set_in_env>

# Embedding Service (Hybrid: Local WSL2 atau Remote Colab GPU)
OLLAMA_URL=https://ollama.supd2.net  # atau http://localhost:11434 untuk CPU lokal
EMBEDDING_MODEL=nomic-embed-text      # 768 dimensi untuk RAG & SQLite-vec

# RAG Configuration
RAG_TOP_K=5
RAG_SIMILARITY_THRESHOLD=0.7
```

---

## 7. Troubleshooting

### Database Connection Error
```
Error: connection refused / could not connect to server
```
**Solusi:**
```bash
# Cek status PostgreSQL
systemctl status postgresql
# Restart jika perlu
systemctl restart postgresql
# Verifikasi koneksi
psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c "SELECT 1"
```

### Embedding Generation Failed
```
Error: embedding_generation_failed
```
**Solusi:**
```bash
# Cek kesehatan Ollama (Lokal / Colab GPU)
python3 scripts/ollama_health_check.py --json

# Ganti runtime mode jika Colab offline
python3 scripts/switch_runtime_mode.py --mode local
```

### Namespace Contamination
Jika data tercampur antar namespace:
```sql
-- Audit namespace
SELECT namespace, COUNT(*) FROM memories GROUP BY namespace ORDER BY count DESC;
-- Pindahkan data salah namespace
UPDATE memories SET namespace = 'correct_ns' WHERE key LIKE 'prefix_%' AND namespace = 'wrong_ns';
```
