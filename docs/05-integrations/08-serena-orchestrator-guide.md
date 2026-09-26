# 08-serena-orchestrator-guide — Panduan Operasional Serena untuk AI Orchestrator

**Last Updated:** 2026-08-31  
**Status:** ACTIVE

---

## 🏗️ Gambaran Arsitektur

Serena MCP adalah **code intelligence server** berbasis LSP (Language Server Protocol). Dalam arsitektur MCP Universal Agent System, Serena berperan sebagai lapisan **symbol-level retrieval & editing** — bukan orchestrator, bukan LTM.

```mermaid
graph TD
    Orchestrator[AI Orchestrator\nmcp-unified] -->|"serena_pool_spawn(project)"| Pool[SerenaInstancePool\ntools/serena/instance_pool.py]
    Pool -->|"spawn + health-check"| I1[Instance: MCP\nport 8200]
    Pool -->|"spawn + health-check"| I2[Instance: korespondensi-server\nport 8201]
    I1 -->|SSE| Bridge[run_serena_remote_bridge.py\nlocalhost:8200 → colab/serena.supd2.net]
    I2 -->|SSE| Bridge2[serena-mcp-server\nlocalhost:8201]
```

---

## ⚠️ Prinsip Fundamental yang Wajib Dipahami

### 1. Serena Stateful — Satu Project Per Instance

Serena menyimpan state project yang aktif dalam memorinya. **Satu instance hanya untuk satu project aktif sekaligus.**

❌ **Jangan lakukan ini:**
```python
# SALAH: satu instance untuk dua project
await serena_tool("find_symbol", symbol="SuratKeluar", project="korespondensi")
await serena_tool("find_symbol", symbol="MCPServer", project="MCP")  # ← state tercampur
```

✅ **Lakukan ini:**
```python
# BENAR: gunakan pool untuk mendapatkan instance per project
async with pool.managed("korespondensi-server") as kor_instance:
    # gunakan kor_instance.sse_url untuk MCP tools
    ...

async with pool.managed("MCP") as mcp_instance:
    ...
```

### 2. LTM di Luar Serena

Serena **tidak menyediakan long-term memory lintas sesi**. Memory Serena (`.serena/memories/`) bersifat ephemeral dan project-scoped.

| Kebutuhan | Gunakan |
|-----------|---------|
| Symbol lookup, find/replace kode | Serena tools |
| Long-term memory & context | `memory_save` / `memory_search` (mcp-unified) |
| Dokumen & RAG | `knowledge_search` (PostgreSQL + pgvector) |
| State antar sesi | Redis atau PostgreSQL |

### 3. Context Mode: `agent` (Bukan `ide-assistant`)

Serena harus dijalankan dengan context `agent` untuk skenario orchestrator-driven:

```bash
serena-mcp-server start-mcp-server \
    --transport sse \
    --port 8200 \
    --context agent \   ← WAJIB untuk orchestrator
    --project-path /home/aseps/MCP/workspace/korespondensi-server
```

---

## 🔐 Keamanan: Bearer Token Auth

Endpoint SSE Serena (lokal maupun remote via Cloudflare) **WAJIB** menggunakan token auth.

### Setup Token

```bash
# Generate token acak yang kuat
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# Simpan ke .env (jangan commit ke git)
echo 'SERENA_API_TOKEN=<token-yang-dihasilkan>' >> config/env/.env.ai
```

### Variabel Lingkungan

| Variabel | Default | Keterangan |
|----------|---------|------------|
| `SERENA_API_TOKEN` | `""` | Bearer token untuk autentikasi SSE |
| `SERENA_SSE_URL` | `https://serena.supd2.net/sse` | URL remote Serena (Colab) |
| `SERENA_READINESS_TIMEOUT` | `90` | Detik maksimum polling readiness |
| `SERENA_READINESS_POLL` | `3` | Interval polling (detik) |
| `SERENA_POOL_READINESS_TIMEOUT` | `120` | Timeout spawn instance pool |
| `SERENA_POOL_HEALTH_INTERVAL` | `30` | Interval health check pool |

### Cloudflare Access (Rekomendasi untuk Produksi)

Untuk deployment remote via `serena.supd2.net`:

1. Di Cloudflare Dashboard → **Access** → **Applications** → Tambah application untuk `serena.supd2.net`
2. Tambah policy: **Service Token** untuk akses programatik oleh bridge
3. Di bridge, sertakan header `CF-Access-Client-Id` dan `CF-Access-Client-Secret`

> [!NOTE]
> Saat ini sudah ada Bearer token check di bridge. CF Access adalah layer tambahan (defense in depth) — opsional tapi direkomendasikan untuk deployment jangka panjang.

---

## 🏥 Health Check & Observability

### Script `serena_health_check.py`

