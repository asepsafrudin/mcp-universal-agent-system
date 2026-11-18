# 17-migrasi-langgraph-ke-maf-dan-agent-harness — Arsitektur & Rencana Migrasi LangGraph ke Microsoft Agent Framework (MAF) Berbasis Prinsip Agent Harness

> **Dokumen Rancangan Arsitektur & Rencana Implementasi (ADR / Proposal)**  
> **Status**: Diimplementasikan (Fase 1–5 Aktif di Atas MAF v1.19.0)  
> **Komponen Terkait**: `services/ai-orchestrator/`, `core/agent-framework/`, `servers/`, `config/modular-servers.json`  
> **Tanggal**: 18 November 2026  
> **Rujukan Invariant**: `AGENTS.md` v4.4 (Invariant #1 Modifikasi Destruktif 2-Langkah, #2 Prompt Injection Defense, #4 Larangan `sudo`, #6 pgvector Gate, #7 Isolasi Namespace Memori; Standar #11, #14 Storage Isolation, #16 Kerja Bertahap)

---

## 1. Latar Belakang & Identifikasi Masalah (*Problem Statement*)

Prinsip arsitektur **Agent Harness** memposisikan model bahasa besar (LLM) hanya sebagai sekitar **10%** mesin penalaran pasif (*token prediction*), sementara **90%** keandalan, kepatuhan, keamanan, memori, dan ketepatan eksekusi agen ditentukan oleh **harness** (runtime, manajemen konteks, gerbang perkakas, dan siklus eksekusi) yang membungkusnya.

Di ekosistem `/home/aseps/MCP`, fondasi **Microsoft Agent Framework (`agent_framework` v1.19.0 / MAF)** sebenarnya sudah terpasang dan aktif di [`core/agent-framework/`](../../core/agent-framework/). Namun, layanan orkestrator percakapan [`services/ai-orchestrator/`](../../services/ai-orchestrator/) (Port `:8001`) yang baru saja dipisahkan ke dalam sub-modul `satria` dan `hasanah` masih berjalan di atas **LangGraph / LangChain**.

### 1.1 Empat Bukti *Dual-Stack Divergence* Saat Ini

| No | Titik Divergensi | Kondisi Saat Ini | Dampak terhadap Ekosistem & Harness |
|:--:|---|---|---|
| 1 | **Divergensi Runtime Orkestrasi** | [`core/agent-framework/`](../../core/agent-framework/) menjalankan `agent_framework` v1.19.0 untuk `MAFCodeAgent` ([`code_agent.py`](../../core/agent-framework/code_agent.py)), [`MultiChannelRouter`](../../core/agent-framework/channel_router.py), dan [`bidirectional_server.py`](../../core/agent-framework/bidirectional_server.py); sementara [`services/ai-orchestrator/graph.py`](../../services/ai-orchestrator/graph.py), [`submodules/satria/graph.py`](../../services/ai-orchestrator/submodules/satria/graph.py), dan [`submodules/hasanah/graph.py`](../../services/ai-orchestrator/submodules/hasanah/graph.py) memakai `langgraph` (`StateGraph`, `create_react_agent`). | Pekerjaan rekayasa terbelah dua (*dual-stack*): peningkatan guardrail atau observabilitas di MAF tidak otomatis dinikmati oleh Satria Bot dan Hasanah Bot. |
| 2 | **Duplikasi & Pembengkakan Adapter Perkakas** | [`services/ai-orchestrator/mcp_tools.py`](../../services/ai-orchestrator/mcp_tools.py) (~97 KB) dan [`mcp_bridge.py`](../../services/ai-orchestrator/mcp_bridge.py) membungkus tool ke `@langchain_core.tools.tool` dan `StructuredTool`, terpisah dari [`DynamicMCPRegistry`](../../core/agent-framework/mcp_registry.py) dan dekorator native `@agent_framework.tool`. | Overhead pemeliharaan skema Pydantic ganda, duplikasi cache tool, dan keterikatan pada API wrapper `langchain_core`. |
| 3 | **Duplikasi Klien & Failover LLM** | [`services/ai-orchestrator/shared/llm_provider.py`](../../services/ai-orchestrator/shared/llm_provider.py) mengelola failover (`DeepSeek` → `Groq` → `OpenRouter` → `OpenAI`) lewat `langchain_openai.ChatOpenAI`, terpisah dari [`ModelClientFactory`](../../core/agent-framework/client.py) milik MAF. | Konfigurasi vendor, timeout, dan retry tersebar di dua modul berbeda; ketergantungan pada dependensi `langchain-groq` / `langchain-openai` / `langchain-core`. |
| 4 | **Fragmentasi Compaction, Session, & Guardrails** | Pemangkasan konteks di `submodules/*/graph.py` dilakukan manual via `trim_messages()` dan `messages_for_agent.pop(1)`, sedangkan `agent_framework` v1.19.0 sudah menyediakan primitif native: `TokenBudgetComposedStrategy`, `SelectiveToolCallCompactionStrategy`, `ToolApprovalMiddleware`, `PersistentSessionStore`, dan `create_harness_agent`. | Implementasi harness di orchestrator masih bersifat *ad-hoc*, belum memiliki pemisahan keamanan (*Harmony Harness*) yang seragam atau mekanisme *tool approval* standar. |

---

## 2. Arsitektur Target: 5 Pilar Agent Harness di Atas MAF v1.19.0

Migrasi ini bertujuan menyatukan seluruh orkestrasi `services/ai-orchestrator/` ke atas runtime **MAF v1.19.0**, sambil menjadikan 5 pilar **Agent Harness** sebagai middleware dan adapter kelas satu (*first-class harness components*).

```mermaid
flowchart TD
    IN["📱 Channel Ingress: Telegram / WhatsApp / Web<br/>services/ai-orchestrator/main.py (:8001)"] --> DOC["📄 Document Intelligence & PII Sanitizer"]
    DOC --> CTX_ROUTE{"🧭 Context & Sub-Module Router<br/>is_hasanah_context()"}

    subgraph HARNESS["🛡️ AGENT HARNESS LAYER (90% Non-Model Control)"]
        direction TB
        SEC["1. Harmony Security Guard<br/>• PromptInjectionScrubberMiddleware (Invariant #2)<br/>• RBAC Gatekeeper (rbac.py)"]
        MEM["2. Context & Memory Harness<br/>• MemForgeContextAdapter (Invariant #7)<br/>• TokenBudgetComposedStrategy (4K/6K)<br/>• PersistentSessionStore (storage/state/maf_sessions)"]
        TOOL_GW["3. Tool Gateway & Sandbox<br/>• ToolApprovalMiddleware (DLP SQL & Storage Isolation)<br/>• DynamicMCPRegistry & Strict Domain Gating<br/>• ProcessGuard (No sudo, Path Canonicalization)"]
        OBS["4. Observability & Self-Improvement<br/>• MAFTokenTrackerMiddleware<br/>• KB Citation/Query Audit (_log_kb_query)<br/>• SkillsProvider (mcp-skills-server)"]
    end

    CTX_ROUTE -->|"GHS / Warga & Satpam"| MAF_HASANAH["🏡 MAFHasanahWorkflow<br/>Namespace: ghs:komunitas:hasanah<br/>loop_max_iterations = 10"]
    CTX_ROUTE -->|"Kedinasan / Publik PUU"| MAF_SATRIA["🏛️ MAFSatriaWorkflow<br/>Namespace: puu:* & bot:satria:memory<br/>loop_max_iterations = 12"]

    MAF_HASANAH <--> HARNESS
    MAF_SATRIA <--> HARNESS

    HARNESS -->|"Prompt Tervalidasi + Budget Terkontrol"| LLM["🤖 ModelClientFactory (10% Engine)<br/>DeepSeek / Groq / OpenRouter / Gemini / Ollama"]
    TOOL_GW -->|"JSON-RPC stdio / SSE / HTTP"| ENV["🌐 Ekosistem Eksternal<br/>Modular MCP Servers (:8002–:8018),<br/>GHS API (:8088), Postgres/pgvector (:5433)"]
```

### 2.1 Rincian 5 Pilar Agent Harness pada Ekosistem MCP

1. **Pilar 1 — Manajemen Konteks, Memori, & Compaction (*Context & Memory Harness*)**
   - **`MemForgeContextAdapter`**: Membungkus `recall_context_sync` dan `remember_result_background` ([`memory/hooks.py`](../../services/ai-orchestrator/memory/hooks.py)) ke dalam pola `ContextProvider` MAF dengan penegakan **Invariant #7 (`AGENTS.md`)**: sub-modul Hasanah hanya boleh membaca/menulis namespace `ghs:komunitas:hasanah`, sementara Satria memakai `puu:*` dan `bot:satria:memory`.
   - **Compaction Deterministik**: Mengganti loop manual `messages_for_agent.pop(1)` dengan strategi native MAF (`TokenBudgetComposedStrategy` / `SlidingWindowStrategy` / `SelectiveToolCallCompactionStrategy`) dengan anggaran **4.000 token** untuk riwayat percakapan dan **6.000 token** untuk konteks total agent.
   - **Session Checkpointing**: Menghubungkan `PersistentSessionStore` ([`core/agent-framework/session_store.py`](../../core/agent-framework/session_store.py)) yang menyimpan state secara terisolasi di `storage/state/maf_sessions/` (mematuhi Rule #14 *Storage Isolation*).

2. **Pilar 2 — Koneksi Perkakas & Sandbox (*Tooling Gateway & ProcessGuard*)**
   - **Zero-Leakage Tool Gating**: Mempertahankan pemisahan mutlak antara [`get_hasanah_tools()`](../../services/ai-orchestrator/submodules/hasanah/tools.py) dan [`get_satria_tools()`](../../services/ai-orchestrator/submodules/satria/tools.py). Tool dibungkus menjadi `FunctionTool` MAF (`@agent_framework.tool`) melalui adapter kompatibel, serta terhubung bertahap ke [`DynamicMCPRegistry`](../../core/agent-framework/mcp_registry.py) (`MCPStdioTool` / `MCPStreamableHTTPTool`).
   - **ProcessGuard & Batas Eksekusi**: Eksekusi shell/file melalui `servers/core` tunduk pada kanonisasi path di `/home/aseps/MCP`, larangan keras `sudo` (Invariant #4), dan pembatasan concurrency media (`HEAVY_MEDIA_SEMAPHORE`).

3. **Pilar 3 — Siklus Eksekusi & State Machine (*MAF Workflow Execution Loop*)**
   - Mengganti `langgraph.graph.StateGraph` dan `create_react_agent` dengan **pipeline deterministik / `WorkflowBuilder` MAF**:
     `IntentRouter` → (`FastGreeting` | `GeneralChat` | `ComplexTaskHarnessAgent`) → `ContextMemory`.
   - Menjaga batas iterasi loop agar tidak terjadi *runaway loop*: `loop_max_iterations=12` untuk Satria dan `loop_max_iterations=10` untuk Hasanah (setara `recursion_limit` pada konfigurasi LangGraph saat ini).
   - Menyiapkan titik interupsi *Human-in-the-Loop (HITL)* untuk aksi sensitif (misal pengiriman email dinas atau DML destruktif sesuai Invariant #1).

4. **Pilar 4 — Pemisahan Keamanan & Kapabilitas (*Harmony Harness Pattern*)**
   - **`PromptInjectionScrubberMiddleware`**: Menerapkan **Invariant #2 (`AGENTS.md`)** sebelum prompt masuk ke `Agent.run()`. Menandai dan menetralkan pola instruksi tersembunyi (*prompt injection*) yang berasal dari ekstraksi PDF/OCR (`document_intelligence.py`), hasil pencarian web, atau pesan grup tidak tepercaya.
   - **`ToolApprovalMiddleware`**: Memanfaatkan [`MAFTelemetryGuardrails.create_safety_middleware()`](../../core/agent-framework/telemetry.py) pada setiap agen orchestrator untuk memblokir SQL destruktif (`DROP`, `TRUNCATE`, `DELETE` tanpa `WHERE`) dan penulisan file ke direktori kode (`core/`, `scripts/`, `docs/00-meta/`).
   - **RBAC Pre-Execution Gate**: Resolusi segmen (`superadmin`, `kantor`, `keluarga`, `ghs`, `default`) di [`rbac.py`](../../services/ai-orchestrator/rbac.py) dan `LegalWhitelistRegistry` dijalankan pada layer harness sebelum LLM diberi daftar tools.

5. **Pilar 5 — Observabilitas, Audit, & Evolusi Mandiri (*Harness² Pattern*)**
   - **`MAFTokenTrackerMiddleware`**: Menggantikan `TokenTrackerCallback` ([`token_callback.py`](../../services/ai-orchestrator/token_callback.py)) berbasis `langchain_core` agar pencatatan token (`prompt_tokens`, `completion_tokens`, model, `task_id`) bekerja langsung melalui `ChatMiddleware` / `AgentMiddleware` MAF.
   - **Audit Kepatuhan RAG**: Mempertahankan pelacakan `_log_kb_query()` apabila kueri yang terdeteksi mengandung kata kunci regulasi tidak memanggil tool pencarian basis pengetahuan.
   - **Evolusi Skill Tanpa Retraining**: Menyiapkan integrasi `SkillsProvider` MAF dengan `mcp-skills-server` (`skill_register`, `skill_update`) sehingga pembelajaran operasional atau perbaikan SOP baru langsung dapat diakses agen di sesi berikutnya.

---

## 3. Tabel Pemetaan Ekuivalensi Teknis (LangGraph/LangChain → MAF v1.19.0)

| Komponen Lama (LangGraph / LangChain) | Lokasi Lama | Komponen Target (MAF v1.19.0 + Harness) | Lokasi Target |
|---|---|---|---|
| `langchain_openai.ChatOpenAI` & `get_llm()` | `services/ai-orchestrator/shared/llm_provider.py` | `ModelClientFactory` + adapter failover `OpenAIChatClient` (DeepSeek, Groq, OpenRouter, OpenAI) & `GeminiChatClient` | `core/agent-framework/client.py` & `services/ai-orchestrator/shared/llm_provider.py` |
| `langgraph.graph.StateGraph` (`satria_workflow`, `hasanah_workflow`) | `submodules/satria/graph.py`, `submodules/hasanah/graph.py` | `WorkflowBuilder` / orchestrator class deterministik (`MAFSatriaWorkflow`, `MAFHasanahWorkflow`) | `submodules/satria/maf_workflow.py`, `submodules/hasanah/maf_workflow.py` |
| `langgraph.prebuilt.create_react_agent` | `submodules/satria/graph.py`, `submodules/hasanah/graph.py` | `agent_framework.Agent` / `create_harness_agent` (`loop_max_iterations`, middleware) | `submodules/*/maf_workflow.py`, `shared/maf_harness.py` |
| `BaseMessage`, `HumanMessage`, `AIMessage`, `SystemMessage` | `langchain_core.messages` | `agent_framework.Message` (`role="user"\|"assistant"\|"system"`) | `shared/maf_harness.py`, `submodules/*/maf_workflow.py` |
| `trim_messages()` & manual `pop(1)` loop | `submodules/*/graph.py` | `TokenBudgetComposedStrategy` / `SlidingWindowStrategy` + `token_manager` | `shared/maf_harness.py` |
| `@langchain_core.tools.tool` & `StructuredTool` | `services/ai-orchestrator/mcp_tools.py`, `mcp_bridge.py` | `agent_framework.FunctionTool` (`@tool`) & `DynamicMCPRegistry` | `shared/tool_adapter.py`, `core/agent-framework/mcp_registry.py` |
| `TokenTrackerCallback(BaseCallbackHandler)` | `services/ai-orchestrator/token_callback.py` | `MAFTokenTrackerMiddleware(ChatMiddleware)` | `services/ai-orchestrator/shared/maf_harness.py` |
| Tidak ada middleware scrubbing terpusat | — | `PromptInjectionScrubberMiddleware` + `MAFTelemetryGuardrails.create_safety_middleware()` | `services/ai-orchestrator/shared/maf_harness.py`, `core/agent-framework/telemetry.py` |
| `recall_context_sync` / `remember_result_background` | `services/ai-orchestrator/memory/hooks.py` | `MemForgeContextAdapter` (tetap memanggil `NativeMemoryClient` & `NAMESPACE_MAP`) | `services/ai-orchestrator/shared/maf_harness.py` |

---

## 4. Strategi Kompatibilitas & *Feature Flag* (*Zero-Downtime Cutover*)

Selama fase transisi (Fase 1 s/d Fase 4), **tidak boleh ada pemutusan layanan** terhadap daemon WhatsApp (`:3001`), Telegram, maupun endpoint FastAPI di [`services/ai-orchestrator/main.py`](../../services/ai-orchestrator/main.py).

1. **Feature Flag `ORCHESTRATOR_ENGINE`**:
   - Nilai: `"langgraph"` (default selama Fase 1–4) atau `"maf"` (aktif pada pengujian & canary, lalu menjadi default pada Fase 5).
   - Dibaca oleh [`submodules/satria/graph.py`](../../services/ai-orchestrator/submodules/satria/graph.py) dan [`submodules/hasanah/graph.py`](../../services/ai-orchestrator/submodules/hasanah/graph.py).
2. **Kontrak Antarmuka yang Dipertahankan 100%**:
   - Fungsi entry point [`run_orchestrator()`](../../services/ai-orchestrator/graph.py), `run_satria_orchestrator()`, `run_hasanah_orchestrator()`, dan `generate_briefing()` mempertahankan *signature* parameter dan tipe kembalian `str` yang identik.
   - Endpoint HTTP [`main.py`](../../services/ai-orchestrator/main.py) (`/api/v1/chat`, `/api/v1/satria/chat`, `/api/v1/hasanah/chat`, `/api/v1/briefing`, `/health`) tidak mengalami perubahan skema payload `ChatRequest`.
   - Pengujian isolasi existing (`test_memory_isolation.py`, `test_submodule_isolation.py`) tetap menjadi gerbang verifikasi wajib untuk kedua mode engine.

---

## 5. Rencana Implementasi Bertahap (*Phased Implementation Plan*)

Sesuai norma kerja bertahap (`AGENTS.md` §3 #16), implementasi dibagi menjadi **5 Fase Bernomor** yang terisolasi dan diverifikasi di setiap akhir fase sebelum berlanjut ke fase berikutnya.

### Fase 1: Unifikasi Multi-Vendor LLM Provider & Middleware Harness
- **Tujuan**: Membangun fondasi klien LLM MAF yang kompatibel dengan rantai failover orchestrator (`DeepSeek` → `Groq` → `OpenRouter` → `OpenAI` / `Gemini`) serta menyediakan modul harness middleware terpusat.
- **Target Berkas**:
  - `core/agent-framework/client.py` (perluasan provider OpenAI-compatible untuk `deepseek`, `groq`, `openrouter` atau parameter `base_url` bersih tanpa mematahkan test existing).
  - `services/ai-orchestrator/shared/llm_provider.py` (penambahan `get_maf_client(role, platform, ecc_persona)` yang selaras dengan urutan failover `get_llm()`).
  - `services/ai-orchestrator/shared/maf_harness.py` (baru: `MAFTokenTrackerMiddleware`, `PromptInjectionScrubberMiddleware`, `MemForgeContextAdapter`, dan helper token compaction 4.000/6.000).
  - `services/ai-orchestrator/tests/test_maf_harness.py` (baru).
- **Verifikasi Lulus Fase 1**:
  - `pytest services/ai-orchestrator/tests/test_maf_harness.py -v` lulus 100% (menguji failover klien, token tracking, scrubbing prompt injection, dan penegakan namespace MemForge).
  - `python3 core/agent-framework/run_all_tests.py` tetap lulus tanpa regresi.

### Fase 2: Adaptasi Toolset & Integrasi `DynamicMCPRegistry` + `ToolApprovalMiddleware`
- **Tujuan**: Menjembatani seluruh tool eksisting di `mcp_tools.py` dan `mcp_bridge.py` agar berjalan di atas `agent_framework.FunctionTool`, sekaligus menerapkan `ToolApprovalMiddleware` sebagai gerbang keamanan.
- **Target Berkas**:
  - `services/ai-orchestrator/shared/tool_adapter.py` (baru: konversi tool LangChain / fungsi Python menjadi `FunctionTool` MAF yang tetap mempertahankan atribut `.name` dan kompabilitas pengujian `test_submodule_isolation.py`).
  - `services/ai-orchestrator/submodules/hasanah/tools.py` (penambahan `get_hasanah_maf_tools(...)` dengan isolasi ketat domain `ghs`).
  - `services/ai-orchestrator/submodules/satria/tools.py` (penambahan `get_satria_maf_tools(...)` beserta kurasi dinamis per `user_segment`).
  - `core/agent-framework/mcp_registry.py` (registrasi profil domain orchestrator jika dibutuhkan oleh `DynamicMCPRegistry`).
- **Verifikasi Lulus Fase 2**:
  - `pytest services/ai-orchestrator/tests/test_submodule_isolation.py -v` lulus 100% (memastikan tool kedinasan Kemendagri tetap 0% bocor ke Hasanah Bot dan sebaliknya).
  - Uji unit `ToolApprovalMiddleware` memblokir pola SQL destruktif dan path terlarang.

### Fase 3: Migrasi Sub-Modul Hasanah Bot ke MAF Workflow
- **Tujuan**: Memigrasikan orkestrasi warga & keamanan GHS (`submodules/hasanah/`) ke alur eksekusi MAF di balik feature flag `ORCHESTRATOR_ENGINE=maf`.
- **Target Berkas**:
  - `services/ai-orchestrator/submodules/hasanah/maf_workflow.py` (baru: node intent router, fast greeting, general chat, complex task dengan `Agent` MAF + `loop_max_iterations=10`, compaction budget 6.000 token, dan penulisan LTM ke `ghs:komunitas:hasanah`).
  - `services/ai-orchestrator/submodules/hasanah/graph.py` (delegasi ke `maf_workflow.py` saat `ORCHESTRATOR_ENGINE == "maf"`).
  - `services/ai-orchestrator/tests/test_hasanah_maf.py` (baru).
- **Verifikasi Lulus Fase 3**:
  - Simulasi pesan warga/petugas GHS (`!tamu`, `!hadir`, chat bebas Bang Wawan, pertanyaan `"aturan iuran warga"`) dengan `ORCHESTRATOR_ENGINE=maf` lulus hijau tanpa injeksi doktrin Kemendagri maupun pencegatan NIP.

### Fase 4: Migrasi Sub-Modul Satria Bot & Briefing Generator ke MAF Workflow
- **Tujuan**: Memigrasikan orkestrasi kedinasan Kemendagri (`submodules/satria/`) beserta `generate_briefing()` ke alur eksekusi MAF dengan paritas penuh terhadap perilaku produksi.
- **Target Berkas**:
  - `services/ai-orchestrator/submodules/satria/maf_workflow.py` (baru: intent router, pre-fetch status superadmin & waktu real-time, injeksi doktrin regulasi Kemendagri, `Agent` MAF dengan `loop_max_iterations=12`, audit `_log_kb_query`, penyimpanan LTM ke namespace `puu:*`, serta `generate_briefing()` berbasis MAF client).
  - `services/ai-orchestrator/submodules/satria/graph.py` (delegasi ke `maf_workflow.py` saat `ORCHESTRATOR_ENGINE == "maf"`).
  - `services/ai-orchestrator/tests/test_satria_maf.py` (baru).
- **Verifikasi Lulus Fase 4**:
  - Uji regresi kueri regulasi, penegakan akses `superadmin` untuk `get_backend_status`, `test_memory_isolation.py`, dan `test_submodule_isolation.py` lulus hijau dengan `ORCHESTRATOR_ENGINE=maf`.

### Fase 5: *Cutover* Default ke MAF, Pensiun Dependensi LangGraph, & *Full Regression Gate*
- **Tujuan**: Menjadikan MAF sebagai engine default produksi di `services/ai-orchestrator/`, membersihkan ketergantungan `langgraph` / `langchain_*`, serta memutakhirkan dokumentasi operasional.
- **Target Berkas**:
  - `services/ai-orchestrator/graph.py` & `submodules/*/graph.py` (default `ORCHESTRATOR_ENGINE="maf"` setelah masa observasi canary, dilanjutkan penghapusan jalur legacy LangGraph).
  - `services/ai-orchestrator/requirements.txt` (pembersihan `langgraph`, `langchain-groq`, `langchain-core` bila seluruh consumer sudah bebas impor LangChain).
  - `docs/02-architecture/` (pemutakhiran dokumen arsitektur sistem agar mencerminkan unifikasi penuh MAF).
- **Verifikasi Lulus Fase 5**:
  - Seluruh suite test `services/ai-orchestrator/tests/` lulus hijau.
  - `python3 core/agent-framework/run_all_tests.py` lulus 100%.
  - `bash scripts/ops/mcp_health_check.sh` dan `make gate` lulus hijau.

---

## 6. Matriks Risiko & Mitigasi

| No | Risiko | Dampak | Mitigasi |
|:--:|---|---|---|
| 1 | **Perbedaan perilaku *tool calling* antar vendor LLM pada MAF** (mis. Groq vs DeepSeek vs Gemini) | Tool tidak dipanggil saat kueri regulasi atau format argumen meleset | Pertahankan rantai failover identik di `get_maf_client()`, pasang `loop_max_iterations`, pertahankan audit `_log_kb_query` saat tool RAG tidak dipanggil, dan uji per vendor pada Fase 1 & 4. |
| 2 | **Regresi isolasi domain Satria ↔ Hasanah saat refaktor `tools.py`** | Kebocoran tool regulasi Kemendagri atau namespace LTM `puu:*` ke warga GHS | Gunakan `test_submodule_isolation.py` dan `test_memory_isolation.py` sebagai *blocking gate* di setiap fase (Fase 2–5). |
| 3 | **Shadowing nama modul `agent_framework` oleh folder `core/agent-framework`** | `ImportError` saat mengimpor `agent_framework` dari `site-packages` bila `core/` ada di `sys.path` | Gunakan pola proteksi `sys.path` yang sudah terbukti di [`core/agent-framework/client.py`](../../core/agent-framework/client.py#L16-L23) pada modul adapter baru. |
| 4 | **Gangguan layanan bot produksi (`:8001` / `:3001`) saat cutover** | Pesan WhatsApp/Telegram gagal diproses atau timeout | Gunakan feature flag `ORCHESTRATOR_ENGINE` selama Fase 1–4 agar rollback instan cukup dengan mengubah variabel lingkungan tanpa *revert* kode besar-besaran. |
| 5 | **Pelanggaran batas token konteks akibat perbedaan cara hitung token** | Request LLM ditolak provider karena melebihi batas konteks | Pertahankan `token_manager` dan anggaran eksplisit (4.000 token history, 6.000 token agent) di atas strategi compaction MAF. |
| 6 | **Pemanggilan langsung `.invoke({...})` pada tool dari kode Python** (`get_backend_status.invoke`, `save_ltm_memory.invoke`) | `AttributeError` saat kode node memanggil `.invoke(dict)` secara sinkron pada objek `FunctionTool` MAF yang asinkron & keyword-only | Implementasikan `HybridFunctionTool` di `shared/tool_adapter.py` yang mendukung dual-mode `.invoke()` (posisional sinkron untuk dict Python & keyword-only asinkron untuk runtime MAF). |
| 7 | **Deteksi eksekusi tool RAG untuk `_log_kb_query()`** | Checking string `<function=search_mcp_knowledge>` pada respons akhir selalu *false negative* karena MAF menangani tool call secara internal | Gunakan `ToolExecutionTrackerMiddleware(FunctionMiddleware)` di `shared/maf_harness.py` untuk mencatat daftar tool yang benar-benar dieksekusi pada tiap turn. |
| 8 | **Modul pendukung `memory_extract.py` dan `sync_ghs_doc.py` masih mengimpor `langchain_*`** | Dependensi `langchain-core`/`langchain-groq` tidak bisa dipensiunkan bersih di Fase 5 | Migrasikan kedua modul ke `get_maf_client()` dan adapter pesan MAF di Fase 5 sebelum membersihkan `requirements.txt`. |
| 9 | **Mekanisme HITL / penolakan operasi berisiko pada kanal webhook asinkron** (WhatsApp/Telegram) | Tidak bisa melakukan `input()` blocking karena melampaui `ORCHESTRATOR_TIMEOUT_SEC` (90 detik) | Gunakan `ToolApprovalMiddleware` untuk menolak eksekusi destruktif secara langsung (`ToolApprovalState.REJECTED`) sambil mencatat *pending state* ke `PersistentSessionStore` agar dikonfirmasi pengguna di pesan berikutnya. |
