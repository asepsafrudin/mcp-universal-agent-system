# Ikhtisar Tumpukan MCP Modular Aktif

> Dokumen referensi tumpukan server dan domain MCP aktif di workspace `/home/aseps/MCP`.
> File ini dirujuk oleh `AGENTS.md` untuk memisahkan daftar inventaris tools dari aturan inti agen.

Orchestrator menggunakan Decision Server (`:8009`) sebagai hard dependency dan memanggil server domain melalui HTTP. Saat Orchestrator digunakan, server tujuan yang dirutekan juga harus tersedia.

## 1. Arsitektur dan Server Aktif

Workspace `/home/aseps/MCP` menggunakan suite server modular independen di `servers/`. Runner stdio untuk klien Copilot/IDE adalah `python -m servers.stdio_runner <domain>`. Office, ULA, dan Legal juga menyediakan SSE pada port terdaftar masing-masing. Monolit `core/mcp-unified` bukan stack kanonik dan **sudah dipensiunkan**: port `:8000` ditandai `deprecated` pada `config/port-registry.json`, unit legacy `mcp-unified.service` berada pada keadaan inactive/disabled (TASK-314, 25 November 2026). Konsumen yang tersisa harus diarahkan ke suite modular; menghidupkan kembali `:8000` tidak diizinkan.

Bukti retirement: `systemctl is-active mcp-unified` = `inactive`, `is-enabled` = `disabled`, dan tidak ada listener pada `127.0.0.1:8000`. Referensi historis yang masih menyebut `:8000` pada dokumen lama diperlakukan sebagai catatan sejarah, bukan sebagai petunjuk operasional.

| Identitas Server | Transport | Perintah / Endpoint | Fungsi & Kapabilitas Utama |
| :--- | :---: | :--- | :--- |
| **`mcp-core-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner core` | Filesystem, shell terjaga, harness indeks/pohon GDrive, system, web, dan dev tools (19 tools) |
| **`mcp-memory-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner memory` | SQLite memory, pgvector LTM `shared_tech`, dan inspeksi baca-saja 74 tabel PostgreSQL (12 tools) |
| **`mcp-knowledge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner knowledge` | Workspace RAG, indexing, dan hybrid retrieval (5 tools) |
| **`mcp-skills-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner skills` | Registry procedural memory dan pencarian semantik (7 tools) |
| **`mcp-document-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner document` | OCR dan pemrosesan PDF (2 tools) |
| **`mcp-bridge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner bridge` | Integrasi Telegram, Gmail, Gemini, Vision OCR, dan Mikrotik (17 tools) |
| **`mcp-decision-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner decision` | Routing tugas dan penilaian risiko/prioritas (6 tools) |
| **`mcp-orchestrator-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner orchestrator` | Eksekusi tugas lintas-server dengan retry/fallback (5 tools) |
| **`mcp-office-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner office`; SSE `:8017` | Administrasi dokumen, generator naskah dinas, dan inspeksi format DOCX/PDF (26 tools) |
| **`mcp-ula-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner ula`; SSE `:8018` | Intake, SLA, validasi, arsip Supabase & SRIKANDI, dan rekap ULA (15 tools) |
| **`mcp-legal-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner legal`; SSE `:8019` | Analisis hukum, verifikasi regulasi, audit DIM, dan riset (12 tools) |

### Kanal Operasi (`ops_mode`)

Setiap server memiliki `ops_mode` pada `config/modular-servers.json`: `runner` (default, non-sudo via `make start`), `unit` (unit systemd), atau `container` (docker compose). Generator `scripts/ops/generate_systemd_units.py` **hanya** membuat unit untuk `ops_mode="unit"`; unit bersifat opt-in.

| Server | `ops_mode` | Pengelola saat ini |
| :--- | :---: | :--- |
| core | `unit` | unit sistem `mcp-core-server.service` (root, dipasang manusia) |
| memory, knowledge, skills, document, bridge, decision, office, ula, legal, orchestrator | `runner` | `scripts/ops/mcp_servers.py` (non-sudo) |

> Kebijakan 1 Desember 2026: unit systemd **user** dibatalkan. Office, legal, dan ula yang sebelumnya berjalan sebagai unit user kini dikelola runner. Generator hanya memelihara unit untuk `core`; unit modul lain tidak lagi dihasilkan dan sudah dipangkas dengan `--prune`.

## 2. Pemisahan Domain & "Code is Code, Data is Storage"
- **Office Engine**: Logika manipulasi murni berada di `shared/office/` (`shared.office`), terpisah dari transport server.
- **Database Kanonik**:
  - Memory SQLite: `storage/admin_data/memory_v2.db`
  - Knowledge SQLite: `storage/admin_data/knowledge_v2.db`
  - PostgreSQL Relasional: Port 5433 / `mcp_knowledge` (user `mcp_user`)
- **Manifest Otoritatif**: `config/modular-servers.json` (Single Source of Truth port & server ID).
- **Konfigurasi workspace Copilot**: `.mcp.json` di root dengan `chat.mcp.workspaceRootConfig.enabled`; `.vscode/mcp.json` hanya untuk kompatibilitas klien Local/legacy.
