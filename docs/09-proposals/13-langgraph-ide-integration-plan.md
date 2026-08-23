# Rencana Integrasi LangGraph ke Agentic IDE (Cline/Kimi)

## Ringkasan Eksekutif

Tujuan: membuat Agentic IDE (Cline/Kimi) dapat memanfaatkan graph reasoning LangGraph yang sudah ada di `services/ai-orchestrator`, tanpa mengganggu alur chat WhatsApp/Telegram yang sedang berjalan.

Status kode saat ini:
- `services/ai-orchestrator/graph.py` sudah memiliki LangGraph matang: intent router, ReAct agent, RBAC-gated tools, durable memory, token tracking, dan keyword-based tool injection.
- `services/ai-orchestrator/main.py` mengekspos endpoint `/api/v1/chat` yang ter-coupling ke platform chat (memerlukan `platform`, `user_id`, `webhook_url`).
- `core/mcp-unified` mengekspos puluhan tools via MCP stdio/SSE dan memiliki LLM API `/api/v1/chat` sendiri, tetapi **tidak** menggunakan LangGraph.
- Agentic IDE saat ini berinteraksi langsung dengan model LLM + MCP tools; tidak ada orchestrator terpusat yang mengatur multi-step reasoning.

Pendekatan yang dipilih akan menentukan trade-off antara kecepatan implementasi, kebersihan arsitektur, dan kedalaman integrasi.

---

## Batasan & Asumsi

1. **Tidak memutuskan alur chat yang aktif** — WhatsApp/Telegram bot tetap menggunakan `services/ai-orchestrator` di port 8001.
2. **Tidak menambahkan port baru tanpa registry** — jika diperlukan port baru, wajib didaftarkan di `config/port-registry.json` terlebih dahulu.
3. **Namespace LTM** — semua memori disimpan dengan namespace `langgraph-ide-integration`.
4. **Token efficiency** — perubahan harus tetap hemat token; tidak memuat seluruh file besar ke konteks jika bisa pakai semantic analysis (Serena).
5. **Tidak mengubah `.env` root** — konfigurasi baru (jika ada) diletakkan di `config/env/` dan di-load via `scripts/load_env.py`.

---

## Opsi 1: MCP Tool Wrapper ke AI Orchestrator (Cepat, Minimal Intrusi)

### Deskripsi
Tambahkan satu atau dua MCP tools di `core/mcp-unified` yang memanggil endpoint internal `services/ai-orchestrator`. Agentic IDE bisa memanggil tool ini untuk tugas yang membutuhkan multi-step reasoning dengan akses ke knowledge base, memory, dan RAG.

### File yang Disentuh
- `core/mcp-unified/execution/registry.py` atau modul tool baru: `core/mcp-unified/tools/orchestrator_bridge.py`
- `core/mcp-unified/core/bootstrap.py` — registrasi tool baru saat startup
- `docs/05-integrations/ai-orchestrator-bridge.md` — dokumentasi kontrak

### Implementasi
1. Buat async function `call_ai_orchestrator(prompt: str, conversation_id: str = "", context: str = "") -> str` di `core/mcp-unified/tools/orchestrator_bridge.py`.
2. Function tersebut memanggil `POST http://localhost:8001/api/v1/chat` dengan payload:
   - `platform`: `"ide"`
   - `user_id`: `<session_id>`
   - `message`: `prompt`
   - `webhook_url`: `"http://localhost:8000/internal/noop"` (dummy, karena IDE tidak butuh webhook push)
   - `request_id`: `conversation_id`
   - `context`: `context`
3. Karena `/api/v1/chat` async background task, bridge perlu polling atau menggunakan endpoint baru `/api/v1/chat/sync` (lihat catatan di bawah).
4. Daftarkan tool ke `execution.registry` dengan kategori `orchestrator`.
5. Uji dengan `pytest tests/test_orchestrator_bridge.py`.

### Keuntungan
- Cepat: bisa jalan dalam 1–2 hari.
- Memanfaatkan graph, memory, dan RAG yang sudah ada.
- Tidak menduplikasi kode.

