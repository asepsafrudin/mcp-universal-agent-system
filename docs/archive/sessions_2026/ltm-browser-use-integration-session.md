# LTM: MCP Unified — Integrasi Browser-Use (AI-Driven Browser Agent) (2026-08-06)

## Status Terakhir (2026-08-06 09:57 WIB)
- **Status:** **SUCCESS** ✅ - Browser-use (AI-driven browser agent) berhasil diintegrasikan ke `mcp-unified` sebagai engine browser kedua.
- Service `mcp-unified` aktif, healthy, 112 tools tersedia, bootstrap ready tanpa error.

## Konteks
- User meminta laporan status skill/tools agentic browser berbasis Playwright di mcp-unified.
- Audit menemukan: 9 tools browser Playwright (`tools/browser/*`) terdaftar di `tools.base.tool_registry` (class-based) yang TIDAK terhubung ke `execution.registry` (function-based) yang digunakan MCP Server SSE.
- Akibatnya tools browser TIDAK ter-expose di MCP runtime (0 browser tools di execution.registry).

## Perbaikan 1: Bridge Registrasi Tools Browser (Opsi 2)
| File | Deskripsi |
|------|-----------|
| `tools/browser/registry_bridge.py` (BARU) | Bridge registrasi tools browser class-based → `execution.registry` (function-based). Membuat wrapper async yang memanggil `execute()` dengan `Task`/`TaskResult` contract. |
| `core/bootstrap.py` | Menambahkan blok `5f2` yang memanggil `register_browser_tools(registry)` saat inisialisasi komponen. |

**Hasil**: 9 tools browser (`browser_navigate`, `browser_snapshot`, `browser_extract`, `browser_action`, `browser_task`, `browser_screenshot`, `browser_wait`, `browser_session`, `browser_script`) ter-registrasi di `execution.registry`. `tools_available` naik dari 103 → 112.

## Perbaikan 2: Integrasi Browser-Use (AI-Driven Browser Agent)
**Konteks**: User bertanya apakah agent-browser adalah teknologi terbaru. Referensi menunjukkan teknologi browser agentic modern (Agno+BrowserOS, OpenClaw, smolagents, OpenAI Agents SDK, LangGraph, Vercel Agent Browser, BrowserOS, Dify).

**Temuan**:
- `agno.tools.browser` TIDAK tersedia di agno 2.8.7 (hanya core framework).
- `browser-use` 0.11.13 SUDAH terinstall di `.venv` dan berfungsi.
- LangGraph 1.2.9 terinstall & aktif di `services/ai-orchestrator/graph.py` (orchestrasi percakapan).
- Serena sudah punya integrasi Agno (`deployments/services/serena/src/serena/agno.py`).

**Keputusan**: Integrasi **browser-use** sebagai engine browser kedua (AI-driven, LLM-based).

| File | Deskripsi |
|------|-----------|
| `core/browser/adapters/browser_use_adapter.py` (BARU) | Adapter browser-use. Method: `navigate()`, `get_interactive_elements()`, `perform_action()`, `execute_task()`, `stop()`. LLM auto-select: OpenAI gpt-4o → Groq llama-3.3-70b → Ollama llama3.1. |
| `core/browser/router.py` | Menambahkan `bu_score` untuk browser-use. Decision: Playwright > browser-use > agent-browser. `task` → browser-use, SPA-heavy → browser-use, anti-bot → agent-browser. |
| `tools/browser/action.py` | Fallback chain: Playwright → browser-use → agent-browser. |
| `tools/browser/task.py` | Primary: browser-use, fallback: agent-browser. |

## Arsitektur Browser Orchestrator (3 Engine)
```
Request → Router (3-engine scoring)
  ├── Playwright (primary) — cepat, DOM-based, hemat token
  ├── Browser-Use (AI-driven) — LLM memahami halaman, task natural language
  └── Agent-Browser (fallback) — visual/OCR, tangguh anti-bot
```

## Verifikasi
- Router tests: `navigate`→playwright, `task`→browser-use, `#css`→playwright, `@e1`→agent-browser, anti-bot→agent-browser, SPA-heavy→browser-use.
- LLM: ChatOpenAI gpt-4o tersedia (OPENAI_API_KEY & GROQ_API_KEY set).
- Service: active, healthy, 112 tools, ready: true, bootstrap_error: null.
- Tidak ada error aplikasi di journalctl.

## Dependencies
- `agno` 2.8.7 (diinstall di `.venv` untuk integrasi Serena)
- `browser-use` 0.11.13 (sudah ada)
- `playwright` 1.58.0 (sudah ada)
- `agent-browser` CLI 0.27.0 (sudah ada)
- `langgraph` 1.2.9 (sudah ada, untuk ai-orchestrator)

## LTM ID
`LTM-BU-20260806`