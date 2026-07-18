# Audit Pembengkakan Konteks Agen & Inefisiensi Memory

**Target:** `asepsafrudin/mcp-universal-agent-system` (+ submodule `mcp-core-unified`, `mcp-service-connectors`)
**Tanggal audit:** 2026-07-18
**Fokus:** (1) pembengkakan konteks agen (context bloat), (2) inefisiensi memory, (3) verifikasi 4 insight optimasi sisi MCP server.

---

## 1. Ringkasan Eksekutif

Sistem ini punya **dua jalur konteks yang sama-sama bocor**, dan — penting — **kebocoran terbesar bukan di MCP server, melainkan di orchestrator (LangGraph) yang memuat ulang semuanya pada setiap pesan**:

| Lapisan | Temuan kunci | Skala dampak |
|---|---|---|
| **Orchestrator** (`services/ai-orchestrator`) | Tools dibangun ulang per pesan; 60–80 skema tool dikirim ke LLM **pada setiap iterasi ReAct**; history tanpa trimming; 1 panggilan LLM ekstra (router) per pesan | **Paling parah** — estimasi 10–30 ribu token/pesan kompleks hanya untuk skema tools |
| **MCP Server** (`core/mcp-unified`) | Registry datar & eager (bootstrap mendaftarkan SEMUA tools lokal + remote); deskripsi tool = docstring penuh mentah; auto-discovery mendaftarkan file `.py/.sh/.js` sebagai tool | Besar — terdokumentasi sendiri: "konteks **88 tools** MCP" di `AGENT_RULES.md` |
| **Memory** | 5+ penyimpanan memory terfragmentasi dengan 2 model embedding berbeda; tidak ada TTL/distilasi di tabel `memories`; embedding NULL tak terlihat oleh pencarian semantik; mekanisme budgeting konteks (`SmartTokenManager`) **sudah ditulis tapi tidak pernah dipakai** | Kronis — rencana perbaikan (7 Juli 2026) terbukti **belum diimplementasikan** |

**Kesimpulan verifikasi insight:** keempat insight Anda **searah dan aplikatif** — insight #2 (progressive discovery) dan #4 (optimasi deskripsi) terkonfirmasi penuh oleh kode; #1 dan #3 terkonfirmasi konsepnya, tetapi angka klaim (70–97%, 54,9%, 55%) tidak dapat diverifikasi dari repo ini dan kemungkinan besar lebih kecil dari klaim jika diterapkan apa adanya. Detail di Bagian 5.

---

## 2. Cakupan & Metode

Diperiksa langsung dari GitHub (branch `main`):

- Hub: `services/ai-orchestrator/` (`graph.py`, `main.py`, `mcp_tools.py` 82KB, `mcp_bridge.py`, `rbac.py`), `infrastructure/`, `.agent`, `.agents/`, `docs/` (termasuk audit LTM 7 Juli 2026).
- Core (`mcp-core-unified` → `core/mcp-unified/`): `core/bootstrap.py`, `execution/registry.py`, `execution/discovery.py`, `execution/mcp_proxy.py`, `memory/longterm.py`, `memory/token_manager.py`, `memory/working.py`, `knowledge/tools.py`, `mcp_server_sse.py`, `shared/context_injector.py`, `shared/generate_context_brief.py`, `AGENT_RULES.md`.
- Pencarian kode lintas repo untuk memverifikasi ada/tidaknya referensi (dead code check).

Catatan: bot WhatsApp Node.js (`services/whatsapp-bot-ai`, disebut di README hub) **tidak ada di repo** — sisi pembentuk `history` tidak bisa diaudit langsung; yang diaudit adalah sisi penerimanya (orchestrator).

---

## 3. Temuan Pembengkakan Konteks

### 3.1 Lapisan Orchestrator — titik bocor terbesar

**F-01. Tools dibangun ulang dan dikirim penuh pada setiap pesan.**
`graph.py` → `complex_task_node()` memanggil `get_dynamic_mcp_tools()` **per pesan**, lalu `create_react_agent(llm, tools=tools)` dengan:
- 4 base tools + tools dinamis dari registry MCP (whitelist prefix: `query_db`, `list_tables`, `describe_table`, `count_rows`, `knowledge_*`, file/shell, `scheduler_*`, `memory_*`) + **33 tools role-based untuk superadmin** dari `mcp_tools.py`.

