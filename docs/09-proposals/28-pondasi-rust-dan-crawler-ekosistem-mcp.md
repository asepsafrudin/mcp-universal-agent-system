# Proposal 28: Pondasi Ekosistem Rust & Layanan Web Crawler (`satria-bot` & MCP Hub)

**Status:** IMPLEMENTASI BERTAHAP (Fase 1–3B Selesai; Fase 4–5 Siap Dieksekusi)  
**Tanggal:** 2026-12-16  
**Tier Dokumen:** Tier 3 / Proposal Desain (`docs/09-proposals/`)  
**Target Terkait:** `apps/satria-bot`, `services/rust-crawler`, `services/satria-mcp`, `servers/core`, `config/port-registry.json`, `.vscode/settings.json`, `Makefile`, `.agents/skills/`

---

## 1. Latar Belakang & Kondisi Awal

Hasil audit pada 2026-12-16 menunjukkan dua fakta dasar:
1. [`apps/satria-bot`](../../apps/satria-bot) belum memiliki fitur *web crawling* maupun *web scraping* (dependensi hanya `fastapi`, `httpx`, `pydantic`, `python-docx`, `uvicorn`; `rag_handler.py` hanya melakukan pencarian ke database PostgreSQL lokal via `vane_connector`).
2. Ekosistem MCP Unified saat ini dibangun di atas Python + Node.js. Toolchain Rust (`rustc`, `cargo`, `rust-analyzer`) belum terpasang dan belum ada konfigurasi Cargo Workspace maupun aturan agent/IDE untuk Rust.

Agar pelibatan Rust pertama kali di ekosistem MCP tidak menjadi "pulau terpisah" yang menyulitkan *quality gate*, IDE, dan deployment, diperlukan **pondasi Rust yang matang** sebelum fitur *web crawler* diimplementasikan.

---

## 2. Keputusan Arsitektur yang Diusulkan

### 2.1 Pola Integrasi: HTTP Sidecar Microservice (Bukan PyO3)
- **Keputusan:** Menjalankan layanan Rust sebagai **HTTP microservice lokal mandiri** (`axum` + `tokio`), bukan modul *embedded* Python (`PyO3`).
- **Alasan:**
  - Isolasi *fault* penuh: *panic* atau lonjakan memori pada crawler tidak menjatuhkan webhook `satria-bot` (`:8105`).
  - Bebas konflik runtime async (`tokio` vs `asyncio`).
  - Dapat dikonsumsi lintas layanan (`satria-bot`, `ai-orchestrator`, maupun server MCP modular) melalui `httpx.AsyncClient`.
  - Seragam dengan konvensi ekosistem: wajib menyediakan endpoint `GET /health` dan terdaftar di [`config/port-registry.json`](../../config/port-registry.json).

### 2.2 Pilihan Stack Web Crawling Rust
- **Jalur Utama (Domain / Multi-page Crawler):** Crate `spider` (`spider-rs`) + transformasi HTML ke Markdown (`spider_transformations`) untuk menghasilkan keluaran ringkas siap-LLM/RAG.
- **Jalur Ringan (Single-URL / Halaman Statis):** `reqwest` + `scraper` (`html5ever`) + `htmd` bila membutuhkan kontrol selector CSS spesifik dengan footprint RAM sangat kecil (~10–30 MB).
- **Fallback JS/SPA (Opsional, Fase Lanjutan):** `chromiumoxide` (CDP) hanya untuk target yang mewajibkan eksekusi JavaScript, dengan batas tab ketat.

### 2.3 Pondasi Monorepo & Ekosistem Agent/IDE
1. **Cargo Workspace & Toolchain Pinning:**
   - Satu `Cargo.toml` workspace untuk menampung service Rust (`services/<nama-service>`) dan library bersama (mis. modul SSRF guard).
   - `rust-toolchain.toml` (channel `stable`, komponen `rustfmt`, `clippy`, `rust-analyzer`) agar versi compiler seragam di lokal dan CI.
   - `Cargo.lock` wajib di-commit untuk binary service; `target/` wajib masuk `.gitignore`.
2. **Konfigurasi IDE (`.vscode/settings.json`):**
   - Tambahkan `"**/target/**": true` pada `files.watcherExclude` (dan `search.exclude` bila perlu) agar *file watcher* IDE dan pencarian agent tidak terbebani ribuan artefak kompilasi Rust.
   - Aktifkan `rust-analyzer` dengan check default `clippy`.
