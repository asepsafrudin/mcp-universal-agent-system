---
name: serena-orchestrator-manager
description: Orkestrasi Serena MCP Server symbol intelligence, pool instance, dan runtime Colab GPU.
---
# Serena Orchestrator & Dual GPU Runtime Manager Skill

Skill ini menjadi **SOP resmi** bagi setiap AI Agent / Orchestrator yang berinteraksi dengan:
1. **Serena MCP Server (v1.7.0)**: Lapisan *symbol-level intelligence*, AST analysis, cross-file reference, dan safe symbol editing.
2. **Multi-Repo Instance Pool (Port 8200–8220)**: Manajemen multi-instance lokal terisolasi per repositori untuk mencegah *state mixing* dan *cache thrashing*.
3. **Dual GPU Remote Runtime di Google Colab (Nvidia T4/A100)**: Offloading Serena SSE (port 8009) dan inference engine (HuggingFace Transformers / vLLM / Ollama port 11434) via Cloudflare Named Tunnel (`serena.supd2.net` dan `ollama.supd2.net`).

---

## 1. Arsitektur Komputasi & Alur Data

```
┌────────────────────────────────────────────────────────────────────────┐
│                   AI Agent / Orchestrator (WSL2 Local)                 │
└───────┬────────────────────────────┬────────────────────────────┬──────┘
        │                            │                            │
        ▼                            ▼                            ▼
┌──────────────┐             ┌──────────────┐             ┌──────────────┐
│  mcp-unified │             │ Serena Pool  │             │ Cloudflare   │
│  LTM Memory  │             │ (Multi-Repo) │             │ Named Tunnel │
│ (PostgreSQL/ │             │ (Port 8200-  │             │ (TLS 1.3 /   │
│  SQLite-vec) │             │  8220)       │             │  QUIC)       │
└──────────────┘             └──────────────┘             └──────┬───────┘
                                                                 │
                                     ┌───────────────────────────┴──────────────────────────┐
                                     │         Google Colab Remote Runtime (GPU Engine)     │
                                     │  ┌────────────────────────┐  ┌────────────────────┐  │
                                     │  │ Serena MCP (Port 8009) │  │ Inference Engine   │  │
                                     │  │ • SSE Transport        │  │ • vLLM / HF /      │  │
                                     │  │ • Bearer Auth Protected│  │   Ollama (11434)   │  │
                                     │  │ • Context: agent       │  │ • Qwen 2.5 Coder   │  │
                                     │  └────────────────────────┘  └────────────────────┘  │
                                     └──────────────────────────────────────────────────────┘
```

---

## 2. Protokol & Aturan Emas Operasional Serena

