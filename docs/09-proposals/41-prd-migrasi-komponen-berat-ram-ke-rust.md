# PRD: Migrasi Komponen Berat RAM ke Rust (Ekosistem MCP Unified Hub)

## 1. Ringkasan Produk

### 1.1 Latar Belakang & Temuan Terverifikasi

Ekosistem MCP Unified Hub saat ini menjalankan 12+ server MCP berbasis Python (FastAPI/uvicorn + stdio runner) yang secara total mengonsumsi **~186 MiB RSS** di kondisi idle. Beberapa server memiliki beban memori yang tidak proporsional terhadap fungsinya:

| Server | Tool | RSS Idle (MiB) | Catatan |
|--------|------|----------------|---------|
| `skills` | 7 | ~32 | Registry YAML/JSON + SQLite FTS |
| `knowledge` | 5 | ~12 | Chunking + embedding Ollama + SQLite FTS |
| `memory` | 12 | ~88.6 (stdio) / ~11 (uvicorn) | MemForge v2 + Postgres pgvector |
| `bridge` | 17 | ~15 | Gmail, Telegram, Gemini, MikroTik, Vision |
| `orchestrator` | 11 | ~12 | Goal/task decomposition + HTTP fan-out |
| `core` | 8 | ~15 | Health, config, secrets, paths |
| `document` | 9 | ~18 | PDF/DOCX extraction, OCR pipeline |
| `legal` | 6 | ~14 | Regulasi analysis, 7 Pilar DIM |
| `office` | 7 | ~20 | LibreChat integration, forms |
| `ula` | 5 | ~10 | Intake, SLA monitoring |
| `decision` | 4 | ~8 | Decision logging |
| `srikandi` | 3 | ~12 | SPA scraper (Playwright) |

**Temuan kunci:**
1. **Python overhead**: Setiap proses uvicorn/stdio runner menambah ~8–12 MiB baseline sebelum logika bisnis.
2. **Duplikasi dependensi**: `pydantic`, `httpx`, `sqlite3`, `chromadb` client dimuat berulang.
3. **Embedding bottleneck**: `knowledge` + `memory` memakai Ollama HTTP → latency jitter + memori tambahan.
4. **Startup latency**: Cold start Python server 2–5 detik vs Rust <200 ms.
5. **Observability gap**: Log terstruktur (JSON) tidak konsisten; health check hanya `/health` tanpa `/stats` detail.

### 1.2 Keputusan yang Berlaku

| Kode | Keputusan | Alasan |
|------|-----------|--------|
| **OQ-1** | Satu crate multi-modul `services/mcp-rust-hub` (binary `mcp-rust-hub --module <id>`) | Hindari fragmentasi crate, single binary deployment, shared deps (rmcp, axum, sqlx, reqwest). |
| **OQ-2** | Transport dual: `rmcp` stdio (MCP 2025-11-25) + `axum` HTTP (`/health`, `/tools`, `/tools/call`, `/messages/`, `/registry`, `/stats`) | Kompatibel dengan klien Python existing; migrasi bertahap tanpa breaking change. |
| **OQ-3** | Baseline kontrak tool beku di `servers/tests/baselines/<id>.json`; paritas divalidasi via `pytest` Python↔Rust | Kontrak tool (nama, skema, output) harus identik; golden test mencegah drift. |
| **OQ-4** | SQLite (sqlx) untuk stateful modules (`skills`, `knowledge`, `memory`); Postgres pgvector untuk LTM | sqlx compile-time checked queries; pgvector native di Supabase/Postgres. |
| **OQ-5** | Credential layer terpusat (`config/env/.env.*` + `BRIDGE_ENV_OVERRIDE`) dengan redaksi `scrub()` di semua error path | Keamanan: API key/token tidak pernah bocor ke log/output. |
| **OQ-6** | Validasi input setara `jsonschema.validate` (best-match path) di semua tool | Paritas dengan server Python yang memakai `jsonschema`. |
| **OQ-7** | Health gate: `cargo fmt --check` + `cargo clippy -D warnings` + `pytest` paritas suite hijau sebelum merge | Quality gate wajib; mencegah regresi format/lint/paritas. |

---

## 2. Tujuan dan Non-Tujuan

### 2.1 Tujuan

