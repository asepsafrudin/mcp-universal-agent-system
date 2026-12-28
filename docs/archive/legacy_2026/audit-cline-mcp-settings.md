# Audit: Cline MCP Settings vs Modular MCP Servers

> **Tanggal**: 2026-08-11 (Update)  
> **Tujuan**: Memetakan konfigurasi MCP yang ada di Cline IDE settings vs service modular MCP yang tersedia di proyek.

> **DEPRECATED (2026-10-12):** Ini snapshot **2026-08-11**. `Serena` MCP kini **retired** (lihat `.agents/AGENTS.md` §6) — baris "✅ Aktif" untuk `serena` di bawah bersifat historis; navigasi kode memakai `symbol-indexer`/`semantic-tools` native `mcp-unified`. Untuk stack aktif terbaru, rujuk `.agents/AGENTS.md` §6.

---

## 📋 Konfigurasi Aktual

File: `~/.vscode-server/data/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json`

### Server yang Sudah Terdaftar
| Server | Type | Command | Status |
|--------|------|---------|--------|
| `serena` | stdio | `uv run serena-mcp-server` | ✅ Aktif |
| `rust-mcp-filesystem` | stdio | `npx @rustmcp/rust-mcp-filesystem` | ✅ Aktif |
| `github` | stdio | `/bin/bash scripts/run_github_mcp.sh` | ✅ Aktif |
| `mcp-unified` | stdio | `.venv/bin/python scripts/run_mcp_unified_stdio.py` | ✅ Aktif |
| `mcp-unified-sse` | sse | `http://localhost:8000/sse` | ✅ Aktif |
| `mcp-github-bridge` | stdio | `/bin/bash services/modular-mcp/scripts/run_github_bridge.sh` | ✅ Aktif |
| `mcp-supabase-bridge` | stdio | `/bin/bash services/modular-mcp/scripts/run_supabase_bridge.sh` | ✅ Aktif |

---

## 🏗️ Service Modular MCP yang Tersedia

### 1. **Serena** (`deployments/services/serena/`)
- **Status**: ✅ Sudah terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/serena`
- **Protocol**: stdio
- **Cwd**: `deployments/services/serena`
- **Catatan**: Sudah sesuai dengan konfigurasi saat ini.

### 2. **Rust MCP Filesystem** (NPM Package)
- **Status**: ✅ Sudah terkonfigurasi
- **Command**: `npx -y @rustmcp/rust-mcp-filesystem@latest`
- **Flags**: `--allow-write /home/aseps /`
- **Catatan**: Package eksternal, bukan service lokal.

### 3. **GitHub MCP Server** (Docker)
- **Status**: ✅ Sudah terkonfigurasi
- **Image**: `ghcr.io/github/github-mcp-server`
- **Env**: `GITHUB_PERSONAL_ACCESS_TOKEN` (dari `config/env/.env.workspace` via wrapper script)
- **Catatan**: Berjalan via Docker, token di-load dari `.env` (tidak hardcoded).

### 4. **MCP Unified** (`core/mcp-unified/`)
- **Status**: ✅ Sudah terkonfigurasi
- **Entry Point**: `core/mcp-unified/mcp_server.py`
- **Mode**: stdio (via `scripts/run_mcp_unified_stdio.py`)
- **Cwd**: `core/mcp-unified`
- **Command**: `.venv/bin/python scripts/run_mcp_unified_stdio.py`
- **Dependensi**: Environment variables di-load dari `config/env/` (POSTGRES, REDIS, dll)
- **Potensi**: Server MCP terpadu dengan tool registry, memory, intelligence layer.

### 5. **MCP Unified SSE** (`core/mcp-unified/mcp_server_sse.py`)
- **Status**: ✅ Sudah terkonfigurasi
- **Entry Point**: `core/mcp-unified/mcp_server_sse.py`
- **Mode**: sse
- **URL**: `http://localhost:8000/sse`
- **Port**: 8000 (localhost only)
- **Catatan**: Persistent HTTP server, berjalan sebagai daemon.

