# 05 — IDE LangGraph Agent (Hybrid Router)

**Task:** TASK-120  
**Status:** HISTORIS / SUPERSEDED (Monolit `core/mcp-unified` `:8000` dipensiunkan pada TASK-314, 2026-11-25; orkestrasi aktif di `services/ai-orchestrator` menggunakan Microsoft Agent Framework / MAF v1.19.0)  
**Last Updated:** 2026-12-15

> **Catatan Arsitektur (Rekonsiliasi PRD v3.1 / TASK-358):** Dokumen ini dipertahankan sebagai rekam sejarah desain `IDERouter` pada masa monolit `core/mcp-unified`. Klien IDE saat ini terhubung langsung ke 11 server modular di `servers/` melalui transport stdio (`servers.stdio_runner`), dan runtime orkestrasi produksi berada di `services/ai-orchestrator` berbasis MAF v1.19.0.

---

## Tujuan

Menyediakan **orchestrator reasoning berbasis LangGraph** untuk Agentic IDE (Cline/Kimi) yang berjalan di dalam `core/mcp-unified`, tanpa mengganggu alur chat WhatsApp/Telegram yang sudah ada di `services/ai-orchestrator`.

---

## Arsitektur High-Level

```mermaid
graph TD
    IDE[Cline/Kimi IDE] -->|POST /api/v1/agent| SSE[mcp-unified SSE Server<br/>port 8000]
    SSE --> Router[IDERouter<br/>LangGraph]
    Router --> Classify{Classify Task}
    Classify -- file/shell/code --> Local[local_tools<br/>ReAct + MCP tools]
    Classify -- regulasi/memory/web --> Orchestrator[orchestrator<br/>call_ai_orchestrator_sync]
    Classify -- general --> Chat[general_chat<br/>Direct LLM]
    Local --> Response[IDEResponse]
    Orchestrator --> Response
    Chat --> Response
    Response --> IDE

    Orchestrator -.->|POST /api/v1/chat/sync| AI[services/ai-orchestrator<br/>port 8001]
```

---

## Komponen

| Komponen | File | Tanggung Jawab |
|----------|------|----------------|
| `IDERouter` | `core/mcp-unified/intelligence/ide_router.py` | LangGraph workflow: classify → execute |
| `IDEAgentState` / `IDEResponse` | `core/mcp-unified/intelligence/ide_agent_state.py` | State & response schema |
| `call_ai_orchestrator_sync` | `core/mcp-unified/tools/orchestrator_bridge.py` | Delegasi ke ai-orchestrator |
| `/api/v1/agent` | `core/mcp-unified/mcp_server_sse.py` | HTTP endpoint untuk IDE |
| Sync endpoint | `services/ai-orchestrator/main.py` | Endpoint sync untuk IDE caller |
| Tests | `tests/test_ide_router.py` | Unit & integration tests |

---

## Routing Logic

Router mengklasifikasikan task ke tiga mode berdasarkan keyword heuristic:

| Mode | Trigger Keyword | Jalur Eksekusi |
|------|-----------------|----------------|
| `local_tools` | file, read, write, code, grep, shell, run, pytest, dll. | ReAct agent dengan tools dari `execution.registry` |
| `orchestrator` | regulasi, UU, perda, pasal, knowledge, memory, web, kontak, jam, tanggal, dll. | Delegasi ke `services/ai-orchestrator` via `/api/v1/chat/sync` |
| `general_chat` | sapaan, penjelasan umum, dll. | Direct LLM call |

---

## Endpoint

### `POST /api/v1/agent`

**Request:**
```json
{
  "task": "jam berapa sekarang",
  "context": "opsional: konteks tambahan",
  "user_id": "ide-agent",
  "conversation_id": "uuid-opsional"
}
```

**Response:**
```json
{
  "status": "ok",
  "mode": "orchestrator",
  "answer": "Saat ini pukul 10:00.",
  "tool_calls": [
    {"tool": "call_ai_orchestrator_sync", "arguments": {...}, "result": "status=ok", "success": true}
  ],
  "token_usage": {},
  "request_id": "uuid",
  "error": ""
}
```

---

## Konfigurasi & Secret

- `OPENAI_API_KEY` — digunakan untuk node `general_chat` dan `local_tools` ReAct agent.
- `MCP_WEBHOOK_SECRET` atau `WEBHOOK_SECRET` — digunakan oleh bridge untuk memanggil ai-orchestrator.
- Tidak ada hardcoded secret di kode; semua di-load dari `config/env/` via `scripts/load_env.py`.

---

## Integrasi dengan AI Orchestrator

Agar bridge bisa memanggil `services/ai-orchestrator` secara synchronous, ditambahkan endpoint baru:

- `POST /api/v1/chat/sync` di `services/ai-orchestrator/main.py`
- Menjalankan LangGraph pipeline dan mengembalikan response text langsung
- Tidak mengirim webhook (IDE menerima response via HTTP body)
- Chat WhatsApp/Telegram tetap menggunakan endpoint async `/api/v1/chat` yang lama

---

## MCP Tool

Selain endpoint HTTP, `run_ide_agent` juga terdaftar sebagai MCP tool melalui `execution.registry` saat bootstrap. Ini memungkinkan Cline/Kimi memanggil router sebagai tool standar.

---

## Cara IDE Memicu Router

Agar IDE otomatis mendelegasi task multi-step ke router, kedua IDE rules telah diperbarui:

- **Cline/Kimi** — lihat section **"🧠 SECOND-BRAIN / IDE HYBRID ROUTER"** di `/.clinerules`.
- **Cursor IDE** — lihat section **"🧠 IDE HYBRID ROUTER (Second-Brain)"** di `core/mcp-unified/.cursorrules`.
- **Prompt template & contoh lengkap** — `docs/00-meta/14-ide-second-brain-prompt.md`.

Ringkasnya, IDE akan memanggil `run_ide_agent(task, context, user_id, conversation_id)` sebagai langkah pertama jika task memenuhi salah satu kriteria: multi-step (>3 langkah), butuh RAG/memory/web, coding kompleks, atau ambigu.

---

## Testing

```bash
# Unit tests
PYTHONPATH=core/mcp-unified .venv/bin/python -m pytest tests/test_ide_router.py -v -k "not integration"

# Integration test (membutuhkan mcp-unified & ai-orchestrator running)
PYTHONPATH=core/mcp-unified .venv/bin/python -m pytest tests/test_ide_router.py -v -m integration
```

---

## Batasan & Next Improvement

1. **Keyword heuristic** saat ini deterministik; bisa diganti dengan LLM-based classifier untuk akurasi lebih baik.
2. **Token usage** belum di-track secara detail di setiap node.
3. **local_tools** belum memiliki persona khusus IDE (misalnya preferensi edit minimal).
4. **Fallback** jika ai-orchestrator down belum otomatis ke `local_tools`.

---

## Referensi

- [Plan Detail](../../docs/09-proposals/13-langgraph-ide-integration-plan.md)
- [Task File](../../tasks/01_active/TASK-120-langgraph-ide-integration.md)
