Sekarang saya akan membuat rencana detail yang komprehensif untuk Anda. Berdasarkan analisis struktur saat ini vs repository referensi, berikut adalah **Rencana Perbaikan MCP Unified**:

---

## 📋 RENCANA PERBAIKAN MCP UNIFIED — Modular Multi-Server Architecture

### 🎯 Tujuan Utama

Mengubah arsitektur **monolitik FastAPI** menjadi **modular multi-server** (8 server terpisah) dengan pendekatan **local-first SQLite + sqlite-vec** untuk efisiensi token, portabilitas, dan integrasi editor (Claude Desktop, Cline, Cursor, VS Code).

---

### 📊 Perbandingan Arsitektur

| Aspek              | **Saat Ini (Monolitik)**  | **Target (Modular)**                                                                     |
| ------------------ | ------------------------- | ---------------------------------------------------------------------------------------- |
| **Struktur**       | 1 server FastAPI besar    | 8 server independen + shared libs                                                        |
| **Storage**        | PostgreSQL + pgvector     | SQLite + sqlite-vec (768-dim) + FTS5                                                     |
| **Embeddings**     | Remote API / custom       | **Ollama** (nomic-embed-text, default localhost:11434)                                   |
| **Deployment**     | Systemd service tunggal   | Docker Compose + Makefile + scripts                                                      |
| **Editor Config**  | Tidak terstandarisasi     | Universal: `mcp_universal.json`, `claude_desktop_config.json`, `cline_mcp_settings.json` |
| **Observability**  | Health check dasar        | Per-server health endpoint + structured logging                                          |
| **Skills**         | Integrated di tools       | **Separate Skills Server** (procedural memory registry)                                  |
| **Document/OCR**   | Terintegrasi di knowledge | **Dedicated Document Server** (PP-StructureV3, Vision)                                   |
| **Decision Layer** | Tidak ada                 | **SemIf/JEV-CPU Decision Server** (triage, risk assessment)                              |
| **Orchestrator**   | AI Orchestrator service   | **MAF Orchestrator Server** (routing, execution mgmt)                                    |

---

### 🏗️ 8 Server Modular (sesuai referensi)

```
mcp-unified/
├── servers/
│   ├── orchestrator/     # MAF Orchestrator - routing & execution mgmt
│   ├── decision/         # SemIf (JEV-CPU) - triage, risk assessment, routing
│   ├── core/             # Filesystem, shell, system, web, security tools
│   ├── memory/           # LTM + Hindsight Engine (SQLite + sqlite-vec + FTS5)
│   ├── knowledge/        # Workspace RAG: indexing, chunking, hybrid search
│   ├── document/         # Document extraction, OCR vision, PDF processing
│   ├── skills/           # Procedural memory / skill registry + semantic recall
│   └── bridge/           # External integrations: Gmail, Telegram, Gemini, Vision, MikroTik
├── shared/               # Shared libraries (config, embeddings, redis, logging, security)
├── config/               # Universal editor configs
├── scripts/              # start-all.sh, stop-all.sh, backup.sh, setup-vscode.sh
├── data/                 # SQLite databases (memory_v2.db, knowledge_v2.db, skills_v2.db)
├── tasks/                # Task control center
├── tests/                # Pytest suite
├── workspace/            # Sandbox environment
├── docker-compose.yml    # Orchestration
├── Makefile              # install, dev, test, lint, format, clean, start, stop, backup
├── pyproject.toml        # Modern Python packaging
└── .env.example          # Template environment
```

---

### 🔄 Tahapan Implementasi (9 Phase)

#### **Phase 1: Foundation & Shared Infrastructure** (Week 1)

- [ ] Setup `shared/` library: config loader, embedding client (Ollama), Redis cache, logging, security
- [ ] Create `pyproject.toml` dengan modern packaging (PEP 621)
- [ ] Create `.env.example` dengan semua environment variables
- [ ] Setup `data/` directory structure untuk SQLite databases
- [ ] Create base `Makefile` dengan targets: install, dev, test, lint, format, clean

#### **Phase 2: Core Server (Filesystem + Shell + System)** (Week 1-2)

- [ ] Extract file tools (`list_dir`, `read_file`, `write_file`) → `servers/core/tools/file/`
- [ ] Extract shell tools (`run_shell`) → `servers/core/tools/shell/`
- [ ] Add system tools (process, network, disk info)
- [ ] Add web tools (fetch, search)
- [ ] Add security tools (validation, sanitization)
- [ ] Create FastAPI app dengan auto-discovery registry
- [ ] Health endpoint: `GET /health`

#### **Phase 3: Memory Server (LTM + Hindsight)** (Week 2)

- [ ] Migrate dari PostgreSQL → **SQLite + sqlite-vec + FTS5**
- [ ] Schema: `memories` table dengan vector column (768-dim), FTS5 untuk full-text
- [ ] Implement Ollama embedding client (nomic-embed-text)
- [ ] Tools: `memory_save`, `memory_search`, `memory_list`, `memory_delete`, `memory_quantize`
- [ ] Hindsight Engine: automatic pattern extraction dari conversations
- [ ] Namespace isolation (wajib per project)

#### **Phase 4: Knowledge Server (Workspace RAG)** (Week 2-3)

- [ ] File indexing dengan chunking (semantic + fixed-size)
- [ ] Hybrid search: semantic (sqlite-vec) + keyword (FTS5)
- [ ] Tools: `knowledge_index`, `knowledge_search`, `knowledge_reindex`
- [ ] Project-based namespacing
- [ ] Incremental sync & change detection