3. **Quality Gate (`Makefile` & CI):**
   - Tambahkan target `make rust-lint` (`cargo fmt --check && cargo clippy --all-targets -- -D warnings`) dan `make rust-test` (`cargo test --workspace`).
   - Pastikan pemanggilan `cargo` mendukung lingkungan non-interaktif agent (eksplisit ke `~/.cargo/bin` bila belum ada di `PATH`).
4. **Aturan & Skill Agent (`.agents/skills/rust-engineering/SKILL.md`):**
   - Dilarang `.unwrap()` / `.expect()` di jalur produksi (wajib `Result` + `thiserror`/`anyhow`).
   - Wajib lolos `rust-lint` dan `rust-test` sebelum menyatakan tugas selesai.
   - Daftarkan skill ke peta skill di [`.agents/AGENTS.md`](../../.agents/AGENTS.md).

### 2.4 Peta Konsumen Lintas-Kanal (`I2–I3`, `N7`)
Seluruh konsumen memanggil `rust-crawler` (`127.0.0.1:8110`) sebagai layanan tunggal melalui jalur terotorisasi masing-masing:

| Konsumen | Jalur Integrasi | Kontrol Khusus (`I2`, `N7`) | Fase |
|---|---|---|---|
| **Satria WhatsApp Bot** (`apps/satria-bot` `:8105`) | `CrawlerClient` (`httpx.AsyncClient`) → `POST /v1/scrape` | `X-Request-Id`, `max_chars` ringkas untuk WA, data pasif `untrusted_external` | Fase 3–3B *(Selesai)* |
| **LibreChat** (`services/librechat` via `satria-mcp` `:8107` / `ai-orchestrator` `:8001`) | Tool/endpoint pada `satria-mcp` → `rust-crawler` `:8110` | Token internal `X-Internal-Token` (`N7`), RBAC pengguna, penonaktifan tool berefek samping saat merangkum (`I2`), sanitasi tautan exfiltrasi (`I3`) | Fase 4 *(Direncanakan)* |
| **IDE Agent** (Antigravity, Cursor, Cline) | Tool MCP resmi pada `servers/core` atau `servers/legal` (stdio/SSE) → `rust-crawler` `:8110` | Kepatuhan kontrak MCP (`make contract-check`), tanpa pemanggilan `curl` ad-hoc ke `:8110`, konten tetap diperlakukan sebagai data pasif (`I1–I2`) | Fase 5 *(Direncanakan)* |

---

## 3. Keamanan & Kepatuhan Invariant (`AGENTS.md`)