Total untuk superadmin: **±60–80 skema tool**. Setiap iterasi ReAct mengirim ulang seluruh blok skema ini. Estimasi ukuran blok (docstring + skema argumen): **±4–6 ribu token per iterasi** → satu pesan kompleks dengan 3–5 iterasi menghabiskan **±12–30 ribu token hanya untuk definisi tools**, sebelum isi percakapan apa pun. Tidak ada caching agent maupun daftar tools; tidak ada kompilasi sekali-saja.

**F-02. History percakapan tanpa batas.**
`run_orchestrator()` menambahkan **seluruh** `history` dari backend ke `messages` tanpa cap, ringkasan, atau `trim_messages`. Tool output pun tidak dipotong: `search_ghs_rules` mengembalikan `content` pasal **utuh tanpa batas karakter**, `list_synced_contacts` mengembalikan seluruh daftar kontak, `get_recent_messages` 20 pesan penuh, `get_group_members` seluruh roster grup. Semua itu mengalir ke iterasi ReAct berikutnya.

**F-03. Satu panggilan LLM ekstra per pesan untuk routing.**
`intent_router_node()` mengirim prompt klasifikasi ±450 kata ke LLM **untuk setiap pesan** — termasuk "hai" (yang lalu tetap memanggil LLM kedua kalinya di `general_chat_node`). Pesan sapaan = 2× panggilan LLM.

**F-04. Injeksi "[SYSTEM OVERRIDE]" sebagai HumanMessage.**
`complex_task_node` menyisipkan pesan semu "[SYSTEM OVERRIDE...]" setelah pesan pengguna — pola rapuh yang menambah token dan berisiko membingungkan model (instruksi sistem diselundupkan sebagai ucapan pengguna).

**F-05. Workflow dikompilasi ulang + checkpoint sia-sia yang menumpuk.**
`workflow.compile(checkpointer=memory)` dan `SqliteSaver` dibuat **per pesan**, dengan `thread_id` UUID acak per pesan. Karena history dikirim eksplisit, checkpoint tidak pernah dipakai ulang — tetapi baris checkpoint terus ditulis ke `memory.sqlite` **tanpa mekanisme bersih-bersih**. Storage membengkak tanpa manfaat konteks sama sekali.

**F-06. `SmartTokenManager` ada tapi mati.**
`core/mcp-unified/memory/token_manager.py` berisi budgeting konteks 4 zona (system/recent/memory/tools) berbasis tiktoken — persis mekanisme yang dibutuhkan. Pencarian lintas dua repo: **0 referensi**. Dead code.

**F-07. Duplikasi regex routing.**
`REGULATION_KEYWORDS` berisi entri ganda (mis. `r"\buu\b"` dua kali) — gejala kecil dari daftar keyword yang tumbuh tanpa kurasi.

### 3.2 Lapisan MCP Server (infrastruktur tools)

**F-08. Registry datar, eager, tanpa progressive discovery.**
`core/bootstrap.py::initialize_all_components()` mendaftarkan: scheduler, GDrive (7), Google Workspace (6), WhatsApp (5), sync (2), knowledge (5), semantic, blackbox, monitoring, OCR (2), SQL (4), **semua tools remote** via `discover_remote_tools()` (agregasi dari server MCP eksternal di `antigravity-mcp-config.json`), **plus** `discover_all_standard_locations()` yang menyapu `plugins/`, `execution/tools/`, `memory/`, `intelligence/`, `messaging/`, `execution/` dan menjadikan **setiap file `.py`/`.sh`/`.js` sebuah tool** (script shell mendapat docstring generik). `handle_list_tools()` di `mcp_server_sse.py` mengekspos seluruh registry ke setiap client. Bukti skala dari repo sendiri: `AGENT_RULES.md` mendokumentasikan bridge Gemini berjalan dengan "**konteks 88 tools MCP**".

**F-09. Deskripsi tool = docstring mentah penuh.**
`ToolRegistry.register()` menyimpan `func.__doc__` apa adanya sebagai deskripsi; SSE server meneruskannya tanpa filter. Contoh terukur:
- `ingest_knowledge` (orchestrator): docstring ±1.100 karakter (uraian per-arg + contoh).
- `search_mcp_knowledge`: ±600 karakter, berisi daftar namespace yang sudah usang vs kode.
- `memory_save`/`memory_search` (core): ±400–500 karakter, **termasuk catatan internal `[REVIEWER]`** yang ikut terkirim ke semua client.
Target realistis: 120–200 karakter per tool → penghematan blok deskripsi 50–70% tanpa kehilangan fungsi.

