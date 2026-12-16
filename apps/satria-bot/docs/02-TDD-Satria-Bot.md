# Technical Design Document (TDD): Satria Cognitive Assistant

> **Versi**: 2.2.0 (Arsitektur Riil / Production Implementation)  
> **Status**: Aktif di Lingkungan Produksi — Mode Shadow Terverifikasi  
> **Service Systemd**: `satria-cognitive-webhook.service` (Port 8105, User: `aseps`)  
> **Port Registry**: 8105 (`satria-cognitive-webhook`), 3001 (`whatsapp-bot-ai`), 8001 (`mcp-unified-gateway`)

---

## 1. Arsitektur Sistem (5-Layer Cognitive Architecture)

Satria dibangun di atas arsitektur kognitif 5 lapis yang terintegrasi secara modular dengan ekosistem **MCP Unified Server Hub**:

```text
┌────────────────────────────────────────────────────────────────────────┐
│                      LAYER 5: ORCHESTRATION & STATE                    │
│  FastAPI Webhook (:8105) ─── Intent Router ─── Outbound Client (:3001) │
│           │                                       │                    │
│           ├─── SatriaMemoryManager (bot:satria:memory)                 │
│           └─── SatriaOCRHandler (RunPod GPU Serverless)                │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────┴─────────────────────────────────────┐
│                      LAYER 4: SUB-AGENT SPECIALISTS                    │
│  Delegasi ke Sub-Agen PUU via ai-orchestrator (:8001):                 │
│  - puu:regulasi:pencari   - puu:dokumen:verifikator                    │
│  - puu:naskah:penyusun    - puu:legal:analyst                          │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────┴─────────────────────────────────────┐
│                      LAYER 3: REASONING & COMPLIANCE                   │
│  - SatriaRAGHandler (Pencarian Semantik pgvector)                      │
│  - Redis Semantic Query Cache (rag:cache:puu:regulasi:operasional:*)   │
│  - Integrasi 7 Pilar DIM v2.0 & 6 Dimensi BPHN Analisis Regulasi       │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────┴─────────────────────────────────────┐
│                      LAYER 2: KNOWLEDGE & EMBEDDINGS                   │
│  - Embedding Engine: nomic-embed-text (768-dim via Ollama lokal)       │
│  - MemForge LTM Embeddings: all-minilm (384-dim via longterm memory)   │
│  - Skema Relasi Hierarki Regulasi (UU ➔ PP ➔ Permendagri ➔ Perda)       │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │
┌──────────────────────────────────┴─────────────────────────────────────┐
│                      LAYER 1: DATA LAYER (PONDASI)                     │
│  - PostgreSQL 16 (Tabel: knowledge_documents, memories, audit_log)     │
│  - Master Data Seed: 60 Regulasi Operasional Kemendagri Otentik        │
│  - Storage Isolation: storage/satria_data/ & storage/admin_data/       │
└────────────────────────────────────────────────────────────────────────┘
```

---

### Rincian Implementasi Per Lapis

#### Layer 1: Data Layer (Pondasi Data)
*   **Database Mesin**: PostgreSQL 16 (Database `mcp_knowledge`).
*   **Tabel Produksi**:
    *   `knowledge_documents`: Menyimpan 60 dokumen regulasi operasional dengan metadata lengkap (`reg_id`, `authentic_number`, `unit_otk_2025`, `jdih_url`).
    *   `memories`: Menyimpan memori percakapan LTM terkuantisasi JSON (`dense_content`, `entities`, `facts`, `importance`).
