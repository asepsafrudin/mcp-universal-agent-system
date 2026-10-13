# Postmortem: Stack LLM Broken — `httpx2`/`openai` Fork Transport Mismatch

**Tanggal:** 2026-10-13  
**Status:** Resolved (fix di-apply live)  
**Layanan terdampak:** `mcp-ai-orchestrator` (LLM calls WhatsApp/Telegram/IDE)  
**Ditemukan saat:** TASK-188 — verifikasi wiring `get_llm` (frontend agent routing)

---

## Ringkasan

Semua panggilan LLM HTTPS eksternal dari orchestrator gagal dengan `AssertionError` (`assert isinstance(request.stream, …ByteStream)`). Menyentuh OpenAI, Groq, **dan** OpenRouter — rantai default maupun routing frontend. Service berjalan "active" tapi LLM call rusak diam-diam (modul lama di memori masking bug).

## Gejala

- `langchain_openai.ChatOpenAI.ainvoke()`/`.invoke()` → `AssertionError` di `httpx/_transports/default.py` (`assert isinstance(request.stream, AsyncByteStream)`).
- Raw `openai.OpenAI().chat.completions.create()` → `TypeError` (response `None`).
- Default chain (gpt-4o, mixtral) **dan** frontend routing (OpenRouter) sama-sama gagal → **bukan** masalah satu provider.
- Running service tampak sehat (`/health` ok) karena modul di-import sebelum bug ter-trigger / masking di memori.

## Root cause

- `.venv` punya **forked stack**: `openai 3.19.2` (fork — punya fitur `live`/`skills`/`agents`) mewajibkan `httpx2 2.13.1` (fork). `httpx2` memakai `httpcore2` sendiri, tapi transport default `AsyncClient`-nya **mendelegasikan ke `httpx` asli** (`httpx/_transports/default.py`).
- Type mismatch: `httpx2.Request.stream` bertipe ByteStream httpx2, BUKAN `httpx.AsyncByteStream` → assertion di transport httpx gagal.
- `httpx2` tidak mendeklarasikan dependensi `httpx` (hanya `httpcore2`), jadi upgrade `httpx` (0.28.1) tak diikat → kompatibilitas transport rusak. Bukti: downgrade `httpx` ke 0.27.2 **tidak** memperbaiki (assertion tetap).

## Cakupan dampak

Banyak package depend pada fork `openai` (`Required-by`: `langchain-openai`, `browser-use`, `crewai`, `litellm`, `openhands-ai`, `agent-framework-openai`, `instructor`, `mcp-aseps`, `mcp-unified-advanced-features`) → **tidak bisa di-uninstall/diganti** tanpa cascade-break. `langchain_openai 1.3.4` + `langchain-core 1.5.2` juga versi non-standar (fork).

## Investigasi

1. `pip show`: identifikasi `httpx2 2.13.1` `Required-by` `openai 3.19.2`; `httpx 0.28.1` (real) `Required-by` banyak package.
2. **Hipotesis 1 (salah):** `httpx 0.28` tak kompatibel dgn `httpx2` → downgrade `httpx==0.27.2`. **Gagal** (assertion tetap; + melanggar `cdp-use>=0.28.1`). Direvert ke 0.28.1.
3. Baca `openai/_httpx2.py`: fork mendukung **legacy httpx client** (`is_legacy_httpx_async_client`, `normalize_*`) — jalur alternatif bila di-pass real `httpx` client.
4. **Hipotesis 2 (benar):** pass real `httpx.AsyncClient`/`httpx.Client` ke `ChatOpenAI` → paksa jalur legacy httpx (real httpx Request + transport) → assertion lolos. **Terverifikasi** (OpenRouter ainvoke OK).

## Fix

**Injeksi real `httpx.Client`/`AsyncClient` ke semua `ChatOpenAI`** — tanpa ganti versi package apa pun.

- `services/ai-orchestrator/graph.py`:
  - Helper `_real_httpx_clients(timeout=60)` (shared, lazy, connection pooling) → inject ke `get_llm` default chain (OpenAI/Groq/Ollama via `common` dict), `_frontend_llm` (OpenRouter/OpenAI fallback), dan briefing (line 899).
- `services/ai-orchestrator/memory_extract.py`: shared `_MEM_HTTPX_SYNC/_ASYNC` + inject ke `ChatOpenAI` extract.
- Bonus: update Groq model decommissioned (`mixtral-8x7b-32768`→`llama-3.3-70b-versatile`, `llama3-8b-8192`→`llama-3.1-8b-instant`).

## Verifikasi

- frontend-designer `qwen/qwen3-32b` (OpenRouter) `ainvoke` → OK.
- frontend-critic `gemini-2.5-flash` (OpenRouter) `ainvoke` → OK.
- default OpenAI `gpt-4o` → 429 (no credits — billing, **bukan stack**).
- Groq `llama-3.3-70b-versatile` → 404 (workspace key project-mismatch — **bukan stack**).
- `py_compile` bersih (graph + memory_extract).
- Apply: restart `mcp-ai-orchestrator.service` (SIGKILL, `User=aseps`, `Restart=always`) → respawn, `/health` `status:ok` (groq_api_key/mcp_init/webhook_secret `true`).

## Sisa & risiko

- **Bukan bug stack (provider config):** OpenAI no-credits (429); workspace Groq key ≠ project yang enabled (404) — perlu tambah kredit / swap key ke project yang model-nya enabled.
- Forked stack (`openai 3.19.2`/`httpx2 2.13.1`) tetap **load-bearing** — jangan uninstall/upgrade tanpa rekonsiliasi penuh + re-test browser-use/crewai/litellm/openhands.
- Bila `langchain_openai`/`openai`/`httpx` di-upgrade nanti, re-test jalur LLM (helper `_real_httpx_clients` mungkin tak diperlukan lagi bila fork bermigrasi ke httpx asli).
- Opsi multi-provider tercatat di skill `frontend-design` §Model (OpenRouter primer — reliably works).

## Pelajaran

- **Forked/vendored dependency bisa rusak diam-diam** — `httpx2` tak pin `httpx`; upgrade `httpx` tak terdeteksi merusak transport.
- **Running process masking bug** — service "active" ≠ LLM call bekerja; bug baru muncul saat restart/import baru. Wajib ada **smoke-test LLM call** pasca-deploy.
- **Multi-provider fallback menyelamatkan** — OpenRouter reliably works; jika hanya OpenAI/Groq, agent lumpuh total.
- **Fix elegan: gunakan jalur yang sudah didukung** (legacy httpx) daripada melawan fork — minim risiko, no version change.

## Referensi

- Skill: `.agents/skills/runpod-manager/SKILL.md` §6 (provisioning), `.commandcode/skills/frontend-design/SKILL.md` §Model.
- Task: `tasks/01_active/TASK-188-frontend-agent-impeccable.md` (log), `tasks/05_status_reports/TASK-188-status.md` follow-up #4.
- RunPod GraphQL manage endpoints: https://docs.runpod.io/sdks/graphql/manage-endpoints