**F-10. Tools duplikat/semu ikut dikirim.**
- 5 tools sync kontak yang saling tumpang-tindih: `sync_google_contacts`, `sync_contacts`, `sync_contacts_two_way`, `sync_all_contacts`, `sync_whatsapp_contacts` — memperbesar skema **dan** meningkatkan salah-pilih tool.
- `set_reminder` adalah tool palsu: deskripsinya mengakui backend belum ada; ia mengembalikan sukses tanpa menjadwalkan apa pun — token terbuang + perilaku agen menyesatkan pengguna.
- `mcp_bridge.py` menulis komentar "disaring agar tidak lebih dari 128 tools limit LLM" — **tidak ada kode yang menegakkan batas itu**.

**F-11. Auto-context di setiap sesi IDE.**
`.agent` menjalankan `shared/generate_context_brief.py` saat startup: 3× `memory_search` hibrida (query Inggris baku melawan konten memori berbahasa Indonesia) + `memory_list`, hasilnya disuntik sebagai brief ke setiap sesi — relevan atau tidak. Selain itu ada **5 file instruksi agen yang tumpang-tindih**: `.agent` (4,1KB), `.blackboxrules` (3,2KB), `AGENT_RULES.md` (7,9KB), `.agents/AGENTS.md` (7,4KB), `.cursorrules` + `.cursorrules.updated` (duplikat persis, SHA sama) — IDE berbeda memuat subset berbeda, konten saling tumpang tindih.

### 3.3 Lapisan Memory

**F-12. Fragmentasi: 5+ penyimpanan memory, 2 model embedding berbeda.**

| Store | Embedding | Masalah |
|---|---|---|
| `public.memories` (LTM MCP) | all-minilm **384-dim** | Tanpa TTL/decay/konsolidasi; hanya `memory_delete` manual |
| `whatsapp_bot.memories` (durable) | — (SQL pattern) | Skema terpisah, `expires_at` tidak dipakai jalur utama |
| `knowledge_documents` (RAG) | nomic-embed-text **768-dim** | Tidak bisa dicari silang secara semantik dengan `memories` |
| `memory.sqlite` (checkpoint) | — | Menumpuk sia-sia (lihat F-05) |
| Redis working memory | — | TTL 1 jam — satu-satunya store dengan siklus hidup |
| `agent_conversations` (JSONL di `memories`) | — | Rata-rata **±37K karakter/entri** (menurut audit internal 7 Juli) |

Skrip `sync_knowledge_to_ltm.py`, `sync_conversations_to_ltm.py` menduplikasi data antar-store → penyimpanan ganda, sumber kebenaran kabur.

**F-13. Jalur tulis ganda ke tabel yang sama.**
Orchestrator (`save_ltm_memory`/`search_ltm_memory` di `mcp_tools.py`) menulis langsung ke `memories` dengan namespace hardcode `"whatsapp_agent"` dan embedding via `requests` — melewati tools MCP `memory_save` yang memakai `curl` subprocess. Dua jalur kode, satu tabel, perilaku embedding tidak konsisten.

**F-14. Degradasi semantik senyap.**
- `get_embedding()` **memotong teks ke 500 karakter** sebelum di-embed → memori panjang hanya terwakili 500 karakter pertamanya.
- Saat Ollama gagal, `memory_save` menyimpan `embedding=NULL`. Klausa `embedding <=> %s::vector` bernilai NULL → baris tersebut **tidak akan pernah muncul** di pencarian semantic/hybrid. Tidak ada job re-embedding.
- Strategi `semantic` tidak punya ambang jarak → top-N dikembalikan apa pun relevansinya (memori tak relevan masuk konteks).
- Output `memory_search`/`search_ltm_memory` mengembalikan `content` penuh tanpa batas karakter.

