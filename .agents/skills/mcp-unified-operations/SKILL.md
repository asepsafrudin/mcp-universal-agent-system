---
name: mcp-unified-operations
description: >-
  SOP Operasional, cheatsheet, dan panduan lengkap tata kelola ekosistem MCP Unified Server Hub (/home/aseps/MCP).
  Gunakan skill ini saat pengguna bertanya tentang cara kerja, operasional, debugging, penambahan tools baru,
  manajemen service (stdio/SSE/systemd), sinkronisasi memori, atau eksekusi tugas menggunakan 16 domain tools MCP yang tersedia.
---

# SOP Operasional & Tata Kelola MCP Unified Ecosystem

Panduan baku bagi AI Agent dan Developer dalam mengoperasikan, memonitor, mendebug, dan memperluas ekosistem server MCP di workspace `/home/aseps/MCP`.

---

## 1. Topologi & Runtime Server

Ekosistem MCP beroperasi dalam arsitektur hybrid bertingkat:

```
┌──────────────────────────────────────────────────────────────┐
│                    KLIEN AI (Antigravity IDE / Cline)        │
└──────────────┬───────────────────────────────┬───────────────┘
               │ (stdio via .venv)             │ (SSE via HTTP 8000)
┌──────────────▼─────────────┐   ┌─────────────▼───────────────┐
│  `mcp-unified` (Stdio)     │   │  `mcp-unified-sse` (Daemon) │
│  scripts/run_mcp_unified_  │   │  systemd: mcp-unified.service
│  stdio.py                  │   │  http://localhost:8000/sse  │
└──────────────┬─────────────┘   └─────────────┬───────────────┘
               │                               │
               └───────────────┬───────────────┘
                               │
            ┌──────────────────▼──────────────────┐
            │       `core/bootstrap.py`           │
            │  Inisialisasi Database, Registrasi   │
            │     16 Domain Tools (±145 Tools)    │
            └──────────────────┬──────────────────┘
                               │
       ┌───────────────────────┼───────────────────────┐
       ▼                       ▼                       ▼
┌──────────────┐       ┌──────────────┐       ┌─────────────────┐
│ PostgreSQL 16│       │ Redis (6379) │       │ Ollama / RunPod │
│ + pgvector   │       │ Working Mem  │       │ Vision, LLM,    │
│ (82 Tabel)   │       │ & Cache      │       │ Embedding       │
└──────────────┘       └──────────────┘       └─────────────────┘
```

### Server Execution Entrypoints:
1. **Stdio Interface (IDE Native)**:
   - Script: `scripts/run_mcp_unified_stdio.py`
   - Wrapper: Otomatis memuat variabel lingkungan dari `config/env/` (`.env.workspace`, `.env.core`, `.env.ai`).
2. **SSE Daemon (Long-Running)**:
   - Endpoint: `http://localhost:8000/sse`
   - Systemd Service: `mcp-unified.service` (berjalan sebagai `User=aseps`).

---

## 2. Navigasi 16 Domain Tools & Kapan Digunakan

| Domain | Lokasi Kode | Kapan Digunakan? |
|---|---|---|
| **Office Suite** (42 tools) | `core/mcp-unified/tools/office/` | Otomasi DOCX, XLSX (pivot/chart), PDF, PPTX, dan rendering template Jinja2. |
| **Legal Agent** (16 tools) | `core/mcp-unified/tools/legal_tools.py` | Analisis hukum 6 Dimensi BPHN, 7 Pilar DIM v2.0, AST parsing, PUEBI linting, compliance audit. |
| **Browser Automation** (12 tools) | `core/mcp-unified/tools/browser/` | Scrape headless (`agent-browser`), bridge sesi web, dan sinkronisasi persuratan dinas SRIKANDI. |
| **Vision & Media** (11 tools) | `core/mcp-unified/tools/media/`, `vision_queries.py` | Analisis visual via Ollama, OCR dokumen, Canva API, stock photo (Unsplash/Pexels). |
| **Memory & Knowledge** (15+ tools) | `core/mcp-unified/memory/`, `knowledge/` | Long Term Memory (pgvector), RAG knowledge base dokumen, Graph Memory (triple-store). |
| **Code Intelligence** (10 tools) | `core/mcp-unified/tools/code/` | Self-review kualitas kode, static risk scoring, semantic LSP query, symbol indexing. |
| **AI Research** (4 tools) | `core/mcp-unified/tools/research_tools.py` | Riset web mendalam dengan Vane (SearxNG + Groq), gap filling otomatis. |
| **Communication** (9 tools) | `core/mcp-unified/integrations/` | Integrasi WhatsApp (WAHA), Telegram bot, Gmail pesan/kontak/kalender, unified sync. |
| **Cloud & Storage** (30+ tools) | `core/mcp-unified/integrations/gdrive/`, bridge | File Google Drive, GitHub issues/PRs, Supabase DB & Storage. |
| **GPU & Serverless** (8 tools) | `core/mcp-unified/integrations/runpod/`, OpenHands | Pemrosesan GPU berat via RunPod, delegasi coding agent via OpenHands bridge. |
| **Database Operations** (4 tools) | `services/sql/sql_tools.py` | `query_db`, `describe_table`, `list_tables`, `count_rows` (PostgreSQL 82 tabel). |
| **Orchestration** (3 tools) | `tools/hybrid_router.py`, `tools/orchestrator_bridge.py` | Routing task coding IDE, panggil AI Orchestrator sync via LangGraph. |
| **Document Intelligence** (3 tools) | `services/ocr/`, `services/document/` | Ekstraksi teks doctr, parsing dokumen terstruktur. |
| **Autonomous Engine** (3 tools) | `execution/tools/code_output_tools.py` | `code_agent_execute`, `report_agent_render`, `script_pipeline_run`. |