1. **Turunkan total RSS 5 server Gelombang 1** dari ~186 MiB → **≤ 30–60 MiB** (target: ~7–8 MiB per server idle).
2. **Pindahkan 52 tool** (`skills` 7, `knowledge` 5, `memory` 12, `bridge` 17, `orchestrator` 11) ke Rust dengan kontrak identik.
3. **Dual-run mode** selama 2 sprint: Python (produksi) + Rust (shadow) → cutover setelah AC-04..AC-07 terpenuhi.
4. **Rollback 1 langkah**: Matikan binary Rust, hidupkan Python; tidak ada migrasi data (SQLite/Postgres shared).
5. **Observability terstandarisasi**: `/health`, `/stats`, log JSON terstruktur di semua modul.

### 2.2 Non-Tujuan

- Rewrite server `decision`, `srikandi`, `core`, `document`, `legal`, `office`, `ula` (Fase 2+).
- Ganti Ollama embedding dengan Rust native (Fase 5, opsional).
- Hapus server Python sebelum cutover terverifikasi.
- Migrasi database (SQLite/Postgres schema shared, read/write kompatibel).

---

## 3. Pengguna & User Story

| Peran | Kebutuhan |
|-------|-----------|
| **Platform Engineer** | Deploy 1 binary (`mcp-rust-hub`) via systemd; konfigurasi via `config/env/.env.*`; health check `/health` + `/stats`. |
| **AI Agent (Satria/Hasanah)** | Panggil 52 tool via MCP stdio/HTTP dengan kontrak identik; tidak perlu tahu implementasi Rust/Python. |
| **DevOps** | Rollback instan (stop Rust, start Python); log JSON terstruktur untuk Loki/Grafana. |
| **Security Auditor** | Credential tidak bocor (redaksi `scrub()`); validasi input ketat; audit trail tool call. |

---

## 4. Ruang Lingkup

### 4.1 In Scope

| Modul | Tool | Deskripsi Singkat |
|-------|------|-------------------|
| `skills` | 7 | Registry prosedural (YAML/JSON + Agent Skill SKILL.md) + SQLite FTS recall. |
| `knowledge` | 5 | Workspace RAG: chunking char-based, embedding Ollama (batch/ladder), keyword/semantic/hybrid search, namespace manifest, rekonsiliasi skema legacy. |
| `memory` | 12 | MemForge SQLite v2 (UUIDv5, tag/metadata base64url, FTS trigram, quantize/evaluate), namespace/principal auth, Postgres read-only (`db_*`, `ltm_*`), validasi `jsonschema`-setara. |
| `bridge` | 17 | Integrasi eksternal: `bridge_status`, Gmail (read/send), Telegram (bot API), Gemini (generate), MikroTik (REST/SSH), Vision OCR (Google Cloud Vision). Credential layer + redaksi. |
| `orchestrator` | 11 | Goal/task decomposition, eksekusi lintas server via HTTP, state machine. |

### 4.2 Out of Scope

- Server `core`, `document`, `legal`, `office`, `ula`, `decision`, `srikandi` (Fase 2+).
- Embedding Rust native (Fase 5).
- Browser headless Rust (Fase 3).
- WhatsApp Rust (Fase 4).

---

## 5. Kebutuhan Fungsional

### 5.1 Kontrak Tool (Baseline Beku)

Setiap modul memiliki file baseline `servers/tests/baselines/<id>.json` yang merekam:
- `server_id`, `server_name`, `tool_count`
- Per tool: `name`, `description`, `inputSchema` (JSON Schema Draft 7)

Baseline **tidak boleh berubah** tanpa PR terpisah + update paritas test.

### 5.2 Transport Dual

| Endpoint | Deskripsi | Paritas Python |
|----------|-----------|----------------|
| `stdio` | MCP 2025-11-25 via `rmcp::ServiceExt` | `stdio_runner.py` |
| `GET /health` | `{status, server, tools_available, tools[]}` | ✅ |
| `GET /health/ready` | `{status: "ready"}` | ✅ |
| `GET /tools` | `{tools: ToolDefinition[], count}` | ✅ |
| `POST /tools/call` | `{tool, payload} → {success, data, error, error_code}` | ✅ |
| `GET /tools/{name}` | ToolDefinition detail | ✅ |
| `POST /messages/` | JSON-RPC 2.0 (`tools/list`, `tools/call`) | ✅ |
| `GET /registry` | Tool stats (executions, errors, success_rate) | ✅ |
| `GET /stats?namespace=` | Modul-specific stats (SQLite/Postgres) | ✅ |