**F-15. Rencana perbaikan yang tidak dieksekusi.**
`docs/ltm-token-efficiency-audit-2026-07-07.md` dan `...impl-plan...` sudah mendiagnosis sebagian masalah ini (Layer 2 abstraction = FAIL, `token_usage` hanya berisi 1 record uji, truncation 50K di `sync_conversations_to_ltm.py`) dan merencanakan `memory/token_tracker.py`, `scripts/distill_old_ltm.py`, `scripts/sync_conversations_to_ltm_v2.py`. Verifikasi pencarian kode: **ketiga file itu tidak ada di repo manapun** — rencana berhenti di dokumen.

---

## 4. Estimasi Dampak (per pesan kompleks, superadmin)

| Komponen | Estimasi token | Catatan |
|---|---|---|
| Skema tools (±60–80 tool × deskripsi penuh) | 4.000–6.000 × iterasi ReAct | dikirim ulang tiap iterasi |
| Router intent (prompt ±450 kata + jawaban) | 700–900 | 1× per pesan, apa pun isinya |
| History tanpa trim | sangat bervariasi, tak terbatas | tumbuh seiring umur chat |
| Tool output tak terpotong (pasal UU utuh, daftar kontak, dst.) | 500–10.000+ | per tool call |
| Context brief sesi (IDE) | 300–800 | per sesi, relevan atau tidak |

Angka adalah estimasi dari ukuran kode/dokstat (≈4 karakter/token); untuk angka riil, aktifkan pencatatan `token_usage` (tabelnya sudah ada, kosong).

---

## 5. Verifikasi 4 Insight Anda

| # | Insight | Status | Bukti & catatan |
|---|---|---|---|
| 1 | **Kompresi tool descriptions (mcp-compressor, 2 wrapper tools, −70–97%)** | **Searah, angka tak terverifikasi** | Masalahnya nyata (F-08, F-09): registry datar 88 tools, docstring mentah. Proxy kompresor akan membantu client yang berbicara lewat SSE server. **Tapi:** jalur orchestrator memakai definisi tool LangChain lokal (`mcp_tools.py`) — compressor MCP tidak menyentuhnya; perlu slimming deskripsi langsung. Klaim 70–97% adalah angka pemasaran proyek eksternal; dengan docstring di repo ini, penghematan terukur yang realistis **50–70%** untuk blok deskripsi MCP. |
| 2 | **Progressive discovery — jangan muat semua tools di awal** | **Terkonfirmasi penuh — dan saat ini nol implementasi** | Bootstrap mendaftarkan semuanya eagerly (F-08); orchestrator membangun ulang semua tools per pesan (F-01); komentar "limit 128 tools" tanpa penegakan (F-10). Ini insight dengan **ROI tertinggi** untuk sistem Anda: ganti flat registry dengan meta-tool (`search_tools(query)` → `call_tool(name, args)`), atau lazy-load per kategori/role. |
| 3 | **Server "slim" (memory-slim −54,9%, sequential-thinking-slim −55%)** | **Konsep valid, produk spesifik tidak aplikatif langsung** | Memory tools di sini **buatan sendiri** (`memory_save/search/list/delete` di `longterm.py`), jadi tidak ada "memory-slim" siap pakai — yang setara adalah menulis ulang docstring internal Anda (target −50–70%). Angka 54,9%/55% adalah klaim eksternal, tidak bisa diverifikasi dari repo. `sequential-thinking` tidak ditemukan di repo ini sama sekali. |
| 4 | **Optimasi deskripsi tools** | **Terkonfirmasi penuh, bukti langsung** | Docstring bertele-tele terkirim mentah (F-09) termasuk catatan `[REVIEWER]` internal; tool duplikat (5× sync kontak); tool semu (`set_reminder`). |

**Yang luput dari keempat insight (temuan tambahan yang dampaknya lebih besar):**
1. Orchestrator membangun ulang tools & mengirim 60–80 skema per iterasi ReAct (F-01) — di luar jangkauan optimasi sisi-MCP.
2. History & tool output tanpa trimming (F-02).
3. Router LLM per pesan (F-03).
4. `SmartTokenManager` mati (F-06) — aktivasi ini lebih murah daripada solusi baru apa pun.
5. Memory: embedding NULL tak terlihat, truncation 500 char, tanpa distilasi (F-12..F-15).

---

## 6. Rekomendasi Terprioritas

