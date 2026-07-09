# TASK-058: WhatsApp Bot — Fase 4 (KB PUU Integration)

**Dibuat:** 2026-07-09
**Status:** 🟡 IN PROGRESS (Klarifikasi)
**Priority:** HIGH (Fase terakhir per roadmap, scope paling berbeda)
**Assignee:** 🤖 Cline Agent (Cline IDE)
**Roadmap ref:** [`services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 8](../../services/whatsapp-bot-ai/MEMORY_DESIGN.md#8-roadmap) baris "Fase 4: Durable memory + semantic search (pgvector) + integrasi knowledge base PUU"

---

## ⚠️ PENTING: Definisi Fase 4

Per roadmap `MEMORY_DESIGN.md` § 8, **Fase 4** = gabungan 2 hal:
1. **Durable memory + semantic search (pgvector)** — sebagian sudah selesai di **Fase 2 (TASK-055)** (`vector(384)` ivfflat di `whatsapp_bot.memories`).
2. **Integrasi Knowledge Base PUU** — yang **belum** selesai, dan ini yang akan dikerjakan di TASK-058.

Brief user (2026-07-09): *"KB PUU (Knowledge Base) — RAG atas dokumen hukum. Scope paling berbeda (bukan memori personal lagi)."*

## Tujuan

Menghubungkan WhatsApp bot dengan **Knowledge Base PUU** yang sudah ada (`mcp_knowledge.knowledge_documents`, vector(768) + HNSW) sehingga:
- User bisa bertanya soal regulasi/UU lewat WA → bot jawab pakai RAG (bukan LLM-asli).
- Bot tidak membatasi jawaban pada memori personal user (chat history), tapi juga pengetahuan institusional PUU.
- Scope: **organizational** (bukan `personal` per-user seperti Fase 1-3).

## Aset yang Sudah Ada (dari eksplorasi awal)

| Komponen | Lokasi | Keterangan |
|---|---|---|
| `knowledge_documents` table | `mcp_knowledge` schema (via `pgvector.py`) | `vector(768)` + HNSW index, sudah ada dari `05-knowledge-rag-deep-dive.md` |
| `DBKnowledgeConnector` | `mcp-unified/agents/profiles/legal/connectors/db_connector.py` | Async wrapper pgvector |
| `AgentKnowledgeBridge` | `mcp-unified/agents/profiles/legal/connectors/agent_knowledge_bridge.py` | Unified multi-source (DB + File + DMS) |
| `DMSKnowledgeConnector` | `mcp-unified/agents/profiles/legal/connectors/dms_connector.py` | DMS search + filters (jenis_dokumen, instansi, tahun, etc) |
| `KBConnector` (file-based) | `mcp-unified/agents/profiles/legal/connectors/kb_connector.py` | JSON-based SPM knowledge |
| `LLMConnector` | `mcp-unified/agents/profiles/legal/connectors/llm_connector.py` | LLM call wrapper |
| `GDriveFetcher` | `mcp-unified/agents/profiles/legal/connectors/gdrive_fetcher.py` | Auto-fetch PDF dari GDrive |
| `rag_engine.py` | `mcp-unified/knowledge/rag_engine.py` | RAG pipeline |
| Knowledge projects (history) | `mcp-unified/knowledge/puu_lifecycle_sla_2026/`, `puu_vault_implementation_2026/` | Ada `metadata.json` & `artifacts/` |
| Submodule `mcp-knowledge-base` | `.gitmodules` → `memory/` | Belum di-init (kosong) |
| Submodule `pusat-korespondensi` | `.gitmodules` → `korespondensi-server/` | Belum di-init (kosong) |
| Migration korespondensi | `mcp-unified/migrations/005_korespondensi_db_centric.sql`, `007_add_tanggal_diterima_puu.sql` | Schema `surat_masuk_puu` (sumber metadata) |
| SOP PUU | `docs/06-database/sop/SOP_EXTRACT_TANGGAL_DITERIMA_PUU.md` | Extract tanggal dari kolom POSISI |
| Existing `durable` memory (Fase 2) | `services/whatsapp-bot-ai/memory/store.js` (TASK-055) | `vector(384)` nomic-embed-text — dimensi BERBEDA dari `knowledge_documents` (768) |

## ⚠️ Catatan Penting — Dimensi Embedding

- **Durable memory (Fase 2)**: `vector(384)` (model `all-minilm` per commit `42b86e7`)
- **knowledge_documents (existing)**: `vector(768)` (model `nomic-embed-text` per `docs/06-database/05-knowledge-rag-deep-dive.md`)
- **MCP server `ai-orchestrator`**: pakai `nomic-embed-text` (384-dim per `embedding_model` env) — *perlu dicek lagi*

→ **Harus diputuskan**: apakah Fase 4 akan (a) pakai 768-dim seperti `knowledge_documents` existing, atau (b) pakai 384-dim dan ubah schema `knowledge_documents` jadi 384-dim juga, atau (c) simpan embedding terpisah?

## Subtasks — Plan Final (setelah Langkah 0 Discovery)

### Temuan Kritis Discovery (2026-07-09)

1. **`public.knowledge_documents`** adalah target RAG. Schema: `(id text PK, content text, embedding vector(768), metadata jsonb, namespace text, created_at)`. HNSW index sudah ada.
2. **Total 4500 row, 4481 dengan embedding** (semua 768-dim, seragam — tidak ada bug dimensi).
3. **9 namespace** aktif, 5 relevan untuk PUU/RAG bot:
   - `legal_regulations` (408) — **UU No. 23 Tahun 2014 tentang Pemerintahan Daerah** (year=2014, pasal-demi-pasal, regulation_type)
   - `arsip_knowledge` (611) — **arsip surat masuk 2025** (year=2025, kode surat, no surat, tgl surat)
   - `docs_rag` (1024) — dokumentasi internal MCP (bukan PUU)
   - `archive_2025` (2382) — arsip 2025 (belum jelas isinya)
   - `surat_masuk` (2) — sample kecil
4. **Tool `search_mcp_knowledge(query)` SUDAH ADA** di `services/ai-orchestrator/mcp_tools.py` line 28-59. Generate embedding via Ollama `nomic-embed-text` (768-dim) dan query ke `knowledge_documents` dengan similarity threshold 0.6, limit 3.
5. **Tool SUDAH terdaftar** di `graph.py` line 221 sebagai **default tool** (semua role, bukan superadmin-only).
6. **Risiko model embedding yang user khawatirkan SUDAH TERPISAH dengan baik**:
   - `generate_embedding` → 768-dim (untuk `knowledge_documents` di Fase 4)
   - `generate_ltm_embedding` → 384-dim all-minilm (untuk LTM/durable memory di Fase 2)
   - Keduanya pakai Ollama, vector space konsisten karena modelnya sama dalam 1 fungsi.
7. **Tidak ada perubahan di `whatsapp-bot-ai/`** — bot tetap jalur pipa biasa. Semua kerja di `ai-orchestrator/`.

### Improvement yang akan dilakukan (Fase 4)

`search_mcp_knowledge` sudah bekerja, tapi bisa diperkuat untuk PUU-specific use case:

1. **Tambah parameter `namespace` opsional** (`legal_regulations` / `arsip_knowledge` / multi) untuk filter agar hasil lebih fokus ke PUU (bukan `docs_rag` yang noise).
2. **Naikkan limit dari 3 → 5** untuk pertanyaan regulasi yang butuh konteks lebih.
3. **Tambah info sitasi** di output: judul (title), tahun, pasal (kalau ada) — agar LLM bisa menyebut sumber dengan jelas.
4. **Tambah content preview yang lebih panjang** untuk dokumen regulasi (500 → 800 char) — pasal UU biasanya panjang.
5. **Test E2E lewat WhatsApp** — kirim pertanyaan UU 23 via bot, verifikasi jawaban mengutip pasal.

### Daftar Subtask

- [ ] **058-0**: Discovery (psql) — konfirmasi schema/tabel/dimensi **COMPLETED**
- [ ] **058-1**: Tambah parameter `namespace` opsional di `search_mcp_knowledge` (mcp_tools.py)
- [ ] **058-2**: Improve output format (sitasi lengkap: title, year, pasal)
- [ ] **058-3**: Naikkan limit & content preview length
- [ ] **058-4**: Update docstring tool agar LLM auto-trigger untuk pertanyaan regulasi
- [ ] **058-5**: Test E2E di Python REPL (query langsung ke DB)
- [ ] **058-6**: Test E2E lewat WhatsApp (kirim pertanyaan UU 23 ke bot, verifikasi jawaban)
- [ ] **058-7**: Dokumentasi MEMORY_DESIGN § 6.12 (Fase 4)
- [ ] **058-8**: Commit & push ke `asepsafrudin/whatsapp-bot-ai` (subrepo orchestrator)

## Dependensi
- TASK-055 (Fase 2 Durable) — DONE — fondasi `embedding` & `findSimilarDurable`
- TASK-057 (Fase 3 Implicit) — DONE — selesai kemarin
- `mcp_knowledge.knowledge_documents` schema — DONE (via submodule, tapi belum di-init)
- `AgentKnowledgeBridge` (Python) — DONE, di `mcp-unified/agents/profiles/legal/connectors/`
- `mcp_tools.py` (orchestrator) — DONE, sudah ada pattern `@tool` registration (lihat Fase 2)

## Referensi
- `services/whatsapp-bot-ai/MEMORY_DESIGN.md` § 8 (roadmap) & § 6.9 (Fase 2 durable)
- `docs/06-database/05-knowledge-rag-deep-dive.md` (arsitektur RAG existing)
- `docs/06-database/sop/SOP_EXTRACT_TANGGAL_DITERIMA_PUU.md` (proses PUU)
- `mcp-unified/agents/profiles/legal/connectors/agent_knowledge_bridge.py`
- `mcp-unified/knowledge/stores/pgvector.py`
- `mcp-unified/knowledge/rag_engine.py`

---

*Status: 🟡 Klarifikasi awal — menunggu jawaban user*