Script terpusat di [`scripts/serena_health_check.py`](file:///home/aseps/MCP/scripts/serena_health_check.py):

```bash
# Quick check (single HTTP request)
python3 scripts/serena_health_check.py

# Polling hingga ready (untuk startup)
python3 scripts/serena_health_check.py --wait --timeout 90

# Check instance lokal port tertentu
python3 scripts/serena_health_check.py --url http://localhost:8200/sse

# JSON output untuk integrasi
python3 scripts/serena_health_check.py --json

# Bash-friendly (hanya exit code)
python3 scripts/serena_health_check.py --quiet && echo "OK" || echo "FAIL"
```

Exit codes:
- `0` → Serena sehat dan siap
- `1` → Serena tidak merespons / timeout
- `2` → Auth error (token salah)

### MCP Tools

Via orchestrator (mcp-unified), gunakan tools baru:

```python
# Cek status semua instance
result = await mcp_tool("serena_status")

# Spawn instance untuk project
result = await mcp_tool("serena_pool_spawn", project="korespondensi-server")
# → {"status": "ready", "sse_url": "http://localhost:8201/sse", ...}

# Health check semua instance
result = await mcp_tool("serena_pool_health")

# Matikan instance setelah selesai
result = await mcp_tool("serena_pool_kill", project="korespondensi-server")
```

---

## 🚀 Multi-Repo Instance Pool

### Project yang Terdaftar

| Project Key | Path |
|-------------|------|
| `MCP` | `/home/aseps/MCP` |
| `korespondensi-server` | `/home/aseps/MCP/workspace/korespondensi-server` |

Untuk menambah project baru:

```python
from core.mcp_unified.tools.serena.instance_pool import get_pool

pool = get_pool()
pool.register_project("nama-project-baru", "/path/absolut/ke/project")
```

### Port Allocation

Pool menggunakan range **8200–8220** (terdaftar di `config/port-registry.json`).
Maksimum 21 instance bersamaan. Tiap instance = 1 project aktif.

### Lifecycle Instance

```
spawn()  →  [starting]  →  health-check polling
                         ↓ siap
                       [ready]  ←→  [busy]
                         ↓ error
                       [error]  →  kill + respawn otomatis saat acquire() berikutnya
```

---

## 💾 Resource LSP: Estimasi RAM

Setiap language server butuh RAM tambahan di atas proses Serena itu sendiri:

| Language | LSP | Estimasi RAM |
|----------|-----|--------------|
| Python | `pylsp` | ~150 MB |
| TypeScript | `tsserver` | ~200 MB |
| Go | `gopls` | ~180 MB |
| Rust | `rust-analyzer` | ~300 MB |
| Markdown | `marksman` | ~100 MB ⚠️ crash di workspace besar |

> [!WARNING]
> **Marksman (Markdown LSP)** di-disable di `.serena/project.yml` karena crash saat mengindeks workspace besar (218k+ file). Jangan re-enable kecuali untuk sub-project kecil yang terisolasi.

---

## 📦 Setup uv (Package Manager Resmi Serena)

Serena merekomendasikan `uv` untuk dependency management yang deterministic:

```bash
# Install uv (tanpa sudo, ke home directory)
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.cargo/bin:$PATH"

# Verifikasi
uv --version

# Jalankan Serena via uv (lebih deterministik daripada langsung dari .venv)
uv run serena-mcp-server start-mcp-server --transport sse --port 8009
```

### Di Colab Notebook

Tambahkan sel setup di awal notebook Colab sebelum spawn Serena:

```python
# Cell 1: Setup uv + Serena di Colab
import subprocess, sys

# Install uv
subprocess.run(["pip", "install", "uv", "--quiet"], check=True)

# Install Serena via uv (reproducible environment)
subprocess.run([
    "uv", "pip", "install", "serena-mcp",
    "--python", sys.executable,
], check=True)

# Verifikasi
result = subprocess.run(
    ["python", "-c", "import serena; print('Serena OK')"],
    capture_output=True, text=True
)
print(result.stdout)
```

---

## 🔄 Diagram Alur Orchestrator → Serena

```mermaid
sequenceDiagram
    participant O as Orchestrator (mcp-unified)
    participant P as SerenaInstancePool
    participant S as Serena Instance (SSE)
    participant HC as serena_health_check.py

    O->>P: serena_pool_spawn("korespondensi-server")
    P->>S: spawn process (port 8201)
    P->>HC: wait_until_ready(url, token, timeout=120s)
    HC->>S: GET /sse (polling setiap 3s)
    S-->>HC: HTTP 200 (ready)
    HC-->>P: SerenaHealthStatus(alive=True)
    P-->>O: SerenaInstance(sse_url="localhost:8201/sse")

    O->>S: find_symbol("SuratKeluar") via SSE
    S-->>O: symbol info + file locations

    O->>P: serena_pool_kill("korespondensi-server")
    P->>S: SIGTERM → SIGKILL (jika perlu)
```

---

## 📚 Referensi

- [`scripts/serena_health_check.py`](file:///home/aseps/MCP/scripts/serena_health_check.py) — Health check module
- [`scripts/run_serena_remote_bridge.py`](file:///home/aseps/MCP/scripts/run_serena_remote_bridge.py) — Bridge ke Colab remote
- [`scripts/serena_manager.sh`](file:///home/aseps/MCP/scripts/serena_manager.sh) — Lifecycle manager lokal
- [`core/mcp-unified/tools/serena/instance_pool.py`](file:///home/aseps/MCP/core/mcp-unified/tools/serena/instance_pool.py) — Pool multi-instance
- [`core/mcp-unified/tools/serena/serena_status_tool.py`](file:///home/aseps/MCP/core/mcp-unified/tools/serena/serena_status_tool.py) — MCP tools
- [`config/port-registry.json`](file:///home/aseps/MCP/config/port-registry.json) — Port registry
- [Serena Docs Official](https://oraios.github.io/serena/)
