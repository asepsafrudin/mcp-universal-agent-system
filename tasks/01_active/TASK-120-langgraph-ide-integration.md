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

- [ ] Endpoint sync `/api/v1/chat/sync` tersedia di `services/ai-orchestrator` untuk dipanggil oleh IDE bridge.
- [ ] MCP tool `run_ide_agent(task, context)` terdaftar dan bisa dipanggil dari Cline/Kimi.
- [ ] Hybrid router di `core/mcp-unified` dapat mengklasifikasikan query ke salah satu mode: `local_tools`, `orchestrator`, `general_chat`.
- [ ] Response format `IDEResponse` konsisten: `mode`, `answer`, `tool_calls`, `token_usage`.
- [ ] Task sederhana (operasi file/kode/terminal) tidak membayar overhead network ke `services/ai-orchestrator`.
- [ ] Task kompleks (regulasi, knowledge base, memory, web) berhasil didelegasikan ke ai-orchestrator.
- [ ] Unit test dan integration test minimal 10 contoh query mencakup ketiga mode.
- [ ] Health check `mcp-unified` tetap OK; chat WhatsApp/Telegram tidak terpengaruh (regression).
- [ ] Dokumentasi arsitektur diupdate di `docs/02-architecture/05-ide-langgraph-agent.md`.
- [ ] LTM disimpan dengan namespace `langgraph-ide-integration` setelah verifikasi.

---

## Subtasks

- [ ] **120-A**: Tambahkan endpoint sync `/api/v1/chat/sync` di `services/ai-orchestrator/main.py`.
- [ ] **120-B**: Buat modul bridge `core/mcp-unified/tools/orchestrator_bridge.py` untuk delegasi ke ai-orchestrator.
- [ ] **120-C**: Definisikan `IDEAgentState` dan `IDEResponse` di `core/mcp-unified/intelligence/ide_agent_state.py`.
- [ ] **120-D**: Implementasikan `IDERouter` di `core/mcp-unified/intelligence/ide_router.py` dengan nodes: classify, execute_local_tools, delegate_to_orchestrator, general_chat.
- [ ] **120-E**: Integrasikan router ke `core/mcp-unified/services/llm_api/routes.py` (endpoint `/api/v1/agent`).
- [ ] **120-F**: Daftarkan MCP tool `run_ide_agent` melalui `execution.registry` di `core/mcp-unified/core/bootstrap.py`.
- [ ] **120-G**: Buat unit test `tests/test_ide_router.py` dan integration test minimal 10 query.
- [ ] **120-H**: Jalankan regression test: health check mcp-unified dan chat WhatsApp/Telegram.
- [ ] **120-I**: Tulis dokumentasi arsitektur `docs/02-architecture/05-ide-langgraph-agent.md`.
- [ ] **120-J**: Simpan pengalaman ke LTM namespace `langgraph-ide-integration`.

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