### Risiko
- Coupling kuat ke `services/ai-orchestrator`.
- Endpoint `/api/v1/chat` dirancang untuk webhook push, bukan request/response sinkron. Bridge perlu hack dummy webhook atau perlu penambahan endpoint sync.
- Platform `"ide"` belum ada di logika `process_ai_task`, mungkin perlu penanganan khusus.

---

## Opsi 2: LangGraph Workflow Khusus di core/mcp-unified (Bersih, IDE-Native)

### Deskripsi
Bangun LangGraph workflow baru di dalam `core/mcp-unified` yang dirancang khusus untuk konteks IDE: menerima task coding, membuat rencana, memilih tools MCP yang tersedia, mengeksekusi multi-step, dan mengembalikan hasil dalam format yang mudah diparse oleh IDE.

### File yang Disentuh
- `core/mcp-unified/intelligence/ide_langgraph_agent.py` — graph baru
- `core/mcp-unified/intelligence/ide_agent_state.py` — TypedDict state
- `core/mcp-unified/intelligence/ide_agent_tools.py` — wrapper tools dari `execution.registry`
- `core/mcp-unified/services/llm_api/routes.py` — endpoint baru `/api/v1/agent` atau extend `/api/v1/chat`
- `core/mcp-unified/core/bootstrap.py` — inisialisasi graph
- `tests/test_ide_langgraph_agent.py`
- `docs/02-architecture/05-ide-langgraph-agent.md`

### Implementasi
1. Definisikan `IDEAgentState` dengan field: `messages`, `task`, `plan`, `tool_calls`, `observations`, `final_answer`, `token_usage`, `conversation_id`.
2. Buat nodes:
   - `planner_node`: membuat rencana langkah-langkah dari task user.
   - `tool_selector_node`: memilih tools MCP yang relevan dari `execution.registry` (sama seperti `mcp_bridge.py` di ai-orchestrator).
   - `executor_node`: menjalankan tool calls secara async.
   - `synthesizer_node`: merangkum hasil tool calls menjadi jawaban akhir.
3. Gunakan `create_react_agent` dari LangGraph atau custom edges.
4. Expose via FastAPI endpoint `/api/v1/agent` di `core/mcp-unified/services/llm_api/routes.py`.
5. Tambahkan MCP tool `run_ide_agent(task: str, context: str = "")` agar Cline/Kimi bisa memanggil langsung.
6. Uji end-to-end dengan task sederhana seperti "cari semua penggunaan variabel REDIS_URL di core/mcp-unified".

### Keuntungan
- Arsitektur paling bersih untuk IDE: state, tools, dan response format disesuaikan untuk coding.
- Tidak bergantung pada ai-orchestrator chat platform.
- Mudah diperluas untuk fitur khusus IDE (mis. plan mode integration, file editing delegation).

### Risiko
- Lebih banyak kode baru (estimasi 600–1000 baris).
- Perlu mengulang sebagian konsep yang sudah ada di `services/ai-orchestrator/graph.py`.
- Waktu implementasi lebih lama (3–5 hari).

---

## Opsi 3: Hybrid — Lightweight Router di core + Delegate ke ai-orchestrator (Direkomendasikan)

### Deskripsi
Buat router ringan di `core/mcp-unified` yang menentukan apakah task IDE bisa diselesaikan dengan tools lokal saja atau perlu reasoning multi-langkah. Jika multi-langkah, router mendelegasikan ke `services/ai-orchestrator` untuk kompleksitas tinggi (RAG, memory, web search). Jika sederhana, jalankan langsung via tool executor lokal.

### File yang Disentuh
- `core/mcp-unified/intelligence/ide_router.py` — router keputusan
- `core/mcp-unified/tools/orchestrator_bridge.py` — delegasi ke ai-orchestrator (seperti Opsi 1)
- `core/mcp-unified/services/llm_api/routes.py` — endpoint `/api/v1/agent`
- `core/mcp-unified/intelligence/ide_agent_state.py`
- `core/mcp-unified/core/bootstrap.py`
- `tests/test_ide_router.py`
- `docs/02-architecture/05-ide-langgraph-agent.md`