#### **Phase 5: Skills Server (Procedural Memory)** (Week 3)

- [ ] Skill registry dengan semantic recall
- [ ] Schema: `skills` table (name, description, prompt_template, triggers, tools_required, examples)
- [ ] Tools: `skill_register`, `skill_recall`, `skill_list`, `skill_load`, `skill_update`, `skill_delete`
- [ ] Bulk load dari YAML/JSON registry directory
- [ ] Category & namespace filtering

#### **Phase 6: Document Server (OCR + PDF)** (Week 3-4)

- [ ] PP-StructureV3 untuk document parsing → Markdown
- [ ] OCR modes: vision, handwriting, fast, standard, deep, structured
- [ ] Support: images (jpg/png/bmp/tiff/webp) + PDF langsung
- [ ] Tools: `ocr_extract_text`, `ocr_parse_document`
- [ ] Structured extraction untuk financial/legal docs

#### **Phase 7: Bridge Server (External Integrations)** (Week 4)

- [ ] Gmail Bridge: list, send, get messages
- [ ] Telegram Bridge: send, get updates
- [ ] Gemini Bridge: generate text
- [ ] Vision Bridge: Google Cloud Vision OCR
- [ ] MikroTik Bridge: RouterOS REST + SSH
- [ ] Credential management dari `.env` (shared config)

#### **Phase 8: Decision + Orchestrator Servers** (Week 4-5)

- [ ] **Decision Server**: SemIf/JEV-CPU triage, risk assessment, decision routing
- [ ] **Orchestrator Server**: MAF (Master Agentic Framework) - task routing, execution management, agent coordination
- [ ] Inter-server communication via HTTP/SSE

#### **Phase 9: Deployment & Developer Experience** (Week 5)

- [ ] `docker-compose.yml` untuk semua 8 services + Ollama + Redis
- [ ] `scripts/start-all.sh`, `stop-all.sh`, `backup.sh`, `setup-vscode.sh`
- [ ] Universal editor configs: `config/mcp_universal.json`, `config/claude_desktop_config.json`, `config/cline_mcp_settings.json`
- [ ] Comprehensive test suite (unit + integration)
- [ ] Documentation: ARCHITECTURE.md, MEMORY.md, KNOWLEDGE.md, SKILLS.md, SECURITY.md, DEPLOYMENT.md

---

### 🛠️ Teknologi & Dependensi Baru

| Kategori          | Dependensi                                          |
| ----------------- | --------------------------------------------------- |
| **Vector DB**     | `sqlite-vec` (extension SQLite untuk vector search) |
| **Embeddings**    | `ollama-python` (client untuk Ollama local)         |
| **Full-text**     | SQLite FTS5 (built-in)                              |
| **Document**      | `paddleocr`, `ppstructure` (PP-StructureV3)         |
| **PDF**           | `pymupdf`, `pdfplumber`                             |
| **Packaging**     | `pyproject.toml` + `uv`/`pip`                       |
| **Orchestration** | `docker-compose`                                    |
| **Testing**       | `pytest`, `pytest-asyncio`, `httpx`                 |

---

### ⚠️ Risiko & Mitigasi

| Risiko                                     | Mitigasi                                                         |
| ------------------------------------------ | ---------------------------------------------------------------- |
| **Breaking changes** untuk existing agents | Maintain backward compatibility layer; gradual migration         |
| **SQLite concurrency**                     | WAL mode + connection pooling; read replicas untuk heavy read    |
| **Ollama dependency**                      | Fallback ke remote embeddings; health check Ollama sebelum start |
| **Migration data**                         | Write migration scripts; backup PostgreSQL → SQLite              |
| **Performance**                            | Benchmark sqlite-vec vs pgvector; tune chunk sizes               |

---

### ✅ Definition of Done per Phase

Setiap phase dianggap selesai ketika:

1. ✅ Server berjalan independen (stdio + SSE mode)
2. ✅ Health endpoint `/health` return 200
3. ✅ Tools terdaftar dan可被发现 via auto-discovery
4. ✅ Unit tests pass (>80% coverage)
5. ✅ Integration test dengan Cline/Claude Desktop pass
6. ✅ Documentasi di `docs/` terupdate

---

### 📦 Deliverables Akhir

1. **8 MCP servers** yang bisa dijalankan independen atau via docker-compose
2. **Universal editor configs** untuk Claude Desktop, Cline, Cursor, VS Code
3. **Makefile** dengan developer experience yang smooth
4. **Complete documentation** di `docs/` (6 file teknis + ARCHITECTURE.md)
5. **Test suite** yang comprehensive
6. **Migration guide** dari monolitik ke modular

---

### ❓ Pertanyaan Klarifikasi

Sebelum memulai, saya butuh konfirmasi Anda pada beberapa keputusan arsitektur:

1. **Prioritas Server**: Apakah semua 8 server dibutuhkan sekaligus, atau ada yang bisa di-defer (misal: Decision + Orchestrator nanti)?
2. **Storage Strategy**: Apakah benar-benar migrasi penuh ke SQLite, atau hybrid (PostgreSQL untuk production, SQLite untuk local dev)?
3. **Ollama**: Apakah Ollama sudah tersedia di environment, atau butuh setup via docker-compose?
4. **Existing Data**: Bagaimana migrasi data PostgreSQL existing (memory, knowledge) ke SQLite?
5. **Timeline**: Apakah ada deadline tertentu, atau bisa iterative per phase?

---

Apakah rencana ini selaras dengan visi Anda? Silakan berikan feedback atau pilih phase mana yang ingin dimulai duluan.
