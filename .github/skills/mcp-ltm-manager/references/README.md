# LTM Manager — References

Dokumen referensi utama untuk memahami arsitektur Memory dan Knowledge di ekosistem MCP.

## Source of Truth (docs/)

| Dokumen | Path | Konten |
|---------|------|--------|
| Schema Architecture | `docs/06-database/01-schema-architecture.md` | Namespace migration, schema tabel `memories` |
| Agent DB Protocol | `docs/06-database/02-agent-db-protocol.md` | Aturan agent saat mengakses database |
| Knowledge RAG Deep Dive | `docs/06-database/05-knowledge-rag-deep-dive.md` | Arsitektur RAG, `AgentKnowledgeBridge`, contoh penggunaan |
| System Overview | `docs/02-architecture/01-system-overview.md` | Posisi Memory dalam arsitektur 4-layer |
| Dependency Rules | `docs/02-architecture/03-dependency-rules.md` | Aturan import layer: Agents → Skills → Tools → Core |

## Script Operasional (scripts/)

| Script | Fungsi |
|--------|--------|
| `scripts/auto_sync_ltm.sh` | Cron wrapper untuk sinkronisasi berkala |
| `scripts/sync_ltm_to_postgres.py` | Sync `.ltm_memory.json` → PostgreSQL |
| `scripts/sync_ltm_tasks.py` | Sync task data ke LTM |
| `scripts/insert_telegram_ltm.py` | Injeksi data Telegram ke LTM |
| `scripts/sync_knowledge_periodic.py` | Sinkronisasi knowledge base berkala |
| `scripts/quantize_stm_to_ltm.py` | Konversi Short Term Memory ke LTM |
| `scripts/maintenance/report_memory_status.py` | Laporan status memori keseluruhan |

## Core Modules (core/mcp-unified/)

| Module | Path | Fungsi |
|--------|------|--------|
| LTM Engine | `memory/longterm.py` | API utama memory_save/search/list/delete |
| Working Memory | `memory/working.py` | Redis-based session memory |
| Vision Repository | `memory/vision_repository.py` | Penyimpanan hasil OCR/Vision |
| Token Manager | `memory/token_manager.py` | Token usage tracking |
| RAG Engine | `knowledge/rag_engine.py` | Vector search engine |
| Knowledge Config | `knowledge/config.py` | Konfigurasi RAG parameters |
| Knowledge Tools | `knowledge/tools.py` | MCP tool wrappers untuk knowledge |
| Embeddings | `knowledge/embeddings.py` | Embedding generation via Ollama |