### 6. **GitHub Bridge** (`services/modular-mcp/servers/bridge/github_server.py`)
- **Status**: ✅ Sudah terkonfigurasi
- **Path**: `services/modular-mcp/servers/bridge/github_server.py`
- **Mode**: stdio (via `scripts/run_github_bridge.sh`)
- **Command**: `/bin/bash services/modular-mcp/scripts/run_github_bridge.sh`
- **Env**: `GITHUB_PAT` (dari `.env` root)
- **Tools**: 15 (repo, issues, PR, search, user)
- **Catatan**: Baca+tulis penuh, agnostik (bisa dipakai Cline, Antigravity, dll).

### 7. **Supabase Bridge** (`services/modular-mcp/servers/bridge/supabase_server.py`)
- **Status**: ✅ Sudah terkonfigurasi
- **Path**: `services/modular-mcp/servers/bridge/supabase_server.py`
- **Mode**: stdio (via `scripts/run_supabase_bridge.sh`)
- **Command**: `/bin/bash services/modular-mcp/scripts/run_supabase_bridge.sh`
- **Env**: `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_TOKEN` (dari `.env` root)
- **Tools**: 10 (CRUD via PostgREST + DDL via Management API)
- **Catatan**: Baca+tulis penuh, agnostik.

### 8. **Vane** (`deployments/services/vane/`)
- **Status**: ❌ BELUM terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/vane`
- **Jenis**: Next.js dashboard untuk AI (bukan MCP server murni)
- **Port**: 3000 (default Next.js)
- **Catatan**: Lebih cocok sebagai web app, bukan MCP stdio server.

### 7. **WAHA** (WhatsApp Gateway) (`deployments/services/waha/`)
- **Status**: ❌ BELUM terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/waha`
- **Protocol**: HTTP/SSE (bukan stdio)
- **Port**: 3000
- **Catatan**: WhatsApp gateway, diakses via HTTP API, bukan MCP stdio.

### 8. **Database** (`deployments/services/database/`)
- **Status**: ❌ BELUM terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/database`
- **Jenis**: PostgreSQL + Redis (infrastruktur)
- **Catatan**: Bukan MCP server, melainkan backend storage.

### 9. **Doc Processor** (`deployments/services/doc-processor/`)
- **Status**: ❌ BELUM terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/doc-processor`
- **Jenis**: OCR processing service (Python script)
- **Catatan**: Bukan MCP server formal, melainkan utility script.

### 10. **Google** (`deployments/services/google/`)
- **Status**: ❌ BELUM terkonfigurasi
- **Path**: `/home/aseps/MCP/deployments/services/google`
- **Jenis**: Google OAuth setup script
- **Catatan**: Bukan MCP server, utility setup saja.

---

## 🔍 Analisis & Rekomendasi

### Yang Sudah Baik:
- Konfigurasi `serena` sudah sesuai dengan working directory yang benar.
- Konfigurasi `github` menggunakan Docker dengan env variable untuk token.
- Konfigurasi `rust-mcp-filesystem` menggunakan package npm dengan flags yang tepat.
- Konfigurasi `mcp-unified` menggunakan wrapper script untuk load env dari `config/env/`.
- Konfigurasi `mcp-unified-sse` terhubung ke persistent server di port 8000.

### Perbaikan yang Sudah Dilakukan (2026-08-11):

#### 1. **PYTHONPATH Rusak Diperbaiki**
- **Sebelum**: `PYTHONPATH` menunjuk ke `/home/aseps/MCP/connectors/services/serena/src` (folder tidak ada)
- **Sesudah**: `PYTHONPATH` di-load dari `config/env/.env.core` via wrapper script, mengikuti standar `.env.example`

#### 2. **Hardcoded Secret Dihapus**
- **Sebelum**: `POSTGRES_PASSWORD` dan `GITHUB_PERSONAL_ACCESS_TOKEN` hardcoded di `cline_mcp_settings.json`
- **Sesudah**: 
  - `mcp-unified`: Secret di-load dari `config/env/.env.core` via `scripts/run_mcp_unified_stdio.py`
  - `github`: Token di-load dari `config/env/.env.workspace` via `scripts/run_github_mcp.sh`