### Implementasi
1. Buat `IDERouter` dengan LangGraph minimal:
   - Node `classify`: LLM menentukan `mode` ∈ {"local_tools", "orchestrator", "general_chat"}.
   - Node `execute_local_tools`: jalankan tools MCP langsung via `execution.registry.execute()`.
   - Node `delegate_to_orchestrator`: panggil ai-orchestrator (lihat Opsi 1).
   - Node `general_chat`: jawaban langsung via LLM API yang ada.
2. Threshold klasifikasi:
   - Task meminta pencarian regulasi, knowledge base, memory, web → `orchestrator`.
   - Task meminta operasi file, kode, terminal → `local_tools`.
   - Task sapaan atau penjelasan umum → `general_chat`.
3. Semua hasil diseragamkan ke `IDEResponse`:
   ```json
   {
     "mode": "local_tools|orchestrator|general_chat",
     "answer": "...",
     "tool_calls": [...],
     "token_usage": {...}
   }
   ```
4. Expose sebagai MCP tool `run_ide_agent(task, context)`.
5. Uji: 10 contoh query mencakup ketiga mode.

### Keuntungan
- Menggabungkan kecepatan Opsi 1 dan kebersihan Opsi 2.
- Task sederhana tidak membayar overhead network ke ai-orchestrator.
- Task kompleks tetap memanfaatkan graph & memory yang matang.
- Mudah dievakuasi jika ai-orchestrator down (fallback ke `local_tools`).

### Risiko
- Memerlukan penambahan endpoint sync di ai-orchestrator (atau polling webhook).
- Logika router bisa salah klasifikasi; perlu iterasi berdasarkan data nyata.

---

## Langkah Umum Setelah Opsi Dipilih

1. **Tambahkan endpoint sync di ai-orchestrator** (untuk Opsi 1 & 3):
   - File: `services/ai-orchestrator/main.py`
   - Endpoint: `POST /api/v1/chat/sync`
   - Behaviour: sama dengan `/api/v1/chat` tapi menunggu `process_ai_task` selesai dan mengembalikan response text secara langsung.
   - Tambahkan field `sync_response` di `ChatRequest` atau gunakan query param `?sync=true`.

2. **Registrasi port** (jika ada service baru):
   - Jika membuat service standalone untuk IDE agent, pilih port kosong di range 8000–8999 dan daftarkan di `config/port-registry.json`.
   - Jika reuse port 8000/8001, tidak perlu port baru.

3. **Dokumentasi**:
   - `docs/02-architecture/05-ide-langgraph-agent.md` (baru)
   - Update `docs/02-architecture/README.md` dengan arsitektur baru.

4. **LTM / Memory**:
   - Setelah implementasi dan verifikasi, simpan pengalaman ke LTM dengan namespace `langgraph-ide-integration` menggunakan `memory_save`.

5. **Testing checklist**:
   - Unit test untuk router / graph.
   - Integration test memanggil endpoint dari IDE context.
   - Health check `mcp-unified` tetap OK.
   - Chat WhatsApp/Telegram tetap normal (regression).

---

## Rekomendasi

**Opsi 3 (Hybrid)** direkomendasikan karena memberikan nilai terbaik untuk Agentic IDE tanpa mengorbankan stabilitas ai-orchestrator yang sudah berjalan. Opsi 1 bisa dijadikan **MVP cepat** jika user ingin proof-of-concept dalam 1 hari. Opsi 2 lebih cocok untuk **fase kedua** setelah Opsi 3 stabil.

## Catatan Kepemilikan & Keamanan

- Semua file baru ditulis sebagai user `aseps`, tanpa `sudo`.
- Secret (API key, webhook secret) di-load dari `config/env/`, tidak di-hardcode.
- Tidak ada perubahan kepemilikan file root yang tidak perlu.