---

## 3. Prosedur Operasional Standar (SOP)

### A. Health Check & Monitoring Server
Gunakan langkah berikut untuk memverifikasi kesiapan ekosistem:

```bash
# 1. Cek status daemon HTTP SSE
curl -s http://localhost:8000/health | jq .

# 2. Cek status background systemd services
systemctl --user status mcp-unified.service

# 3. Cek port aktif sesuai Port Registry
ss -tuln | grep -E '8000|8001|5432|6379|11434'
```

### B. Menjalankan Tes / Invokasi Tool Cepat Secara Lokal
Jika ingin menguji sebuah tool tanpa menyalakan server penuh:

```bash
/home/aseps/MCP/.venv/bin/python -c "
import asyncio
from core.bootstrap import initialize_all_components
from execution import registry

async def main():
    await initialize_all_components()
    print('Total tools terdaftar:', len(registry.list_tools()))
    
asyncio.run(main())
"
```

### C. Sinkronisasi Memori Hybrid (Postgres ➔ SQLite-vec)
Sesuai protokol LTM, jika ingin menyelaraskan memori PostgreSQL (384-d) ke SQLite IDE lokal (768-d):

```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/services/modular-mcp/scripts/sync_postgres_to_sqlite.py
```

---

## 4. Standar Penambahan Tool Baru (Phase 6 Pattern)

Untuk menjaga modularitas, seluruh tool baru **WAJIB** menggunakan decorator `@register_tool` dari `tools.base`:

```python
from tools.base import register_tool

@register_tool
def my_custom_tool(param1: str, flag: bool = False) -> dict:
    """
    Deskripsi singkat fungsi tool untuk pemahaman LLM.
    
    Args:
        param1: Penjelasan parameter 1
        flag: Penjelasan flag boolean
    
    Returns:
        Dictionary dengan key status dan hasil.
    """
    try:
        # Logika eksekusi
        return {"status": "success", "data": "result"}
    except Exception as e:
        return {"status": "error", "error": str(e)}
```

**Langkah Pendaftaran:**
1. Letakkan fungsi di sub-folder yang sesuai (`tools/office/`, `tools/media/`, dsb.).
2. Impor fungsi tersebut di `core/mcp-unified/tools/__init__.py` dalam blok `_register_all_tools()`.
3. Tambahkan ke `__all__` jika perlu diekspos untuk backward-compatibility.
4. Jika tool memerlukan koneksi eksternal yang diinisialisasi saat boot, daftarkan di `core/bootstrap.py`.

---

## 5. Safeguards & Aturan Workspace Wajib

1. **Larangan Sudo & Pemulihan Kepemilikan Tertarget (Targeted Chown)**:
   - Jangan pernah menggunakan `sudo` untuk operasi internal workspace (`pip install`, `git`, `python`). Gunakan interpreter `/home/aseps/MCP/.venv/bin/python`.
   - Jika dicurigai ada kontaminasi file milik `root` yang menyebabkan permission error:
     ```bash
     # Diagnosis berkas bukan milik aseps (maksimal 20 baris pertama, tanpa batasan kedalaman)
     find /home/aseps/MCP -not -user aseps 2>/dev/null | head -n 20
     ```
   - **DILARANG** menjalankan `sudo chown -R` ke seluruh workspace. Minta konfirmasi pengguna, lalu lakukan chown hanya pada direktori/berkas spesifik yang terbukti terkontaminasi:
     ```bash
     sudo chown -R aseps:aseps /home/aseps/MCP/<path_spesifik>
     ```
2. **Storage Isolation**: Semua output data/laporan/artefak persisten **WAJIB** disimpan di `storage/` (misal `storage/reports/`), **DILARANG** di `core/` atau `scripts/`.
3. **Port & Cron Registry**: Sebelum membuka port atau mendaftarkan jadwal cron baru, konsultasikan `config/port-registry.json` dan `config/cron-registry.json`.
4. **Namespace Memory**: Simpan memori jangka panjang hanya dengan parameter `namespace` eksplisit (misal `puu:regulasi:pencari`, `shared_tech`). Dilarang memakai `default`.
