# Ikhtisar Tumpukan MCP Modular Aktif

> Dokumen referensi tumpukan server dan domain MCP aktif di workspace `/home/aseps/MCP`.
> File ini dirujuk oleh `AGENTS.md` untuk memisahkan daftar inventaris tools dari aturan inti agen.

Orchestrator menggunakan Decision Server (`:8009`) sebagai hard dependency dan memanggil server domain melalui HTTP. Saat Orchestrator digunakan, server tujuan yang dirutekan juga harus tersedia.

## 1. Arsitektur dan Server Aktif

Workspace `/home/aseps/MCP` menggunakan suite server modular independen di `servers/`. Runner stdio untuk klien Copilot/IDE adalah `python -m servers.stdio_runner <domain>`. Office, ULA, dan Legal juga menyediakan SSE pada port terdaftar masing-masing. Monolit `core/mcp-unified` bukan stack kanonik dan **sudah dipensiunkan**: port `:8000` ditandai `deprecated` pada `config/port-registry.json`, unit legacy `mcp-unified.service` berada pada keadaan inactive/disabled (TASK-314, 25 November 2026). Konsumen yang tersisa harus diarahkan ke suite modular; menghidupkan kembali `:8000` tidak diizinkan.

Bukti retirement: `systemctl is-active mcp-unified` = `inactive`, `is-enabled` = `disabled`, dan tidak ada listener pada `127.0.0.1:8000`. Referensi historis yang masih menyebut `:8000` pada dokumen lama diperlakukan sebagai catatan sejarah, bukan sebagai petunjuk operasional.

| Identitas Server | Transport | Perintah / Endpoint | Fungsi & Kapabilitas Utama |
| :--- | :---: | :--- | :--- |
| **`mcp-core-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner core` | Filesystem, shell terjaga, harness indeks/pohon GDrive, system, web, dan dev tools (22 tools) |
| **`mcp-memory-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner memory` | SQLite memory, pgvector LTM `shared_tech`, dan inspeksi baca-saja 74 tabel PostgreSQL (12 tools) |
| **`mcp-knowledge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner knowledge` | Workspace RAG, indexing, dan hybrid retrieval (5 tools) |
| **`mcp-skills-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner skills` | Registry procedural memory dan pencarian semantik (7 tools) |
| **`mcp-document-server`** | `stdio` / `http` | `target/release/mcp-rust-hub --module document --transport stdio` (stdio, Rust); HTTP `:8007`; fallback Python `.venv/bin/python -m servers.stdio_runner document` | OCR dan pemrosesan PDF: `ocr_extract_text`, `ocr_parse_document` dengan delegasi `oar-worker` + Ollama VLM (2 tools). Cutover Rust TASK-370 (2026-12-30); rollback `MCP_RUNTIME=python .venv/bin/python scripts/ops/mcp_servers.py restart document` |
| **`mcp-bridge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner bridge` | Integrasi Telegram, Gmail, Gemini, Vision OCR, dan Mikrotik (17 tools) |
| **`mcp-decision-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner decision` | Routing tugas dan penilaian risiko/prioritas (6 tools) |
| **`mcp-orchestrator-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner orchestrator` | Eksekusi tugas lintas-server dengan retry/fallback dan Agentic Task Manager (11 tools) |
| **`mcp-office-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner office`; SSE `:8017` | Administrasi dokumen, generator naskah dinas, dan inspeksi format DOCX/PDF (34 tools) |
| **`mcp-ula-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner ula`; SSE `:8018` | Intake, SLA, validasi, arsip Supabase & SRIKANDI, dan rekap ULA (18 tools) |
| **`mcp-legal-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner legal`; SSE `:8019` | Analisis hukum, verifikasi regulasi, audit DIM, dan riset (12 tools) |
| **`mcp-fs-server`** | `stdio` / `http` | `target/release/mcp-rust-hub --module fs --transport stdio` (stdio, Rust); HTTP `:8020`; fallback Python `.venv/bin/python -m servers.stdio_runner fs` | Toolset Octofs untuk coding agent: tree, read ber-nomor baris, write atomik, edit substring unik, patch unified diff, search, find, git read-only (8 tools) |

### Kanal Operasi (`ops_mode`)

Setiap server memiliki `ops_mode` pada `config/modular-servers.json`: `runner` (default, non-sudo via `make start`), `unit` (unit systemd), atau `container` (docker compose). Generator `scripts/ops/generate_systemd_units.py` **hanya** membuat unit untuk `ops_mode="unit"`; unit bersifat opt-in.

| Server | `ops_mode` | Pengelola saat ini |
| :--- | :---: | :--- |
| core | `unit` | unit sistem `mcp-core-server.service` (root, dipasang manusia) |
| memory, knowledge, skills, document, bridge, decision, office, ula, legal, orchestrator, fs | `runner` | `scripts/ops/mcp_servers.py` (non-sudo) |

> Kebijakan 1 Desember 2026: unit systemd **user** dibatalkan. Office, legal, dan ula yang sebelumnya berjalan sebagai unit user kini dikelola runner. Generator hanya memelihara unit untuk `core`; unit modul lain tidak lagi dihasilkan dan sudah dipangkas dengan `--prune`.

