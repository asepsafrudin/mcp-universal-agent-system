---
name: mcp-ltm-manager
description: Panduan operasional bagi Agent untuk mengelola Long Term Memory (LTM), Knowledge Base (RAG), dan sinkronisasi data memori ke PostgreSQL+pgvector. Mencakup API reference, namespace protocol, dan guardrails keamanan data.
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

Referensi lengkap: lihat `docs/06-database/05-knowledge-rag-deep-dive.md`

---

## 3. Namespace Protocol

### Aturan WAJIB
1. **Selalu gunakan parameter `namespace`** dalam setiap operasi memory. JANGAN pernah menggunakan namespace `default` kecuali untuk testing.
2. **Gunakan nama folder proyek** sebagai namespace (misal: `mcp_unified`, `korespondensi`, `dashtu_supd_ii`)
3. **Namespace `shared_*`** hanya untuk data yang boleh diakses lintas-agent:
   - `shared_legal` — Regulasi dan hukum
   - `shared_admin` — Administrasi umum
   - `shared_tech` — Teknis dan infrastruktur
   - `shared_general` — Umum

### Validasi Namespace
```python
import re
def sanitize_namespace(namespace: str) -> str:
    """Hanya izinkan alfanumerik, hyphen, dan underscore."""
    return re.sub(r'[^a-zA-Z0-9_-]', '', namespace)
```

### Schema Database
```sql
-- Tabel memories (LTM)
CREATE TABLE memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    namespace TEXT NOT NULL DEFAULT 'default',
    key TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB,
    embedding vector(384),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index untuk namespace isolation
CREATE INDEX memories_namespace_idx ON memories (namespace);
CREATE INDEX memories_namespace_key_idx ON memories (namespace, key);
```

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
