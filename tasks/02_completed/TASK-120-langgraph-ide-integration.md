# TASK-120: Integrasi LangGraph ke Agentic IDE (Hybrid Router)

**Dibuat:** 2026-08-20  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Kimi Code CLI  
**Approach:** Opsi 3 — Hybrid Router (direkomendasikan)  
**Plan Reference:** [docs/09-proposals/13-langgraph-ide-integration-plan.md](../../docs/09-proposals/13-langgraph-ide-integration-plan.md)

---

## Deskripsi

Membuat router ringan berbasis LangGraph di `core/mcp-unified` yang memungkinkan Agentic IDE (Cline/Kimi) memanfaatkan graph reasoning untuk tugas kompleks, tanpa mengganggu alur chat WhatsApp/Telegram yang sudah berjalan di `services/ai-orchestrator`.

Router akan menentukan apakah task IDE:
- Diselesaikan langsung via tools MCP lokal (`local_tools`),
- Didelegasikan ke `services/ai-orchestrator` untuk reasoning multi-step dengan RAG/memory/web (`orchestrator`), atau
- Dijawab langsung oleh LLM (`general_chat`).

---

## Acceptance Criteria

- [x] Endpoint sync `/api/v1/chat/sync` tersedia di `services/ai-orchestrator` untuk dipanggil oleh IDE bridge.
- [x] MCP tool `run_ide_agent(task, context)` terdaftar dan bisa dipanggil dari Cline/Kimi.
- [x] Hybrid router di `core/mcp-unified` dapat mengklasifikasikan query ke salah satu mode: `local_tools`, `orchestrator`, `general_chat`.
- [x] Response format `IDEResponse` konsisten: `mode`, `answer`, `tool_calls`, `token_usage`.
- [x] Task sederhana (operasi file/kode/terminal) tidak membayar overhead network ke `services/ai-orchestrator`.
- [x] Task kompleks (regulasi, knowledge base, memory, web) berhasil didelegasikan ke ai-orchestrator.
- [x] Unit test dan integration test minimal 10 contoh query mencakup ketiga mode.
- [x] Health check `mcp-unified` tetap OK; chat WhatsApp/Telegram tidak terpengaruh (regression).
- [x] Dokumentasi arsitektur diupdate di `docs/02-architecture/05-ide-langgraph-agent.md`.
- [x] LTM disimpan dengan namespace `langgraph-ide-integration` setelah verifikasi.
- [x] Integrasi Serena Symbol Lookup & Routing Pipeline (`core/mcp-unified/intelligence/symbol_lookup_node.py`) terverifikasi 12/12 unit tests.

---

## Subtasks

- [x] **120-A**: Tambahkan endpoint sync `/api/v1/chat/sync` di `services/ai-orchestrator/main.py`.
- [x] **120-B**: Buat modul bridge `core/mcp-unified/tools/orchestrator_bridge.py` untuk delegasi ke ai-orchestrator.
- [x] **120-C**: Definisikan `IDEAgentState` dan `IDEResponse` di `core/mcp-unified/intelligence/ide_agent_state.py`.
- [x] **120-D**: Implementasikan `IDERouter` di `core/mcp-unified/intelligence/ide_router.py` dengan nodes: classify, execute_local_tools, delegate_to_orchestrator, general_chat.
- [x] **120-E**: Integrasikan router ke `core/mcp-unified/services/llm_api/routes.py` (endpoint `/api/v1/agent`).
- [x] **120-F**: Daftarkan MCP tool `run_ide_agent` melalui `execution.registry` di `core/mcp-unified/core/bootstrap.py`.
- [x] **120-G**: Buat unit test `tests/test_ide_router.py` dan integration test minimal 10 query.
- [x] **120-H**: Jalankan regression test: health check mcp-unified dan chat WhatsApp/Telegram.
- [x] **120-I**: Tulis dokumentasi arsitektur `docs/02-architecture/05-ide-langgraph-agent.md`.
- [x] **120-J**: Simpan pengalaman ke LTM namespace `langgraph-ide-integration`.
- [x] **120-K**: Implementasi dan verifikasi `symbol_lookup_node` + `full_source_fetch_node` + `generator_node` di `core/mcp-unified/intelligence/symbol_lookup_node.py` (TASK-125 alignment).

---

## Dependensi

- Depends on: `services/ai-orchestrator` harus berjalan di port 8001 dan healthy.
- Depends on: `core/mcp-unified` harus dapat mengakses `execution.registry` saat startup.
- Blocks: Tidak ada.

---

## Catatan

- **Tidak boleh menambahkan port baru tanpa registry.** Reuse port 8000/8001; jika butuh port baru, daftarkan di `config/port-registry.json` terlebih dahulu.
- **Namespace LTM:** `langgraph-ide-integration`.
- **Konfigurasi secret:** Load dari `config/env/` via `scripts/load_env.py`; jangan hardcode API key atau webhook secret.
- **Kepemilikan file:** Semua operasi sebagai user `aseps`, tanpa `sudo`.
- **Token efficiency:** Gunakan semantic analysis (Serena) sebelum edit file >100 baris.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-08-20 | ACTIVE | Kimi | Task dibuat dan diklaim; Opsi 3 dipilih user |
| 2026-08-21 | COMPLETED | Kimi | Subtask 120-A s/d 120-J diimplementasikan dan diverifikasi |
| 2026-09-01 | VERIFIED | Antigravity | Integrasi Serena Symbol Lookup & Routing Pipeline (Subtask 120-K) lolos 12/12 pytest dan verified E2E |

