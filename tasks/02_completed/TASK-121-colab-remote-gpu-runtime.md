# TASK-121: Remote GPU Runtime Google Colab untuk Model Lokal & Hybrid MCP/Serena Inference

**Dibuat:** 2026-08-28  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** AI Agent (Antigravity)

---

## 1. Deskripsi

Tugas ini bertujuan untuk membangun arsitektur komputasi hybrid (*Hybrid Control-Inference Plane*) dengan memanfaatkan **Google Colab (GPU T4/A100)** sebagai *remote runtime* untuk model inferensi lokal (Ollama / vLLM / Embedding models) dan menghubungkannya secara aman ke ekosistem **MCP Unified** dan **Serena** di lingkungan lokal WSL2.

### Masalah yang Diselesaikan:
1. **Penghematan Resource Lokal (RAM & VRAM):** Menjalankan model lokal 7B/14B/32B dan embedding model (`nomic-embed-text`, `bge-m3`) di WSL2 membebani RAM (8–16 GB) dan GPU lokal.
2. **Akselerasi CUDA Gratis/Murah:** Google Colab menyediakan GPU Nvidia T4 (15GB VRAM) secara gratis atau A100 (Colab Pro) yang dapat mempercepat kecepatan inferensi token/detik hingga 5–10x dibanding CPU lokal.
3. **Pemisahan Tanggung Jawab yang Tepat (Hybrid):**
   - **WSL2 (Control Plane):** Core MCP Unified, Serena (AST parsing & filesystem lokal), database PostgreSQL/SQLite, integrasi WhatsApp (Baileys).
   - **Google Colab (Inference Plane):** Ollama/vLLM daemon, model weights, GPU vectorization, batch embedding generation.

---

## 2. Arsitektur & Topologi Sistem

```mermaid
flowchart TD
    subgraph Local_WSL2["🖥️ WSL2 Local Environment (Control Plane)"]
        IDE["Antigravity / Cline IDE"]
        MCP_Unified["MCP Unified Server (stdio / SSE)"]
        Serena_MCP["Serena MCP Server (LSP & Code AST)"]
        Local_DB[("PostgreSQL & SQLite-vec")]
        Switch_Script["scripts/switch_runtime_mode.py"]
        
        IDE --> MCP_Unified
        IDE --> Serena_MCP
        MCP_Unified --> Local_DB
        Switch_Script -.->|Toggle Base URL| MCP_Unified
    end

    subgraph Tunnel_Layer["🌐 Secure Tunnel Bridge (HTTPS/WSS)"]
        CF_Tunnel["Cloudflare Tunnel (trycloudflare / Named Tunnel)"]
        KeepAlive["Keep-Alive Daemon / Heartbeat Monitor"]
    end

    subgraph Google_Colab["☁️ Google Colab (Remote GPU Compute Plane)"]
        Colab_Notebook["Notebook: colab_mcp_gpu_runtime.ipynb"]
        Ollama_Daemon["Ollama Server (:11434) / vLLM (:8000)"]
        Model_LLM["LLM: Qwen 2.5 Coder 7B / DeepSeek R1"]
        Model_Embed["Embeddings: nomic-embed-text (768d) / bge-m3"]
        GDrive_Cache[("Google Drive Model Weights Cache")]
        
        Colab_Notebook --> Ollama_Daemon
        Ollama_Daemon --> Model_LLM
        Ollama_Daemon --> Model_Embed
        Ollama_Daemon <--> GDrive_Cache
    end

    MCP_Unified -- "REST API /api/generate & /api/embed" --> CF_Tunnel
    Serena_MCP -- "LLM Code Reasoning" --> CF_Tunnel
    CF_Tunnel --> Ollama_Daemon
    KeepAlive -.->|Periodic Ping| CF_Tunnel
```

---

## 3. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] Tersedia Google Colab Notebook siap pakai (`deployments/colab/mcp_gpu_runtime.ipynb`) dengan auto-install Ollama, Cloudflare Tunnel, dan model download accelerator.
- [x] Tersedia skrip utility switch mode di WSL2 (`scripts/switch_runtime_mode.py`) untuk update endpoint `OLLAMA_URL` secara instan tanpa restart manual yang rumit.
- [x] Terverifikasi skrip switcher & heartbeat dapat mendeteksi model dan mengukur latensi endpoint secara real-time.
- [x] Tidak ada secret/token yang di-hardcode ke notebook publik (menggunakan environment variables & open quick tunnel).

---

## 4. Subtasks

- [x] **121-A:** Desain & Pembuatan Notebook Google Colab (`deployments/colab/mcp_gpu_runtime.ipynb` & `scripts/generate_colab_runtime_notebook.py`) yang mengorkestrasi instalasi Ollama, model pulling, persistent caching ke Google Drive, dan Cloudflare Tunneling.
- [x] **121-B:** Pembuatan modul tunnel health checker & Keep-Alive (`services/colab-bridge/heartbeat.py`) untuk memantau status remote runtime secara otomatis.
- [x] **121-C:** Pembuatan skrip switcher konfigurasi runtime di WSL2 (`scripts/switch_runtime_mode.py`) untuk beralih antara `local` dan `colab_remote`.
- [x] **121-D:** Uji integrasi dan verifikasi lokal (health-check CLI, heartbeat probe).
- [x] **121-E:** Dokumentasi operasional lengkap di `docs/04-operations/10-google-colab-gpu-runtime.md` mengenai tata cara menjalankan Colab, menghubungkan tunnel, dan troubleshooting.

---

## 5. Dependensi

- **Depends on:**
  - `config/env/.env.ai`
  - Cloudflare quick tunnel (`trycloudflare.com`)
- **Blocks:** None (Non-breaking feature, bersifat additive/ekstensi).

---

## 6. Risiko & Mitigasi

| Risiko | Tingkat | Mitigasi |
| :--- | :---: | :--- |
| **Colab Free Tier Idle Disconnection (15-30 mnt)** | Sedang | Gunakan browser keep-alive snippet dan mekanisme reconnect cepat via Google Drive cache (model tidak perlu download ulang). |
| **URL Tunnel Dinamis (berubah setiap restart)** | Rendah | Buat skrip CLI `python scripts/switch_runtime_mode.py --url <URL_BARU>` yang langsung memperbarui file `.env.ai` secara otomatis. |
| **Latensi Jaringan (Network RTT)** | Rendah | Cloudflare edge network memiliki latensi ~30-60ms ke Indonesia, jauh lebih cepat dibanding penundaan inferensi CPU lokal. |
| **Kebocoran Data / Public URL Tunnel** | Sedang | Quick tunnel di-generate secara acak per sesi dan hanya dibuka untuk port Ollama. |

---

## 7. Catatan Operasional

1. **Storage Isolation:** File notebook disimpan di `deployments/colab/mcp_gpu_runtime.ipynb`.
2. **Ownership:** Seluruh file lokal dipastikan dimiliki oleh `aseps:aseps` tanpa sudo.
3. **Dimensi Embedding:** Model `nomic-embed-text` (768d) dan `qwen2.5-coder:7b` otomatis di-pull di Colab.

---

## 8. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :---: | :---: | :--- |
| 2026-08-28 | ACTIVE | Antigravity | Dokumen rencana TASK-121 dibuat. |
| 2026-08-28 | COMPLETED | Antigravity | Subtask 121-A s/d 121-E selesai diimplementasikan dan diverifikasi. |