*   **Namespace Isolasi**: `puu:regulasi:operasional` (khusus data regulasi, mematuhi Zero-Leakage Policy).
*   **Penyusunan Master Data**: Dibangun via skrip [`workspace/satria-bot/scripts/build_verified_master_data.py`](file:///home/aseps/MCP/workspace/satria-bot/scripts/build_verified_master_data.py) dan di-ingest menggunakan [`workspace/satria-bot/scripts/ingest_seed_data.py`](file:///home/aseps/MCP/workspace/satria-bot/scripts/ingest_seed_data.py).

#### Layer 2: Knowledge & Semantic Engine
*   **Model Vektor Utama**: `nomic-embed-text` (vektor 768 dimensi via inference server Ollama lokal port 11434) untuk temu-balik teks regulasi.
*   **Model Vektor LTM**: `all-minilm` (vektor 384 dimensi) untuk pencarian memori jangka panjang.
*   **Semantic Query Cache**: Redis key `rag:cache:puu:regulasi:operasional:{hash}` dengan TTL 24 jam untuk mereduksi latensi query berulang.

#### Layer 3: Reasoning Layer (Logika RAG & Kepatuhan)
*   **Handler**: [`src/handlers/rag_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/rag_handler.py) (`SatriaRAGHandler`).
*   Mengambil konteks hukum terdekat berdasarkan *cosine distance* (`<=>`) pada PostgreSQL pgvector dengan batas ambang kemiripan minimal (*similarity threshold*).

#### Layer 4: Agent Layer (Sub-Agen Spesialis)
*   Mengorkestrasi tugas kompleks kepada agen spesialis melalui API upstream `ai-orchestrator` (:8001):
    1.  `puu:regulasi:pencari` — Pencari dan pembanding regulasi UU 23/2014 & Permendagri.
    2.  `puu:dokumen:verifikator` — Verifikator keabsahan draf dokumen dan format surat dinas.
    3.  `puu:naskah:penyusun` — Perancang nota dinas dan dokumen Word berbasis template resmi.
    4.  `puu:legal:analyst` — Analisis yuridis DIM 7 Pilar & 6 Dimensi BPHN.

#### Layer 5: Orchestration & State Hub (Satria Core)
*   **Entry Point**: FastAPI Webhook Asinkron ([`src/main.py`](file:///home/aseps/MCP/workspace/satria-bot/src/main.py)) berjalan pada port `8105`.
*   **Intent Router**: [`src/intent_router.py`](file:///home/aseps/MCP/workspace/satria-bot/src/intent_router.py) memetakan pesan masuk ke rute spesifik (`ocr_extraction`, `legal_rag_search`, `document_drafting`, `general_conversation`).
*   **Memori LTM**: [`src/memory_manager.py`](file:///home/aseps/MCP/workspace/satria-bot/src/memory_manager.py) (`SatriaMemoryManager`) dengan namespace `bot:satria:memory`.
*   **Media & OCR**: [`src/handlers/ocr_handler.py`](file:///home/aseps/MCP/workspace/satria-bot/src/handlers/ocr_handler.py) (`SatriaOCRHandler`) mengalirkan beban ekstraksi ke RunPod Serverless.
*   **Outbound Client**: [`src/whatsapp_client.py`](file:///home/aseps/MCP/workspace/satria-bot/src/whatsapp_client.py) (`SatriaWhatsAppClient`) mengirim balasan ke Baileys Gateway port `3001`.

---

## 2. Diagram Alur Data (Data Flow Architecture)

### 2.1. Alur Operasional Mode Shadow (Arsitektur Aktif Saat Ini)
Pada mode ini, Satria bertindak sebagai *transparent cognitive observer*: pesan WhatsApp tetap dilayani oleh service lama, sementara Satria menjalankan observasi kognitif penuh di background.

```text
Pengguna WhatsApp (Pesan / Gambar)
       │
       ▼
Baileys Gateway (:3001)
       │ HTTP POST (X-Webhook-Secret)
       ▼
Satria Cognitive Webhook (:8105) ───[Synchronous Proxy]───► ai-orchestrator (:8001)
       │                                                          │
       │ (200 OK ~5-8 ms)                                         ▼
       ├─────────────────────────────────────────────── Balasan ke Pengguna
       ▼
[Asynchronous Background Tasks]
  ├── 1. Intent Classification (IntentRouter)
  ├── 2. RAG Probe (SatriaRAGHandler -> pgvector 768-dim) jika pertanyaan hukum
  ├── 3. OCR Probe (SatriaOCRHandler -> RunPod GPU) jika terdapat media lampiran
  ├── 4. LTM Recall Probe (SatriaMemoryManager -> bot:satria:memory per user_id)
  ├── 5. LTM Memory Turn Recording (agent_remember per user_id)
  └── 6. Logging Event ke storage/admin_data/satria_shadow/shadow_events.jsonl
```

### 2.2. Alur Mode Otonom (Target Paska-Cutover)
```text
Pengguna WhatsApp (Pesan / Gambar)
       │
       ▼
Baileys Gateway (:3001) ───► Satria Cognitive Webhook (:8105)
                                    │
               ┌────────────────────┴────────────────────┐
               ▼                                         ▼
    Intent: OCR Extraction                    Intent: Legal RAG / Obrolan
    (SatriaOCRHandler)                                   │
               │                                         ▼
               │                              LTM Recall Context (User History)
               │                                         │
               │                              RAG Retrieval (60 Regulasi Otentik)
               │                                         │
               └────────────────────┬────────────────────┘
                                    │
                                    ▼
                     Cognitive Synthesis (LLM Engine)
                                    │
                                    ▼
                       SatriaWhatsAppClient (:3001)
                                    │
                                    ▼
                         Balasan ke Pengguna WA
```

### 2.3. Alur Remote Sandbox & Android Streaming Endpoint (RFC-004)
Arsitektur penanganan request dari aplikasi Android mobile khusus Superadmin Asep melalui jalur streaming SSE:

```text
Pengguna Android (Superadmin Asep)
       │ HTTPS / SSE (Bearer JWT Token)
       ▼
Satria FastAPI (:8105) ───[RBAC Guard]───▶ Tolak jika bukan Superadmin Asep
       │
       ├── Endpoint: POST /api/v1/chat/completions (OpenAI SSE Streaming)
       │        │
       │        ├── Klasifikasi Intent & HITL Check (Destructive Command?)
       │        │        ├─ Ya ──▶ Kirim action_required event ke Android
       │        │        └─ Tidak ──▶ Teruskan ke Sandbox Runner
       │        ▼
       ├── [Tier 1 Virtualenv Sandbox] (sandbox_runner.py lokal tanpa sudo)
       └── [Tier 2 Docker OCI Sandbox] (kontainer ephemeral --rm mount Read-Only)
                │
                ▼ (Stream output per token/chunk)
       Stream Response SSE ──▶ Render di Android App (Monospace / Rich Markdown)
```

---

## 3. Struktur Direktori & Modul Riil (Repository Tree)

```text
/home/aseps/MCP/workspace/satria-bot/
├── docs/
│   ├── 01-PRD-Satria-Bot.md              # Dokumen kebutuhan produk & KPI
│   ├── 02-TDD-Satria-Bot.md              # Dokumen teknis arsitektur 5-Layer
│   └── 03-SOP-Refactoring-Satria.md      # SOP migrasi Strangler Fig & cutover
├── src/
│   ├── __init__.py
│   ├── main.py                           # Titik masuk FastAPI Webhook (Port 8105)
│   ├── intent_router.py                  # Klasifikasi intent multi-modal
│   ├── memory_manager.py                 # Wrapper MemForge Native LTM (Zero-Leakage)
│   ├── whatsapp_client.py                # Klien Outbound HTTP ke Baileys Gateway (:3001)
│   └── handlers/
│       ├── __init__.py                   # Package handler exports
│       ├── rag_handler.py                # Handler pencarian semantik pgvector (dim 768)
│       └── ocr_handler.py                # Handler OCR RunPod GPU Serverless
├── scripts/
│   ├── build_verified_master_data.py     # Builder 60 Master Regulasi Terverifikasi Vane
│   ├── extract_seed_from_dashboard.js    # Skrip ekstraktor draf awal
│   ├── ingest_seed_data.py               # Ingest data regulasi ke pgvector
│   ├── install_service.sh                # Skrip pendaftaran service systemd
│   ├── probe_test.py                     # Probe pengujian temu-balik semantik RAG
│   ├── run_shadow.sh                     # Runner start lokal shadow webhook
│   ├── test_memory_manager.py            # Uji coba LTM & Zero-Leakage isolation
│   ├── test_ocr_handler.py               # Uji coba RunPod OCR GPU extraction
│   ├── test_whatsapp_client.py           # Uji coba klien outbound ke port 3001
│   └── verify_seed_data.py               # Audit integritas seed data
├── CLAIMED_BY_AGENT.md                   # Audit trail & status progres task agent
└── README.md                             # Dokumentasi operasional ringkas
```

### Taksonomi Penyimpanan Terisolasi (Storage Isolation)
*   [`storage/satria_data/inbox/`](file:///home/aseps/MCP/storage/satria_data/inbox/) — Berkas media masuk dari WhatsApp (unduhan sementara).
*   [`storage/satria_data/outbox/`](file:///home/aseps/MCP/storage/satria_data/outbox/) — Berkas dokumen hasil render/ekspor sebelum dikirim.
*   [`storage/admin_data/satria_seed/`](file:///home/aseps/MCP/storage/admin_data/satria_seed/) — Master data regulasi operasional (`master_data_regulasi_operasional_verified.json`).
*   [`storage/admin_data/satria_shadow/`](file:///home/aseps/MCP/storage/admin_data/satria_shadow/) — Log audit observasi (`shadow_events.jsonl`).

---

## 4. Keamanan, Alokasi Port, & Konvensi Operasional (SOP)

1. **Alokasi Port Resmi (`config/port-registry.json`)**:
   *   `8105/tcp` : `satria-cognitive-webhook` (FastAPI / Uvicorn, User `aseps`).
   *   `3001/tcp` : `whatsapp-bot-ai` (Baileys Node.js gateway, User `aseps`).
   *   `8001/tcp` : `mcp-unified-gateway` / `ai-orchestrator` (FastAPI upstream).
2. **Larangan Sudo & Hak Kepemilikan (AGENTS.md §7)**:
   *   Seluruh berkas di bawah `/home/aseps/MCP/workspace/satria-bot` wajib dimiliki user `aseps:aseps`.
   *   Dilarang keras menjalankan script, dependensi pip, atau daemon dengan hak akses `sudo`.
3. **Storage Isolation (AGENTS.md §4)**:
   *   Dilarang menyimpan output file, log, atau artefak biner sementara di dalam root direktori atau `src/`. Wajib dialirkan ke `storage/satria_data/`.
4. **Protokol Analisis Visi & OCR (AGENTS.md §13)**:
   *   Wajib Cloud-First: Seluruh pemrosesan gambar/dokumen scan didelegasikan ke endpoint RunPod Serverless `s1dfdtqol2p7ix` dan `lhpduw3m4ro1w1`.
5. **Zero-Leakage Memory Policy (AGENTS.md §5)**:
   *   Namespace memori percakapan dibatasi secara eksklusif ke `bot:satria:memory`.
   *   Setiap operasi pencarian memori memfilter berdasarkan `sender_id` pengguna untuk mencegah kebocoran data pribadi antar pengguna WhatsApp.
