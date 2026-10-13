# TASK-155: Pengembangan dan Peningkatan Fungsi Vane Agentic Search Engine berbasis Pembaruan Arsitektur MCP Unified & Upstream Alignment

**Dibuat:** 2026-10-01  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity  
**Labels:** `vane`, `ai-search`, `mcp-unified`, `memforge`, `legal-agent`, `async`, `prd`, `tdd`

---

## 📑 1. PRD (Product Requirements Document)

### 1.1 Latar Belakang & Pernyataan Masalah
Pada **TASK-031** (Maret 2026), integrasi awal Vane AI Answering Engine ke MCP Unified dilakukan dengan mem-bypass endpoint resmi Vane (`/api/search`) menuju internal SearxNG (port `8091`) + LLM Cloud via Groq API. Solusi bypass tersebut saat itu dipilih karena endpoint Vane versi lama melakukan *full-page scraping* yang lambat (~30–60 detik) dan sering memicu timeout.

Namun, sejak Oktober 2026, terjadi dua perubahan besar:
1. **Upstream Alignment ([ItzCrazyKns/Vane](https://github.com/ItzCrazyKns/Vane))**: Upstream Vane telah berevolusi dari Perplexica dengan menghadirkan parameter `optimizationMode` (`speed`, `balanced`, `quality`), integrasi mesin pencari neural LLM (**Exa AI** & **Tavily AI**), *token streaming* via Server-Sent Events (SSE), dan dukungan upload dokumen lokal (RAG).
2. **Evolusi Arsitektur MCP Server Hub**: Pasca **TASK-116**, ekosistem MCP Unified mewajibkan:
   - Lapisan Memori Agen: **MemForge Native Suite** (`agent_remember`, `agent_recall`, `agent_forget`, `agent_memory_stats`) dengan kuantisasi semantik JSON padat dan embedding hybrid (PostgreSQL 384-dim / SQLite-vec 768-dim).
   - Isolasi Ketat Taksonomi PUU: Kebijakan *Zero-Leakage* menggunakan namespace resmi (`puu:regulasi:pencari`, `puu:legal:analyst`, `shared_legal`), melarang keras namespace unmapped seperti `legal_research_deep`.
   - Arsitektur 4-Layer: `Agents ➔ Skills ➔ Tools ➔ Core`.
   - Framework Hukum Dual-Track (MAF): Track A (7 Pilar DIM v2.0 - Ditjen PP) dan Track B (6 Dimensi BPHN).

Saat ini konektor eksisting (`vane_connector.py` dan `research_tools.py`) masih menggunakan I/O sinkron (`requests.Session` di dalam thread pool), menyimpan data ke namespace legacy tanpa MemForge, dan belum terhubung ke instrumen Track A 7 Pilar DIM.

### 1.2 Tujuan & Objektif Bisnis
1. **Modernisasi Transport Asinkron**: Mengubah seluruh rantai pencarian dan sintesis Vane menjadi non-blocking `httpx.AsyncClient` dengan kemampuan konsumsi streaming SSE.
2. **Penyelarasan Upstream & Multi-Provider**: Mengaktifkan adaptasi terhadap mode `speed` Vane native serta provider neural search (Exa/Tavily) dengan fallback berjenjang ke SearxNG lokal.
3. **Kepatuhan MemForge Native & Zero-Leakage**: Menyimpan artefak dan sintesis riset secara otomatis ke memori agen berlisensi `puu:{domain}:{agent}` dengan kuantisasi semantik terverifikasi.
4. **Sintesis Dual-Track Legal**: Memperluas kapabilitas `VaneConnector` agar mendukung sintesis **7 Pilar DIM v2.0** (Ditjen PP) melengkapi **6 Dimensi BPHN v2.0**.
5. **Orkestrasi Layer 3 Skill**: Memperkuat `VaneResearchSkill` untuk menjalankan riset multi-step otonom dan validasi langsung ke *Source of Truth* peraturan perundang-undangan (`UU_23_2014_lampiran.json` dan database PostgreSQL `mcp_knowledge`).

### 1.3 User Personas & Pengguna Sistem
* **LegalAgent (Track A & Track B)**: Memerlukan rujukan pasal hierarkis vertikal/horizontal, pengujian materi muatan, dan doktrin hukum tanpa halusinasi.
* **ResearchAgent / Drafter**: Membutuhkan pengisian kekosongan substansi (*gap-filling*) regulasi secara cepat dengan sitasi valid.
* **System Orchestrator**: Membutuhkan observasi terkuantisasi yang otomatis tersimpan ke LTM agen tanpa mengotori ruang memori domain lain.

### 1.4 Persyaratan Fungsional (Functional Requirements)
* **FR-1: Non-Blocking Async Core**: Seluruh panggilan HTTP ke SearxNG, Vane API, Groq, RunPod, dan Ollama beralih ke `httpx.AsyncClient`.
* **FR-2: Upstream Vane Adapter**: Mendukung deteksi ketersediaan Vane API endpoint `/api/search` (mode `speed`) dengan fallback otomatis ke SearxNG langsung.
* **FR-3: Multi-Provider LLM & Search Chain**:
  - Search Provider: Exa/Tavily (jika API key tersedia di `config/env/.env.ai`) ➔ SearxNG port `8091`.
  - LLM Synthesis: Groq Cloud (`qwen3.6-27b` / `gpt-oss-120b`) ➔ RunPod vLLM Serverless ➔ Local Ollama.
* **FR-4: MemForge Native Ingestion**: Integrasi langsung dengan `agent_remember` di `core/mcp-unified/tools/agent_memory_tools.py`.
  - Wajib menghasilkan JSON padat: `dense_content`, `entities`, `facts`, `importance`, `outcome`.
  - Validasi ketat namespace: `puu:regulasi:pencari`, `puu:legal:analyst`, `shared_legal`.
* **FR-5: Dual-Track Legal Synthesis**:
  - Penambahan modul `synthesize_7_pillars()` (Pilar 1: Kewenangan, Pilar 2: Kelembagaan, Pilar 3: Regulasi/Hierarki, Pilar 4: Personil, Pilar 5: Finansial/APBD, Pilar 6: Aset/SDA, Pilar 7: Prosedur/Standar).
  - Penyempurnaan `synthesize_6_dimensions()` BPHN v2.0.
* **FR-6: MCP Tool Exposure**:
  - `vane_search`: Pencarian web cepat tersintesis (asinkron).
  - `vane_deep_research`: Riset multi-tahap dengan penyimpanan LTM MemForge.
  - `vane_legal_search`: Riset regulasi spesifik dengan validasi hierarki.
  - `vane_7pillars_analyze`: Analisis komparatif DIM berbasis web retrieval.
  - `vane_gap_fill`: Pengisian kekosongan data urusan konkuren daerah.

### 1.5 Persyaratan Non-Fungsional (Non-Functional Requirements)
* **Latency Budget**: Single query `vane_search` selesai dalam rentang ≤ 6–10 detik (mode speed).
* **Storage Isolation**: Artefak laporan hasil riset wajib masuk ke `storage/reports/` atau `storage/admin_data/`. Dilarang mencemari root.
* **Zero-Sudo Policy**: Semua proses dan unit test berjalan dengan user `aseps:aseps`.
* **Resilience**: Kegagalan koneksi SearxNG atau Vane tidak boleh me-restart server MCP (harus *graceful degradation*).

---

## 🧪 2. TDD (Test-Driven Development Plan)

Pengembangan ini menerapkan pendekatan TDD ketat. Modul test dibangun terlebih dahulu sebelum implementasi inti diselesaikan.

### 2.1 Matriks Pengujian & Test Suites

| File Test | Fokus Pengujian | Target Cakupan |
| :--- | :--- | :--- |
| `tests/unit/test_vane_connector_async.py` | Memverifikasi `httpx.AsyncClient`, timeout handling, parsing snippet SearxNG, dan 3-tier LLM fallback. | > 90% cabang logika I/O |
| `tests/unit/test_vane_memforge_ingestion.py` | Memverifikasi pemanggilan `agent_remember`, pembentukan JSON padat kuantisasi, dan penolakan namespace ilegal (*Zero-Leakage*). | 100% kepatuhan taksonomi |
| `tests/unit/test_vane_7pillars.py` | Memverifikasi pembentukan konteks 7 Pilar DIM v2.0 dan struktur output rekomendasi legislatif. | Konsistensi format DIM |
| `tests/integration/test_vane_mcp_tools.py` | Menjalankan tool MCP `vane_search`, `vane_deep_research`, `vane_legal_search` dalam event loop asyncio. | Integrasi tool registry |
| `tests/integration/test_vane_research_skill.py` | Memvalidasi Layer 3 `VaneResearchSkill` mengeksekusi task dari agen tanpa memanggil tool mentah secara ilegal. | Validasi 4-Layer |

### 2.2 Kasus Uji Kritis (Test Scenarios)

#### Test Case 1: Asynchronous Concurrency & Resilience
* **Input**: 5 query simultan dijalankan via `asyncio.gather`.
* **Expectation**: Semua request selesai tanpa thread starvation, `httpx.AsyncClient` me-reuse connection pool, latency rata-rata per query stabil.

#### Test Case 2: Zero-Leakage & MemForge Namespace Enforcement
* **Input**: Panggilan `vane_deep_research(save_to_kb=True, namespace="unauthorized_namespace")`.
* **Expectation**: Sistem menolak penyimpanan atau mengarahkan ke fallback resmi `puu:regulasi:pencari` / `shared_legal` disertai audit log. Fungsi memanggil `agent_remember` dengan validasi payload padat.

#### Test Case 3: Upstream Dual-Mode Fallback
* **Input**: Simulasi Vane Next.js port 3002 aktif vs mati.
* **Expectation**: Saat port 3002 mati, konektor otomatis berpindah ke SearxNG direct port 8091 tanpa melempar unhandled exception ke user/agent.

#### Test Case 4: Sintesis 7 Pilar DIM
* **Input**: Judul Raperda/RUU "Penyelenggaraan Ketenteraman dan Ketertiban Umum di Daerah".
* **Expectation**: Output memuat evaluasi lengkap 7 pilar DIM dengan rujukan pasal UU 23/2014 dan format tabel disposisi.

---

## ✅ 3. Acceptance Criteria

- [x] (Wajib) Menggunakan `MAFCodeAgent` / runner berlisensi jika modifikasi menyangkut >2 berkas arsitektur.
- [x] Berkas `core/mcp-unified/integrations/vane_connector.py` sepenuhnya bermigrasi ke asinkron (`httpx.AsyncClient`), bebas dari pemanggilan `requests` yang memblokir thread.
- [x] Adaptasi parameter upstream `optimizationMode` (`speed`, `balanced`, `quality`) berjalan mulus pada konektor.
- [x] Dukungan konfigurasi provider pencarian LLM neural (Exa/Tavily) tersedia di konektor dengan fallback SearxNG.
- [x] Seluruh penyimpanan hasil riset beralih ke MemForge Native `agent_remember` dengan namespace berlisensi `puu:{domain}:{agent}` atau `shared_legal`.
- [x] Modul sintesis `synthesize_7_pillars()` (Track A Ditjen PP) terimplementasi dan terintegrasi di `vane_connector.py` serta `research_tools.py`.
- [x] Seluruh unit test dan integrasi test baru (`tests/unit/test_vane_*.py`) lulus 100% (*all green* - 27/27 tests passed).
- [x] Semua berkas mematuhi kepemilikan user `aseps:aseps` tanpa residu hak akses `root`.

---

## 🔨 4. Task Breakdown (Subtasks)

### EPIC 1: Modernisasi Asinkron & Upstream Alignment (Konektor Vane) ✅ SELESAI
- [x] **155-A**: Tulis unit test asinkron `tests/unit/test_vane_connector_async.py` yang menguji `httpx.AsyncClient`, connection pooling, timeout, dan fallback chain. (11/11 tests passed)
- [x] **155-B**: Refactor `core/mcp-unified/integrations/vane_connector.py` dari `requests.Session` ke `httpx.AsyncClient`, implementasikan adapter mode `speed` upstream Vane API serta deteksi provider Exa/Tavily.
- [x] **155-C**: Optimasi 3-Tier LLM Synthesis (Groq `openai/gpt-oss-120b` / `qwen3.6-27b` ➔ RunPod vLLM ➔ Ollama) dalam mode full async.

### EPIC 2: Integrasi MemForge Native & Zero-Leakage Policy ✅ SELESAI
- [x] **155-D**: Tulis unit test `tests/unit/test_vane_memforge_ingestion.py` untuk menguji kuantisasi observasi riset dan isolasi namespace `puu:{domain}:{agent}`. (7/7 tests passed)
- [x] **155-E**: Perbarui metode persistensi `format_for_knowledge_base` dan fungsi penyimpanan di `vane_connector.py` agar memanggil native tool `agent_remember` secara otomatis.
- [x] **155-F**: Hapus ketergantungan pada namespace legacy `legal_research_deep` dan arahkan ke taksonomi resmi (`puu:regulasi:pencari`, `puu:legal:analyst`, `shared_legal`) pada `vane_connector.py`, `research_tools.py`, dan `vane_research.py`.

### EPIC 3: Ekspansi Dual-Track Legal (7 Pilar DIM v2.0) ✅ SELESAI
- [x] **155-G**: Tulis test skenario 7 Pilar DIM di `tests/unit/test_vane_7pillars.py`. (3/3 tests passed)
- [x] **155-H**: Implementasikan metode `synthesize_7_pillars_async()` dan `synthesize_7_pillars()` pada `vane_connector.py` dengan prompt standar Ditjen PP (Kewenangan, Kelembagaan, Regulasi, Personil, Pembiayaan, Sarpras, Prosedur) dan Matriks Disposisi DIM (APPROVED, PARKING_LOT, ENCLAVE, ALTERNATIVE_VEHICLE, OUT_OF_SCOPE, FUTURE_AGENDA).

### EPIC 4: Pembaruan MCP Tools, Layer 3 Skill & Verifikasi Suite ✅ SELESAI
- [x] **155-I**: Update `core/mcp-unified/tools/research_tools.py` untuk mengekspos `vane_7pillars_analyze` dan menyelaraskan `vane_search`, `vane_deep_research`, `vane_legal_search` ke backend async baru.
- [x] **155-J**: Update `core/mcp-unified/skills/research/vane_research.py` (Layer 3 Skill) dan jalankan seluruh test suite (`pytest tests/unit/test_vane_*.py`) hingga 100% green. (6/6 tests passed, total 27/27 tests all green)

---

## 🔗 5. Dependensi

- **Depends on**:
  - `TASK-116`: MemForge Native Architecture & Namespace Isolation (`agent_memory_tools.py`).
  - `TASK-031`: Setup dasar Vane Docker & SearxNG port `8091`.
  - `TASK-133`: Dual-Track Legal Agent Architecture (7 Pilar DIM & 6 Dimensi BPHN).
- **Blocks**:
  - Otomatisasi Naskah Akademik & Perancangan Regulasi Berbasis Live Web Legal Search.

---

## ⚠️ 6. Risiko & Mitigasi

| Risiko | Dampak | Strategi Mitigasi |
| :--- | :--- | :--- |
| Endpoint upstream Vane Next.js (port 3002) down | Riset web terhenti | Konektor memiliki fallback instan ke port SearxNG internal (port 8091). |
| Rate-limit pada Groq Cloud API | Sintesis jawaban gagal | Otomatis fallback ke RunPod GPU vLLM atau Ollama lokal dalam rantai 3-tier. |
| Over-quota embedding saat memori disimpan | Kegagalan `agent_remember` | Kuantisasi JSON padat memotong teks maksimal 2.000 karakter sebelum embedding. |
| Pelanggaran namespace LTM | Data riset bocor lintas agen | Validasi runtime ketat menggunakan `is_access_allowed` dari `namespace_map.py`. |

---

## 📝 7. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-01 | ACTIVE | Antigravity | Inisialisasi dokumen PRD, TDD, dan Task Breakdown TASK-155 sesuai QUICKSTART |
| 2026-10-01 | ACTIVE | Antigravity | Selesai eksekusi EPIC 1 (Subtask 155-A, 155-B, 155-C): Refactor async httpx, Upstream Vane adapter, Exa/Tavily provider, dan 3-tier synthesis async. 11/11 tests pass. |
| 2026-10-01 | ACTIVE | Antigravity | Selesai eksekusi EPIC 2 (Subtask 155-D, 155-E, 155-F): Integrasi MemForge Native (`agent_remember`), kuantisasi semantik, dan penghapusan namespace legacy `legal_research_deep` -> `puu:regulasi:pencari`. 7/7 tests pass (total 18/18 tests pass). |
| 2026-10-01 | ACTIVE | Antigravity | Selesai eksekusi EPIC 3 (Subtask 155-G, 155-H): Sintesis 7 Pilar DIM v2.0 (Track A Ditjen PP) + Matriks Disposisi DIM. 3/3 tests pass (total 21/21 tests pass). |
| 2026-10-01 | COMPLETED | Antigravity | Selesai eksekusi EPIC 4 (Subtask 155-I, 155-J): Pendaftaran MCP tool `vane_7pillars_analyze`, penyesuaian Layer 3 `VaneResearchSkill`, dan verifikasi suite 27/27 unit tests 100% lulus. |