#### 3. **SSE Server Ditambahkan**
- **Sebelum**: `mcp_server_sse.py` berjalan di port 8000 tapi tidak terdaftar di Cline
- **Sesudah**: Entri `mcp-unified-sse` ditambahkan dengan URL `http://localhost:8000/sse`

### Yang Perlu Diperhatikan:

#### 1. **Reload Cline Window**
Setelah mengubah `cline_mcp_settings.json`, perlu reload Cline window agar server MCP di-restart dengan konfigurasi baru.

#### 2. **Wrapper Script**
- `scripts/run_mcp_unified_stdio.py` — Load env dari `config/env/` lalu exec `mcp_server.py`
- `scripts/run_github_mcp.sh` — Load `GITHUB_PAT` dari `config/env/.env.workspace` lalu jalankan Docker

#### 3. **Service Lain (Prioritas RENDAH)**
Service seperti `vane`, `waha`, `database`, `doc-processor`, dan `google` **tidak perlu** ditambahkan ke konfigurasi Cline MCP karena:
- Bukan MCP server formal (bukan stdio protocol)
- Adalah infrastruktur pendukung (DB, WhatsApp gateway)
- Adalah web app (Next.js dashboard)
- Adalah utility script (OCR, Google OAuth)

---

## 📝 Langkah Implementasi yang Disarankan

### Opsi A: Tambah MCP Unified Saja
Jika ingin fokus pada server MCP utama:
1. Pastikan PostgreSQL dan Redis berjalan.
2. Tambahkan konfigurasi `mcp-unified` ke `cline_mcp_settings.json`.
3. Set environment variables yang dibutuhkan.
4. Test koneksi via Cline IDE.

### Opsi B: Full Modular MCP Stack
Jika ingin semua service modular aktif:
1. Tambahkan `mcp-unified` sebagai primary MCP server.
2. Gunakan tool di dalam `mcp-unified` untuk mengontrol service lain (WhatsApp, Telegram, dll) via `service_controller.py`.
3. Jangan tambahkan service non-MCP ke konfigurasi Cline.

---

## ⚠️ Catatan Penting

1. **Environment Variables**: MCP Unified membutuhkan kredensial database yang aman. Jangan hardcode di `cline_mcp_settings.json`. Gunakan `config/env/` di direktori proyek.

2. **Conflict Port**: Jika menjalankan multiple service, pastikan port tidak bentrok:
   - MCP Unified SSE: 8000
   - Vane Dashboard: 3000
   - WAHA: 3000 (bentrok dengan Vane!)

3. **Dependencies**: MCP Unified membutuhkan Python venv yang terinstall. Pastikan `requirements.txt` sudah diinstall.

4. **Working Directory**: Cline MCP settings menggunakan `cwd` yang berbeda-beda per server. Pastikan path benar:
   - `serena`: `deployments/services/serena`
   - `mcp-unified`: `core/mcp-unified`

---

## 🎯 Kesimpulan

Konfigurasi saat ini **menggunakan 5 dari 10 service modular** yang tersedia (serena, rust-mcp-filesystem, github, mcp-unified, mcp-unified-sse). Semua secret sudah dipindahkan ke `config/env/` dan tidak ada lagi hardcoded credential di settings.

Service lain (vane, waha, database, doc-processor, google) **tidak perlu** ditambahkan ke konfigurasi Cline karena bukan MCP server formal, melainkan infrastruktur atau web app.

---

## 📚 Referensi

- [MCP Unified README](mcp-unified/README.md)
- [MCP Server Entry Point](mcp-unified/mcp_server.py)
- [Service Controller](mcp-unified/services/service_controller.py)
- [Deployments Services](deployments/services/)
- [Environment Configuration](docs/04-operations/07-environment-configuration.md)