### ⚠️ Aturan Emas 1: Serena Bukan Penyimpan LTM
* Serena **hanya digunakan** untuk *symbol intelligence* (LSP, definisi fungsi, referensi silang file, AST editing).
* **DILARANG** mengandalkan `.serena/memories/` untuk konteks jangka panjang. Seluruh LTM dan fakta wajib disimpan ke `mcp-unified` via `memory_save` / `memory_search` serta snapshot di [`storage/admin_data/ltm_snapshots/`](file:///home/aseps/MCP/storage/admin_data/ltm_snapshots/).

### ⚠️ Aturan Emas 2: Multi-Repo Wajib Lewat Pool Terisolasi
* Serena bersifat **stateful (1 project aktif per instance)**.
* Jangan menimpa instance aktif dengan memanggil `activate_project` berulang kali.
* Gunakan pool multi-instance. **Catatan (audit TASK-345, 2026-12-03):** rentang `8200–8220` **belum
  terdaftar** di [`config/port-registry.json`](file:///home/aseps/MCP/config/port-registry.json) dan tidak ada
  listener/entri `.mcp.json` Serena aktif. Daftarkan alokasi di registry **sebelum** menjalankan pool (norma port-registry).
  **Status keputusan (3 Des 2026): DITANGGUHKAN** — Serena tidak diaktifkan dan 21 port **tidak** direservasi;
  syarat aktivasi (A1–A5) ada di [`docs/09-proposals/26-decision-record-serena-pool.md`](file:///home/aseps/MCP/docs/09-proposals/26-decision-record-serena-pool.md).
  Rencana alokasi (usulan, **bukan** alokasi aktif):
  - Repo `MCP` ➔ Port `8200`
  - Repo `korespondensi-server` ➔ Port `8201`
  - Dynamic repos ➔ Port `8202–8220`

### ⚠️ Aturan Emas 3: Context Mode `agent` & Guardrails LSP
* Jalankan Serena selalu dalam parameter `--context agent` (bukan `ide-assistant`).
* **Marksman (Markdown LSP)** wajib di-disable pada workspace besar untuk mencegah memory crash (>200k file).
* Penyelarasan embedding model:
  - **SQLite-vec (Lokal IDE)**: `nomic-embed-text` (**768 dimensi**).
  - **PostgreSQL LTM (Postgres Vector)**: `all-minilm` (**384 dimensi**).

---

## 3. Tool Reference (MCP Tools)

Agent memiliki akses langsung ke perkakas berikut:

| MCP Tool | Server / Kategori | Fungsi Utama |
|---|:---:|---|
| `serena_status` | `mcp-unified` | Memeriksa daftar instance Serena yang aktif di pool beserta status port dan PID. |
| `serena_pool_spawn` | `mcp-unified` | Menjalankan atau mengambil instance terisolasi untuk project tertentu (`project="korespondensi-server"`). |
| `serena_pool_kill` | `mcp-unified` | Menghentikan instance project untuk membebaskan port dan alokasi RAM. |
| `serena_pool_health` | `mcp-unified` | Menjalankan HTTP health probe aktif ke seluruh instance pool. |
| `get_symbols_overview` | `serena` | Mendapatkan ringkasan simbol (fungsi, class, interface) pada file target. |
| `find_symbol` | `serena` | Mencari definisi simbol di seluruh workspace. |
| `find_referencing_symbols` | `serena` | Menemukan seluruh pemanggil atau referensi simbol tertentu. |
| `replace_symbol_body` | `serena` | Mengganti implementasi badan fungsi/metode secara presisi berbasis AST. |
| `get_current_config` | `serena` | Memeriksa status konfigurasi runtime Serena (v1.7.0, status LSP, active project). |
| `colab_runtime_activate` | `mcp-unified` | Memicu aktivasi remote runtime Colab secara otomatis via headless browser. |

---

## 4. SOP Pergantian Repositori (Multi-Repo Switching)

Ketika Agent berpindah tugas antar repositori:

```python
# 1. Spawn atau acquire instance repo target
instance_info = await mcp_tool("serena_pool_spawn", project="korespondensi-server")

# 2. Lakukan operasi simbol / modifikasi kode menggunakan endpoint instance tersebut
# (Instance berjalan terisolasi pada localhost:8201/sse)

# 3. Setelah tugas selesai, instance dapat dibiarkan warm atau di-kill jika telah tuntas
# await mcp_tool("serena_pool_kill", project="korespondensi-server")
```

---

## 5. Pemeriksaan Kesehatan Runtime & Troubleshooting (Berdasarkan LTM Terbaru)

### A. Diagnostik Kode Status HTTP Remote Runtime
Berdasarkan log insiden LTM terbaru, perhatikan arti kode error berikut saat mengakses `serena.supd2.net` atau `ollama.supd2.net`:

* **HTTP 530 (Tunnel Down / Origin Unreachable)**:
  - *Penyebab*: Sesi Colab mati/terputus atau proses daemon Cloudflared belum aktif di Colab.
  - *Solusi*: Buka Colab notebook dan jalankan `Runtime` ➔ `Run all` (Ctrl+F9), atau picu via `colab_runtime_activate`.
* **HTTP 502 (Bad Gateway)**:
  - *Penyebab*: Tunnel Cloudflare terhubung, namun proses internal Serena (port 8009) atau Inference Engine (port 11434) di Colab masih dalam tahap inisialisasi/booting.
  - *Solusi*: Tunggu 10–20 detik dan jalankan probe `python3 scripts/serena_health_check.py --wait --timeout 90`.
* **HTTP 401 / 403 (Unauthorized)**:
  - *Penyebab*: Bearer token mismatch antara client WSL dan Colab runtime.
  - *Solusi*: Sinkronkan `SERENA_API_TOKEN` pada file [`config/env/.env.ai`](file:///home/aseps/MCP/config/env/.env.ai).

### B. CLI Health Checks dari WSL2

```bash
# 1. Cek status gabungan (Inference Engine [Transformers/vLLM/Ollama] + Serena)
.venv/bin/python scripts/switch_runtime_mode.py --status

# 2. Cek readiness Serena dengan polling otomatis (timeout 90 detik)
.venv/bin/python scripts/serena_health_check.py --wait --timeout 90 --json

# 3. Quick check status Serena remote
.venv/bin/python scripts/serena_health_check.py --url https://serena.supd2.net/sse

# 4. Switch mode runtime
.venv/bin/python scripts/switch_runtime_mode.py --mode colab --url https://ollama.supd2.net
.venv/bin/python scripts/switch_runtime_mode.py --mode local
```

---

## 6. Prosedur Aktivasi Sesi Colab

Saat sesi Google Colab dimulai kembali:
1. Buka notebook [`deployments/colab/serena_orchestrator_runtime.ipynb`](file:///home/aseps/MCP/deployments/colab/serena_orchestrator_runtime.ipynb) di Google Drive: [serena_orchestrator_runtime di Colab](https://colab.research.google.com/drive/1DXLE0ilAdt2omhW13MbDFLEZ1YoDhB2i#scrollTo=WTcECGcQc0xx).
2. Pastikan hardware accelerator: **T4 / A100 GPU**.
3. Jalankan `Runtime` ➔ `Run all` (Ctrl+F9).
4. Cloudflare Named Tunnel akan otomatis mengikat:
   - `https://ollama.supd2.net` ➔ `localhost:11434` (atau endpoint `/v1/models` vLLM/HF)
   - `https://serena.supd2.net/sse` ➔ `localhost:8009` (Serena daemon v1.7.0)
5. Model weights di-cache di Google Drive (`/content/drive/MyDrive/mcp_colab_models`), sehingga *cold start* hanya membutuhkan ~20–30 detik.

---

## 7. Referensi Arsitektur & Dokumentasi

Agent dapat mempelajari detail implementasi pada berkas-berkas berikut:
- 📘 [Topologi Arsitektur Lengkap](file:///home/aseps/MCP/.agents/skills/serena-orchestrator-manager/references/architecture.md)
- 📗 [Panduan Integrasi Serena Orchestrator](file:///home/aseps/MCP/docs/05-integrations/08-serena-orchestrator-guide.md)
- 📙 [Panduan Google Colab Remote GPU Runtime](file:///home/aseps/MCP/docs/04-operations/10-google-colab-gpu-runtime.md)
- 💻 [Contoh Alur Multi-Repo Pool](file:///home/aseps/MCP/.agents/skills/serena-orchestrator-manager/examples/multi_repo_flow.py)
- 🚀 [Contoh Auto-Wake Colab Headless](file:///home/aseps/MCP/.agents/skills/serena-orchestrator-manager/examples/auto_wake_colab.py)
- 🧠 [LTM Snapshot Aktivasi Serena 2026-09-02](file:///home/aseps/MCP/storage/admin_data/ltm_snapshots/serena_runtime_activation_2026_09_02.json)