1. **Proteksi SSRF (Wajib):** Blokir resolusi/koneksi ke alamat loopback, privat, dan link-local (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`, IPv6 `::1`/`fc00::/7`/`fe80::/10`) agar crawler tidak dapat mengakses layanan internal (`:3001`, `:8001`, `:5432`, `:5433`).
2. **Pertahanan Prompt Injection:** Seluruh konten hasil crawl diperlakukan sebagai **data pasif**; terapkan batas ukuran payload, timeout ketat, dan sanitasi sebelum diteruskan ke prompt LLM atau disimpan ke `knowledge_documents` pgvector.
3. **Storage Isolation & Higiene Secret:** Cache/artefak hasil crawl disimpan di `storage/`, bukan di direktori source. Kredensial/konfigurasi dimuat dari `config/env/`.
4. **Larangan `sudo`:** Instalasi `rustup` dilakukan di user-space (`aseps`, `$HOME/.rustup` dan `$HOME/.cargo`), tanpa `sudo`.

---

## 4. Rencana Implementasi Bertahap

### Fase 1 — Pondasi Rust & Kesiapan IDE/Agent
- [x] Instal `rustup` + komponen `rustfmt`, `clippy`, `rust-analyzer` di user-space `aseps` (tanpa `sudo`).
- [x] Tambahkan `target/` ke `.gitignore` dan `"**/target/**": true` ke `.vscode/settings.json`.
- [x] Siapkan `rust-toolchain.toml` dan `Cargo.toml` workspace.
- [x] Tambahkan target `rust-lint` dan `rust-test` di `Makefile`.
- [x] Buat `.agents/skills/rust-engineering/SKILL.md` dan daftarkan di `.agents/AGENTS.md`.
- [x] Buat *skeleton* service HTTP `axum` dengan `GET /health`, *structured logging* (`tracing`), *graceful shutdown*, dan modul SSRF guard + unit test.
- **Gate Fase 1:** `make rust-lint && make rust-test` hijau, `GET /health` merespons `200 OK`. *(Lulus 2026-12-16)*

### Fase 2 — Implementasi Web Crawler MVP
- [x] Implementasikan endpoint `POST /v1/scrape` (single URL → Markdown) dengan proteksi SSRF pasca-DNS, batas redirect (`MAX_REDIRECTS = 5`), batas ukuran body streaming (`2 MiB`), timeout, dan filter `Content-Type`.
- [x] Tambahkan unit test untuk SSRF guard (IP privat/loopback ditolak), batas ukuran payload, tipe konten non-teks, dan ekstraksi Markdown.
- **Gate Fase 2:** `make rust-lint && make rust-test` hijau untuk seluruh skenario uji. *(Lulus 2026-12-16: 9 passed)*

### Fase 3 — Integrasi `satria-bot` & Operasional
- [x] Daftarkan port `8110` (`rust-crawler`) di `config/port-registry.json`.
- [x] Tambahkan client `httpx.AsyncClient` (`apps/satria-bot/src/handlers/crawler_handler.py`) dan intent `url_reader` di `apps/satria-bot/src/intent_router.py`.
- [x] Tambahkan unit test integrasi di `apps/satria-bot/scripts/test_crawler_handler.py`.
- [x] Siapkan unit `systemd` di `infrastructure/systemd/rust-crawler.service` (`User=aseps`) dan binary release `/home/aseps/MCP/target/release/rust-crawler`.
- **Gate Fase 3:** `make rust-lint && make rust-test` + `pytest` di `apps/satria-bot` hijau. *(Lulus 2026-12-16)*

### Fase 3B — Hardening Gerbang A (Kelayakan Internal & Pra-Produksi)
- [x] **URL & Port Guard (`U3–U5`):** Tolak `user:pass@host`, batasi port hanya `80` (`http`) dan `443` (`https`), batasi panjang URL (≤ 2048 byte), tolak karakter kontrol & `%0d`/`%0a`.
- [x] **Batas Konkurensi (`R5`):** Tambahkan `tokio::sync::Semaphore` global pada `rust-crawler`.
- [x] **Sanitasi Teks Tersembunyi (`E3`):** Hapus elemen `hidden`, `aria-hidden="true"`, `display:none`/`visibility:hidden`, serta karakter *zero-width* & bidi control Unicode.
- [x] **Kontrak Error & Trust (`K2–K4`, `I1`):** Sertakan `retryable: bool`, `trust: "untrusted_external"`, `original_length`, `schema_version`, dan jangan bocorkan IP internal pada pesan error HTTP ke klien.
- [x] **Observability & Readiness (`O2`, `L1–L2`):** Pisahkan `GET /health` & `GET /ready`, teruskan `X-Request-Id`, dan dilarang mencatat URL lengkap/query string di log (catat domain/host saja).
- **Gate Fase 3B:** Seluruh uji Gerbang A di `make rust-lint && make rust-test` + `pytest` `satria-bot` hijau. *(Lulus 2026-12-16: 10 Rust tests + 75 satria-bot tests)*

### Fase 4 — Integrasi LibreChat (`satria-mcp` / `ai-orchestrator`) & Gerbang B Keamanan
- [x] **Autentikasi Antarlayanan (`N7`):** Tambahkan verifikasi header `X-Internal-Token` (dimuat dari `config/env/`) pada `rust-crawler` `:8110` dan teruskan token dari seluruh klien Python (`satria-bot`, `satria-mcp`).
- [x] **Integrasi LibreChat:** Hubungkan `rust-crawler` ke `services/satria-mcp` (`:8107`) pada jalur URL langsung `riset_cepat` dengan `X-Request-Id` per sesi pengguna dan validasi RBAC.
- [x] **Isolasi Efek Samping LLM (`I2`, `I3`):** Bungkus payload dengan `trust: "untrusted_external"`, `side_effects_allowed: false`, `instruction_guard`, dan sanitasi tautan/gambar exfiltrasi pada keluaran.
- **Gate Fase 4:** Tes integrasi token `N7` (tanpa token → `401`), tes kontrak `satria-mcp`, dan uji injeksi `I2–I3` hijau. *(Lulus 2026-12-16: 11 Rust tests + 3 satria-mcp tests + 4 satria-bot tests)*

### Fase 5 — Integrasi IDE Agent (`servers/core` / `servers/legal`) & Observability Lanjutan
- [x] **Tool MCP Kanonik untuk IDE Agent:** Bungkus pemanggilan `http://127.0.0.1:8110/v1/scrape` sebagai tool MCP resmi `rust_scrape_url` di `servers/core/tools/web.py` sesuai kontrak stdio/SSE (`tag_untrusted`) agar Antigravity, Cursor, dan Cline tidak memanggil `:8110` secara ad-hoc.
- [x] **Metrik & Audit (`L3`, `L4`):** Tambahkan endpoint `GET /metrics` dasar (latensi rata-rata, total request, jumlah `SSRF_BLOCKED` & `UNAUTHORIZED`, *truncation*) serta *contract test* JSON bersama (`K7`) di `servers/tests/test_rust_crawler_contract.py`.
- **Gate Fase 5:** `make contract-check`, `make lint`, dan `make rust-lint && make rust-test` hijau. *(Lulus 2026-12-16)*

### Fase 6 — Kapabilitas Firecrawl-Style, Local-First Sync & Optimasi `ai-orchestrator`
- [x] **Multi-Format & Pemetaan Domain (`rust-crawler` `:8110`):** Tambahkan parameter `formats` (`markdown`, `html`, `links`, `pdf_links`), deteksi `likely_js_rendered` (`E8`) & `BLOCKED_BY_SITE` (`E5`), serta endpoint `POST /v1/map` (halaman + `/sitemap.xml`).
- [x] **Local-First Cache-Aside (`servers/knowledge/web_sync_cache.py`):** Implementasikan `WebSyncCache` 4 langkah (cek TTL lokal → fetch `rust-crawler` / fallback Tier-2 → diff `SHA-256` di `storage/web_cache/` → gate persetujuan Invariant #6 sebelum `pgvector`).
- [x] **Sinkronisasi API JDIH Kemendagri (`scripts/ops/sync_jdih_kemendagri.py`):** Tarik 1.865 regulasi dari `https://jdih.kemendagri.go.id/api/v1/produk-hukum` secara inkremental ke `storage/admin_data/jdih_kemendagri_state.json` dan `nspk_regulasi_master` (`:5433`), terhubung ke `apps/satria-bot/src/handlers/rag_handler.py`.
- [x] **Peningkatan `services/ai-orchestrator` (`:8001`):** Tambahkan `query_rewriter.py`, `rust_crawler_adapter.py` (`read_web_url` dengan *context budget* 3.500 char), *progressive tool disclosure* (`submodules/satria/tools.py`), perluasan `REGULATION_KEYWORDS` (`prompts.py`), perbaikan `exclude_prefixes` (`mcp_bridge.py` mencegah duplikasi `vane_search`), serta *Golden Query Set* (`tests/test_golden_query_set.py`).
- **Gate Fase 6:** `make rust-lint && make rust-test` (12 passed), `pytest` `satria-bot` (75 passed), `pytest tests/` `ai-orchestrator` (153 passed), `make lint`, `make agents-rules-check`, dan `make docs-drift-check` hijau. *(Lulus 2026-12-16)*

---

## 5. Taksonomi Kontrol & Gerbang Rilis

| Gerbang | Cakupan Kontrol Wajib | Target Kesiapan |
|---|---|---|
| **Gerbang A** *(Internal / Dev)* | `U1–U5`, `N1–N6`, `R1–R5`, `R8`, `C1–C2`, `E1–E3`, `K1–K4`, `O1–O3`, `L1–L2`, `S1–S3`, `I1` | Layak uji internal & integrasi `satria-bot` mode *shadow*. |
| **Gerbang B** *(Pengguna Nyata / Grup WA)* | Gerbang A + `N7` (token antarlayanan), `N8` (egress firewall), `R6–R7`, `C3`, `C5`, `E4–E7`, `K5–K7`, `O4–O5`, `L3–L4`, `I2–I4`, `S4–S7`, `H1–H2` | Layak aktif di produksi WhatsApp / grup publik. |

*Catatan:* Setiap perubahan pada modul jaringan atau parsing `rust-crawler` wajib menyebut ID kontrol yang terdampak dan menambah/menjalankan tes gerbangnya.

---

## 6. Prasyarat Sebelum Eksekusi
Sebelum Fase 1 dimulai, diperlukan konfirmasi atas:
1. Izin instalasi `rustup` ke `$HOME` user `aseps` (`~/.rustup` & `~/.cargo`).
2. Target use case prioritas di Fase 2: *single-URL reader* (untuk ringkasan link di WhatsApp) atau *full-domain crawler* (untuk ingest regulasi ke `storage/` / pgvector).