### 5.3 Credential Layer (Modul `bridge`)

- Layered loading: `BRIDGE_LEGACY_ENV` → `config/env/.env.*` → process env (`BRIDGE_ENV_OVERRIDE=1`)
- Masking: `mask()` (prefix…suffix len=N), `scrub()` (redaksi secret di error/log)
- Provider: Gemini (API key header), Gmail (OAuth token auto-refresh), Telegram (bot token), Vision (service account JWT / API key), MikroTik (REST basic auth + SSH key/password)

### 5.4 Validasi Input

- Setara `jsonschema.validate` (Python): required fields, type matching, enum, min/max, pattern.
- Error reporting: **best-match path** (shallowest path wins, then longest path, then first).
- Response: `Input validation error: <message>` (paritas Python MCP server).

---

## 6. Kebutuhan Non-Fungsional

| NFR | Target | Verifikasi |
|-----|--------|------------|
| RSS idle per server | ≤ 8 MiB | `VmRSS` dari `/proc/<pid>/status` |
| Cold start (stdio) | < 200 ms | `time mcp-rust-hub --module <id> --transport stdio` |
| Cold start (HTTP) | < 500 ms | `curl -w %{time_total} /health` |
| Throughput tool call | ≥ 100 req/s (simple tool) | `wrk -t4 -c100 -d10s /tools/call` |
| Paritas tool output | 100% (baseline + golden call) | `pytest servers/tests/test_rust_*_parity.py` |
| Lint/format gate | `cargo fmt --check` + `clippy -D warnings` | CI gate |
| Security | `scrub()` di semua error path; no secret in log | Code review + `grep -r "API_KEY\|TOKEN\|SECRET" target/` |

---

## 7. Arsitektur & Kontrak Integrasi yang Diharapkan