### P0 — minggu ini (biaya kecil, dampak langsung)
1. **Aktifkan trimming history** di orchestrator (`trim_messages` / cap N turn + ringkasan), dan potong tool output (mis. `search_ghs_rules` content → 800–1.000 karakter seperti yang sudah dilakukan `search_mcp_knowledge`).
2. **Cache tools & compiled graph**: bangun `get_dynamic_mcp_tools()` dan `workflow.compile()` sekali per proses (atau per perubahan registry), bukan per pesan.
3. **Pangkas docstring** 10 tool paling verbose (`ingest_knowledge`, `search_mcp_knowledge`, `memory_save`, `memory_search`, `search_ghs_rules`, `save_ltm_memory`, tools sync) ke 1–2 kalimat fungsional; hapus catatan `[REVIEWER]` dari deskripsi yang diekspos.
4. **Hapus/gabung**: `set_reminder` (semu), satukan 5 tools sync kontak menjadi 1–2.
5. **Routing hemat**: skip router LLM untuk pesan pendek/sapaan via aturan sederhana sebelum jatuh ke LLM; hilangkan pola "[SYSTEM OVERRIDE]".

### P1 — 2–4 minggu
6. **Progressive discovery di orchestrator**: muat hanya tools sesuai intent hasil router (REGULATION_TASK → tools GHS/regulasi saja; dst.), atau meta-tool `search_tools` + `call_tool`. Superadmin tidak perlu 60–80 skema sekaligus.
7. **Hidupkan `SmartTokenManager`** sebagai gerbang perakitan konteks di `run_orchestrator` (kode sudah ada — tinggal dipakai), dan mulai **mengisi tabel `token_usage`** agar optimasi berikutnya berbasis data.
8. **Perbaiki pipeline embedding**: naikkan truncation 500 → panjang wajar (atau chunk+rata-rata), ganti `curl` subprocess dengan HTTP client + timeout, dan tambahkan **job re-embedding** untuk baris `embedding IS NULL`.
9. **Eksekusi impl-plan 7 Juli** (distilasi LTM, chunking conversation sync) atau tutup secara eksplisit — jangan biarkan dokumen rencana menggantung.

### P2 — struktural
10. **Konsolidasi memory**: satu embedding model untuk `memories` dan `knowledge_documents` (atau pisahkan tegas peran: LTM episodik vs KB dokumen), satu jalur tulis (lewat tools MCP, hapus jalur langsung orchestrator), TTL/decay untuk `memories`.
11. **Slim server profile**: varian `handle_list_tools` yang mengekspos deskripsi ringkas (field `description_short`) + kategori; client yang mampu progressive discovery memakai mode ringkas.
12. **Satu file aturan agen** (single source) dengan symlink untuk IDE lain; hapus `.cursorrules.updated` duplikat; jadikan context-brief on-demand, bukan otomatis tiap sesi.
13. Bersihkan `memory.sqlite` berkala atau matikan checkpointer (thread_id acak membuatnya tidak berguna).

---

## 7. Lampiran — Bukti File Utama

| Temuan | File (repo) |
|---|---|
| F-01, F-03, F-04, F-05, F-07 | `services/ai-orchestrator/graph.py` (hub) |
| F-02, F-09, F-10, F-13 | `services/ai-orchestrator/mcp_tools.py` (hub, 82KB) |
| F-01, F-10 (limit 128) | `services/ai-orchestrator/mcp_bridge.py` (hub) |
| F-08 | `core/mcp-unified/core/bootstrap.py`, `execution/registry.py`, `execution/discovery.py`, `execution/mcp_proxy.py`, `mcp_server_sse.py` (core) |
| F-06 | `core/mcp-unified/memory/token_manager.py` (core) — 0 referensi |
| F-12, F-13, F-14 | `core/mcp-unified/memory/longterm.py` (core) |
| F-11 | `shared/context_injector.py`, `shared/generate_context_brief.py` (core); `.agent`, `.cursorrules*` (hub) |
| F-15 | `docs/ltm-token-efficiency-audit-2026-07-07.md`, `docs/ltm-token-efficiency-impl-plan-2026-07-07.md` (hub) — rencana tak tereksekusi |
| "88 tools" | `core/mcp-unified/AGENT_RULES.md` (core) |

*Audit ini berbasis pembacaan kode statis per 2026-07-18; angka token adalah estimasi dan harus divalidasi dengan instrumentasi `token_usage`.*
