# 04-browser-orchestrator — Arsitektur Browser Automation

## 🏗️ System Overview
Browser Orchestrator adalah sub-sistem di dalam Layer Core & Tools MCP Unified yang memberikan agen kemampuan untuk menavigasi, mengekstrak, dan berinteraksi dengan antarmuka web modern (SPA, Javascript-heavy, Captcha-protected).

Arsitekturnya dibangun dengan prinsip **Graceful Degradation** dan **Intelligent Routing**, menggunakan tiga engine secara tandem:
1. **Playwright (Primary)**: Eksekusi sangat cepat, deterministik, bekerja di layer DOM.
2. **Browser-Use (AI-driven)**: Memahami halaman via LLM (OpenAI/Groq/Ollama), cocok untuk task natural language & SPA kompleks. Hemat token karena DOM-based.
3. **Agent-Browser (Fallback)**: Lambat namun tangguh, bekerja di layer visual/hybrid (OCR) untuk elemen yang dirender rumit atau terlindungi.

## 🔄 Alur Eksekusi (Workflow)
```mermaid
graph TD
    Request[Task: Browser Action] --> Router{Intelligent Router}
    Router -- Score Playwright > Agent --> PW[Playwright Adapter]
    Router -- Score Agent > Playwright --> AB[Agent-Browser Adapter]
    
    PW --> SuccessPW{Success?}
    SuccessPW -- Yes --> Result[Return TaskResult]
    SuccessPW -- Timeout/Hidden --> Fallback[Fallback Handler]
    Fallback --> AB
    
    AB --> SuccessAB{Success?}
    SuccessAB -- Yes --> Result
    SuccessAB -- No --> Error[Return Failure]
```

## 🧩 Komponen
- `core/browser/adapters/`: Berisi implementasi konkrit `playwright_adapter.py` dan `agent_browser_adapter.py`. Keduanya mewarisi `BaseBrowserAdapter`.
- `core/browser/router.py`: Menentukan engine awal secara dinamis berdasarkan kompleksitas selector (`spa_heavy`, `anti_bot`).
- `core/browser/fallback_handler.py`: Mekanisme perlindungan error.
- `tools/browser/`: Berisi 9 implementasi standar MCP Tool (navigate, action, extract, dll) yang memanggil komponen di atas.
- `tools/browser/registry_bridge.py`: Bridge registrasi tools browser ke `execution.registry` (function-based) agar tersedia di MCP runtime (SSE/stdio). Dipanggil dari `core/bootstrap.py` saat inisialisasi komponen.
- `core/browser/adapters/browser_use_adapter.py`: Adapter untuk browser-use (AI-driven browser agent berbasis LLM). Mendukung `navigate`, `get_interactive_elements`, `perform_action`, `execute_task`. LLM dipilih otomatis: OpenAI → Groq → Ollama.

## 🔌 Registrasi Runtime (2026-08-06)
Tools browser terdaftar di `execution.registry` via `tools/browser/registry_bridge.py`:
- `browser_navigate`, `browser_snapshot`, `browser_extract`, `browser_action`, `browser_task`
- `browser_screenshot`, `browser_wait`, `browser_session`, `browser_script`

Bridge membuat wrapper async function yang memanggil tool class-based (`tools.base.tool_registry`) dengan `Task`/`TaskResult` contract, lalu mendaftarkannya ke `execution.registry` dengan kategori `browser`.

## 🤖 Integrasi Browser-Use (2026-08-06)
Browser-use (AI-driven browser agent) diintegrasikan sebagai engine kedua:
- **Adapter**: `core/browser/adapters/browser_use_adapter.py`
- **Router**: `core/browser/router.py` — menambahkan scoring `bu_score` untuk browser-use
- **Action**: `tools/browser/action.py` — fallback Playwright → browser-use → agent-browser
- **Task**: `tools/browser/task.py` — primary browser-use, fallback agent-browser
- **LLM**: OpenAI gpt-4o (primary) → Groq llama-3.3-70b → Ollama llama3.1 (lokal)

Routing decision:
- `navigate` → Playwright (cepat, hemat token)
- `task` (natural language) → Browser-Use (AI-driven)
- `action` dengan `#css` → Playwright
- `action` dengan `@e1` → Agent-Browser
- `action` anti-bot → Agent-Browser
- `action` SPA-heavy → Browser-Use

## 🔗 Referensi
- **LTM Session**: LTM-BO-20260604