## 2. Pemisahan Domain & "Code is Code, Data is Storage"
- **Office Engine**: Logika manipulasi murni berada di `shared/office/` (`shared.office`), terpisah dari transport server.
- **Database Kanonik**:
  - Memory SQLite: `storage/admin_data/memory_v2.db`
  - Knowledge SQLite: `storage/admin_data/knowledge_v2.db`
  - PostgreSQL Relasional: Port 5433 / `mcp_knowledge` (user `mcp_user`)
- **Manifest Otoritatif**: `config/modular-servers.json` (Single Source of Truth port & server ID).
- **Konfigurasi workspace Copilot**: `.mcp.json` di root dengan `chat.mcp.workspaceRootConfig.enabled`; `.vscode/mcp.json` hanya untuk kompatibilitas klien Local/legacy.

## 3. Server Stdio Non-Modular (di Luar Manifest)

Server berikut **tidak** ada di `config/modular-servers.json` (tanpa port, tanpa `ops_mode`); klien menjalankannya langsung lewat stdio dan prosesnya hidup selama sesi klien.

| Identitas Server | Transport | Perintah | Fungsi & Kapabilitas Utama |
| :--- | :---: | :--- | :--- |
| `mcp-execution-engine` | `stdio` | `target/release/mcp-execution-engine --workspace storage/tmp/exec-sandbox` | Eksekusi kode JS/TS/Python dalam sandbox sementara dan validasi sintaks tree-sitter (2 tools: `execute_code`, `validate_syntax`). Kode Rust di `services/mcp-execution-engine`; lihat [`30-mcp-execution-engine.md`](../02-architecture/30-mcp-execution-engine.md). |
| `mcp-github-bridge`, `mcp-supabase-bridge` | `stdio` | `scripts/ops/run_github_bridge.sh`, `scripts/ops/run_supabase_bridge.sh` | Jembatan GitHub dan Supabase (wrapper memuat kredensial dari `config/env/`). |

## 4. Lokasi Registrasi per Klien

Satu server harus didaftarkan **di setiap klien**; klien tidak saling membaca file konfigurasi.

| Klien | File konfigurasi | Catatan |
| :--- | :--- | :--- |
| Copilot / Claude Code / klien `.mcp.json` | `.mcp.json` (root repo) | Di-commit; 15 entri (12 modular termasuk `mcp-fs-server` + 2 bridge + `mcp-execution-engine`). `mcp-fs-server` dan `mcp-document-server` memakai binary Rust `mcp-rust-hub --module <id> --transport stdio` dengan fallback Python `servers.stdio_runner <id>` (document: HTTP `:8007` / `MCP_RUNTIME=python`). |
| Antigravity / Gemini | `~/.gemini/config/mcp_config.json` | Di luar repo, izin `0600`. Folder tool otomatis muncul di `~/.gemini/antigravity/mcp/<server>/` setelah reload IDE. |
| Cline | `…/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json` | Terpasang di `~/.cursor-server/data/User/`; `autoApprove` kosong untuk `mcp-execution-engine`. |
| Kimi / VS Code lokal | `.kimi-code/mcp.json`, `.vscode/mcp.json` | Kompatibilitas; `mcp-execution-engine` belum didaftarkan di sini. |

> Setelah mengubah konfigurasi klien, reload IDE lalu buktikan dengan memanggil tool dari klien itu (bukan hanya melihat daftar). Pada 17 Desember 2026 `validate_syntax` dan `execute_code` terbukti jalan dari Antigravity.

## 3. Worker & Engine Kanonik (`config/worker-registry.json`)

Sebelum membangun pipeline pemrosesan baru (OCR, diagram, crawling, verifikasi UI, eksekusi terisolasi), periksa tabel di bawah dan gunakan klien Python kanonik di `shared/` bila tersedia:

| Worker ID | Jenis | Lokasi Service | Klien Python | Default Untuk | Skill Rujukan |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`ocr-worker`** | `rust-cli` | `services/ocr-worker` | `shared/ocr_worker.py` | Tier 2 local OCR (`text`, `layout`, `geometry`) | `vision-ocr-tiers` |
| **`doctr-worker`** | `python-service` | `services/doctr-worker` | `servers/document/tools/ocr_client.py` | Fallback Tier 2 local OCR HTTP (`:8090`) | `vision-ocr-tiers` |
| **`diagram-worker`** | `rust-cli` | `services/diagram-worker` | — | Rendering diagram dan artefak visual | `diagram-artifacts` |
| **`rust-crawler`** | `rust-service` | `services/rust-crawler` | — | Web scraping & hybrid browser bridge (`:8110`) | `hybrid-browser-crawler` |
| **`ui-verifier`** | `rust-cli` | `services/ui-verifier` | — | Verifikasi antarmuka web | `hybrid-browser-crawler` |
| **`mcp-execution-engine`** | `rust-cli` | `services/mcp-execution-engine` | — | Eksekusi kode terisolasi | `rust-engineering` |