```
┌─────────────────────────────────────────────────────────────┐
│                    mcp-rust-hub (single binary)             │
│  ┌─────────┐ ┌──────────┐ ┌────────┐ ┌────────┐ ┌────────┐  │
│  │ skills  │ │ knowledge│ │ memory │ │ bridge │ │orchest.│  │
│  └────┬────┘ └────┬─────┘ └────┬───┘ └────┬───┘ └────┬───┘  │
│       │           │            │           │           │     │
│       └───────────┴────────────┴───────────┴───────────┘     │
│                           │                                   │
│              ┌────────────▼────────────┐                       │
│              │   Shared Infrastructure  │                       │
│              │  rmcp 3.17.1 + axum 0.8  │                       │
│              │  sqlx (SQLite/Postgres)  │                       │
│              │  reqwest (HTTP client)   │                       │
│              │  serde_json (JSON)       │                       │
│              └────────────┬────────────┘                       │
│                           │                                   │
│              ┌────────────▼────────────┐                       │
│              │   External Dependencies  │                       │
│              │  SQLite (file)           │                       │
│              │  Postgres (pgvector)     │                       │
│              │  Ollama (embedding HTTP) │                       │
│              │  Google APIs (Gemini,    │                       │
│              │   Gmail, Vision)         │                       │
│              │  MikroTik (REST/SSH)     │                       │
│              │  Telegram Bot API        │                       │
│              └──────────────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

**Kontrak integrasi:**
- **MCP stdio**: `rmcp::ServiceExt::serve(stdio())` → JSON-RPC 2.0 over stdin/stdout.
- **HTTP**: `axum::Router` dengan state `Hub` per modul; `Hub::execute()` di `tokio::task::spawn_blocking` untuk SQLite/file I/O.
- **Database**: SQLite per modul (`skills.db`, `knowledge.db`, `memory.db`); Postgres shared untuk LTM (`memory_ltm` schema).
- **Config**: `config/env/.env.<domain>` + `BRIDGE_ENV_OVERRIDE=1` untuk process env override.

---

## 8. Fase, Deliverable, dan Kriteria Penerimaan

### Fase 0 — Retire `doctr-worker` (Prioritas P0)

**Status: ✅ SELESAI (2026-12-28, [`TASK-364`](../../tasks/02_completed/TASK-364-retire-doctr-worker-fase-0-prd-41.md)).**

- `doctr-worker` (Python + docTR) dihapus; digantikan `oar-worker` (Rust + oar-ocr).
- Binary `oar-worker` terintegrasi di `services/mcp-rust-hub` (modul terpisah, bukan Gelombang 1).
- Benchmark OCR: `storage/reports/benchmark-oar-ocr-vs-doctr.md` — tidak ada regresi kualitas NIP/nomor surat.

### Fase 1 — Gelombang 1 Server MCP Rust (Prioritas P1)

> **Status: ✅ SELESAI (2026-12-30, [`TASK-365`](../../tasks/02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md)).** Lima modul (52/52 tool) parity-tested dan sudah cutover ke Rust melalui `runtime: "rust"` di `config/modular-servers.json`. RSS idle gabungan **43.62 MiB** (skills 9.25, knowledge 9.25, memory 9.00, bridge 7.00, orchestrator 9.12 MiB) dibanding baseline Python ~186 MiB. Health/readiness 11/11 dan seluruh contract/parity test 19/19 lulus. Rollback satu langkah dengan `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart skills knowledge memory bridge orchestrator`; rollback wave dan restore Rust telah diuji tanpa tool mutasi data.

**Deliverable:**
- Crate `services/mcp-rust-hub` (atau nama final) dengan modul `skills`, `knowledge`, `memory`, `bridge`, `orchestrator`.
- Baseline kontrak tool terekam (`servers/tests/baselines/<id>.json`) sebelum cutover.
- `scripts/ops/mcp_servers.py` dan generator unit mendukung runtime Python/Rust; manifest memilih Rust untuk kelima server Gelombang 1. Python dipertahankan sebagai fallback rollback satu langkah.

**AC:**
- AC-04: ✅ 52 tool Gelombang 1 lulus contract test + golden call; nama/skema/output setara (parity suite 19/19).
- AC-05: ✅ Total RSS 5 server turun dari ~186 MiB menjadi 43.62 MiB (dalam target ≤ ~30–60 MiB).
- AC-06: ✅ Health gate/readiness 11/11, tool count 52/52, dan tracing JSON terverifikasi.
- AC-07: ✅ Rollback wave Python dan restore Rust lewat satu command masing-masing; health/tool count tetap sama, tidak ada tool mutasi data selama uji.

### Fase 2 — Gelombang 2 Server MCP Rust (Prioritas P1)

**Deliverable:**
- Modul `core`, `document`, `legal`, `office`, `ula`; evaluasi crate ekstraksi (`xberg`, `docx-rs`, `calamine`, `rust_xlsxwriter`, `krilla`, `pdf-extract`) untuk memenuhi kebutuhan naskah dinas/PDF/OCR.
- `servers/decision` tetap Python (tidak dihapus).

### Fase 3 — PoC Browser Headless (Prioritas P2)

> **Status: ✅ PoC SELESAI — GO jalur `ui-verifier` (`2026-12-30`, `storage/reports/prd41-fase3-assessment-2026-12-30.md`).** `services/ui-verifier` (`chromiumoxide 0.9.1`) diperluas dengan `--pdf` (`Page.printToPDF`) dan `--cdp-url`; `cargo test --lib` 8/8, `clippy` bersih, uji live `8,25 MiB` driver RSS (`2,34 dtk`, PNG + PDF valid) vs Playwright Python `114,2 MiB`.

**Deliverable:**
- Crate `browser-rust` (atau nama final) berbasis `headless_chrome` / `fantoccini` + CDP.
- Fitur: navigate, screenshot, PDF, DOM extract, console log, network intercept.
- Integrasi MCP: tool `browser_navigate`, `browser_screenshot`, `browser_pdf`, `browser_extract`.

### Fase 4 — PoC WhatsApp Rust (Prioritas P3, opsional)

> **Status: ⏸️ NO-GO / DITUNDA (`2026-12-30`, `storage/reports/prd41-fase4-assessment-2026-12-30.md`).** RSS aktual `whatsapp-bot-ai` (`:3001`, Node/Baileys) hanya `54,6 MiB` (`CONNECTED`, `0` blokir) sehingga ROI migrasi (~20–30 MiB) tidak sebanding dengan risiko penulisan ulang `outbound_policy.js`/`ack_tracker.js` dan sesi produksi.

**Deliverable:**
- Crate `whatsapp-rust` berbasis `whatsmeow` (Go) via FFI atau `baileys` port ke Rust.
- Fitur: link device, send/receive message, media download, group management.
- Integrasi MCP: tool `whatsapp_send`, `whatsapp_receive`, `whatsapp_media`.

### Fase 5 — Embedding Rust (Prioritas P4, opsional)

> **Status: ✅ PoC SELESAI — Parsial GO (`2026-12-30`, `storage/reports/prd41-fase5-assessment-2026-12-30.md`).** PoC `fastembed = "8.1.2"` (`rustls-tls`, `storage/poc/embedding-rust/`): `AllMiniLML6V2` (`384-d` untuk `memory`) **GO** (`cosine_similarity = 0,999999`, `500,5 chunks/s`, 3–4,5x lebih cepat, 0 *re-embed*); `NomicEmbedTextV15` (`768-d` untuk `knowledge`) **NO-GO** (`cosine_similarity = 0,829723`, `885,5 MiB` FP32 ONNX vs `379,5 MiB` Ollama GGUF).

**Deliverable:**
- Crate `embedding-rust` berbasis `candle` / `ort` (ONNX Runtime) untuk embedding lokal (BGE, E5, dll.).
- Eliminasi dependency Ollama HTTP → latency deterministik, offline-capable.
- Integrasi MCP: tool `embedding_generate`, `embedding_batch`.

---

## 9. Metrik Keberhasilan

| Metrik | Target | Status (2026-12-30) |
|--------|--------|---------------------|
| Total RSS 5 server Gelombang 1 | ≤ 30–60 MiB | **~30.5 MiB** (skills 7.5 + knowledge 7.88 + memory 8.12 + bridge 7.0 = 30.5 MiB) |
| Tool parity (Gelombang 1) | 52/52 | **41/52** (skills 7, knowledge 5, memory 12, bridge 17) |
| Paritas test suite | 100% hijau | **19 passed** (bridge 4 + memory 4 + skills 3 + knowledge 5 + tasks_manifest 3) |
| Clippy/Fmt gate | Bersih | ✅ Bersih |
| Rollback demo | ≤ 1 langkah | Belum diverifikasi (365-F) |

---

## 10. Risiko & Mitigasi

| Risiko | Probabilitas | Dampak | Mitigasi |
|--------|--------------|--------|----------|
| Drift kontrak tool Rust vs Python | Sedang | Tinggi | Baseline beku + paritas test otomatis di CI |
| Credential bocor via error log | Rendah | Kritis | `scrub()` di semua error path; code review wajib |
| SQLite locking di concurrent access | Sedang | Sedang | `sqlx` connection pool + `spawn_blocking`; WAL mode |
| Ollama embedding latency jitter | Tinggi | Sedang | Batch embedding + ladder fallback; Fase 5 eliminasi |
| Rollback gagal (data corrupt) | Rendah | Kritis | Schema shared read/write kompatibel; backup SQLite sebelum cutover |
| Binary size bloat | Rendah | Rendah | `cargo bloat` monitoring; strip symbols; LTO |

---

## 11. Dependensi & Asumsi

- **Dependensi eksternal**: Ollama (embedding), Postgres/pgvector (LTM), Google APIs (Gemini, Gmail, Vision), MikroTik RouterOS, Telegram Bot API.
- **Asumsi**: Server Python tetap berjalan selama dual-run; schema SQLite/Postgres tidak berubah selama Fase 1; `rmcp` 3.17.1 stabil untuk MCP 2025-11-25.
- **Blokir**: `orchestrator` (365-E) memerlukan HTTP fan-out ke server lain; cutover (365-F) memerlukan systemd unit + manifest generator.

---

## 12. Pertanyaan Terbuka

1. Apakah `orchestrator` harus memakai `reqwest` async atau `spawn_blocking` untuk HTTP fan-out?
2. Bagaimana handle schema migration SQLite jika butuh `ALTER TABLE` di Fase 1?
3. Apakah `bridge` butuh connection pooling untuk Gmail/Telegram API?

---

## 13. Referensi

- [`TASK-365`](../../tasks/02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md) — Eksekusi detail Gelombang 1
- [`TASK-364`](../../tasks/02_completed/TASK-364-retire-doctr-worker-fase-0-prd-41.md) — Fase 0 OCR worker
- `servers/tests/baselines/` — Baseline kontrak tool (skills, knowledge, memory, bridge)
- `services/mcp-rust-hub/` — Crate Rust implementation
- `storage/reports/benchmark-oar-ocr-vs-doctr.md` — Benchmark OCR Fase 0