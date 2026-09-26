# TASK-132: Migrasi & Penggantian OpenHands dengan Microsoft Agent Framework (MAF)

**Dibuat:** 2026-09-24  
**Status:** COMPLETED (100%)  
**Priority:** HIGH  
**Assignee:** AI Agent (Antigravity)  

---

## 🎯 Ringkasan Eksekutif

Mengganti integrasi runtime **OpenHands** (berbasis Docker sandbox & adapter sekunder) dengan **Microsoft Agent Framework (MAF)** sebagai core agent orchestration engine di ekosistem `/home/aseps/MCP`.

MAF menjadi fondasi sentral multi-agent karena:
1. **Native MCP di Level Inti**: Menyediakan `MCPStdioTool`, `MCPStreamableHTTPTool`, dan `MCPWebsocketTool` tanpa adapter layer pihak ketiga.
2. **Dua Arah (Consumer & Provider)**: Memungkinkan expose agent/workflow sebagai MCP server mandiri via `agent.as_mcp_server()`.
3. **Multi-Channel & Multi-Vendor**: Mendukung konektor first-party lintas model (Ollama lokal, Gemini, OpenAI, Anthropic, Bedrock, Azure Foundry) serta channel mapping (Telegram, WhatsApp, MCP, A2A).
4. **Enterprise Observability & State**: Checkpointing native, persistent session state, OpenTelemetry, dan guardrails terintegrasi.

---

## 📋 Acceptance Criteria

- [x] (Wajib) Menjalankan audit dependensi & lingkungan Python `.venv` tanpa penggunaan `sudo` (mematuhi protokol kepemilikan file `aseps:aseps`).
- [x] (Wajib) Menginstal dan memvalidasi SDK Microsoft Agent Framework di `/home/aseps/MCP/.venv/`.
- [x] (Wajib) Mengimplementasikan arsitektur Core MAF Hub di `core/agent-framework/` (client, registry, session, telemetry).
- [x] (Wajib) Menyediakan adapter 2-arah: Konsumsi tool dari `mcp-unified` dan expose agent sebagai server MCP via `agent.as_mcp_server()`.
- [x] (Wajib) Memigrasi handler Telegram & background supervisor dari OpenHands runner ke MAF agent runner.
- [x] (Wajib) Mengupdate `config/port-registry.json` dan unit systemd `mcp-supervisor.service` (User=aseps).
- [x] (Wajib) Memperbarui dokumentasi sistem (`docs/00-meta/`, `docs/02-architecture/`, `docs/04-operations/`) dan membuang dependensi OpenHands usang.

---

## 🧩 Subtasks Breakdown

### Fase 1: Environment Setup & Core MAF Scaffolding
- [x] **132-A**: Instalasi paket SDK Microsoft Agent Framework ke `/home/aseps/MCP/.venv/` dan verifikasi konektivitas model (Ollama lokal + Cloud providers). (Selesai: 2026-09-24)
- [x] **132-B**: Pembuatan direktori arsitektur `core/agent-framework/` dengan modul:
  - `client.py`: Konektor LLM multi-vendor.
  - `mcp_registry.py`: Dynamic tool connector (`MCPStdioTool`, `MCPStreamableHTTPTool`).
  - `session_store.py`: Persistent session state & SQLite/Postgres checkpointing.
  - `telemetry.py`: OpenTelemetry tracing & middleware guardrails.
  (Selesai: 2026-09-24, 4/4 smoke tests passed via test_maf_core.py)

### Fase 2: Bidirectional MCP & Sub-Agent Conversion
- [x] **132-C**: Implementasi bidirectional agent server menggunakan `agent.as_mcp_server()` untuk membungkus sub-agen (Legal Evaluator, ND Laporan Generator, Memory/Knowledge Manager). (Selesai: 2026-09-24, teruji via core/agent-framework/bidirectional_server.py)
- [x] **132-D**: Pembuatan MAF Coding & Task Agent sebagai drop-in replacement tool eksekusi OpenHands (`run_coding_task`). (Selesai: 2026-09-24, teruji via core/agent-framework/code_agent.py & test_maf_phase2.py)
- [x] **132-ADV**: Rangkaian Advanced Testing Suite (Protocol Handshake, Cross-channel Identity Mapping, Adversarial DLP & Storage Guardrails Stress Test) lulus 100% via `test_maf_advanced.py`.

### Fase 3: Integrasi Service & Channel Router
- [x] **132-E**: Refactor `services/telegram-bot/handlers/coding_handler.py` dan `services/ai-orchestrator/graph.py` untuk mengarahkan eksekusi task ke MAF Engine. (Selesai: 2026-09-24)
- [x] **132-F**: Konfigurasi Multi-Channel Router (Telegram, Baileys WA, Web Korespondensi) dengan identity session mapping. (Selesai: 2026-09-24, teruji via core/agent-framework/channel_router.py)
- [x] **132-G**: Update script supervisor `scripts/run_supervisor.py` dan unit service `scripts/mcp-supervisor.service` (bebas dependency Docker). (Selesai: 2026-09-24, dieksekusi sukses)

### Fase 4: Decommissioning OpenHands & Documentation Hygiene
- [x] **132-H**: Deaktivasi runtime script OpenHands (`scripts/run_openhands_antigravity.py` dialihkan ke MAFCodeAgent). (Selesai: 2026-09-24)
- [x] **132-I**: Pembersihan alokasi port OpenHands di `config/port-registry.json` (Port 8108 dialokasikan ulang ke MAF). (Selesai: 2026-09-24)
- [x] **132-J**: Update dokumen panduan agent (`docs/00-meta/02-agent-operational-rules.md`, `docs/00-meta/03-tool-priority-guide.md`, `tasks/template.md`). (Selesai: 2026-09-24)
- [x] **132-K**: Verifikasi end-to-end multi-agent flow & pembuatan LTM snapshot migrasi di `storage/admin_data/ltm_snapshots/` dan database LTM pgvector (`antigravity`). (Selesai: 2026-09-24)

---

## 🔗 Dependensi

- **Depends on:** `TASK-108` (Migrasi Baileys WA), `TASK-120` (LangGraph/Hybrid Router)
- **Blocks:** Peningkatan fitur autonomous multi-channel agent generasi berikutnya.

---

## ⚠️ Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|:---|:---|:---|
| Sandbox isolation hilang saat OpenHands Docker dimatikan | Eksekusi file lokal tanpa isolasi container | Terapkan middleware guardrails MAF + batasan tool path whitelist & safe shell executor |
| Breaking change pada Telegram bot coding trigger | Handler error saat user memanggil `/code` atau task coding | Buat shim layer kompatibilitas input/output sebelum OpenHands dipadamkan |
| Perbedaan format token/tool schema MAF | Tool call error pada model non-OpenAI | Gunakan abstraction layer konektor model resmi MAF dan uji live pada Ollama + Gemini |

---

## 📝 Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|:---|:---|:---|:---|
| 2026-09-24 | ACTIVE | Antigravity Agent | Task diinisialisasi berdasarkan arsitektur migrasi OpenHands -> MAF |
