# Arsitektur Teknis: Serena Orchestrator & Dual GPU Runtime

Dokumen ini mendokumentasikan arsitektur menyeluruh integrasi antara **AI Orchestrator lokal di WSL2**, **Serena Multi-Repo Instance Pool**, dan **Google Colab Dual GPU Runtime**.

---

## 1. Topologi Jaringan & Port Registry

```
  ┌────────────────────────────────────────────────────────┐
  │                 WSL2 / Local Environment               │
  │                                                        │
  │  ┌──────────────────────┐    ┌──────────────────────┐  │
  │  │    AI Orchestrator   │    │  mcp-unified Memory  │  │
  │  │ (Antigravity/Cline)  │───▶│ (PostgreSQL / SQLite)│  │
  │  └──────────┬───────────┘    └──────────────────────┘  │
  │             │                                          │
  │             ├──────────────────────────────────────────┼───────────────┐
  │             │ (Multi-Repo Symbol Query)                │               │
  │             ▼                                          ▼ (GPU Offload) │
  │  ┌─────────────────────────────────────────┐           │               │
  │  │    Serena Instance Pool (Port 8200-8220)│           │               │
  │  │  • Port 8200: Repo 'MCP'                │           │               │
  │  │  • Port 8201: Repo 'korespondensi'      │           │               │
  │  │  • Port 8202-8220: Dynamic Repos        │           │               │
  │  └─────────────────────────────────────────┘           │               │
  └────────────────────────────────────────────────────────┼───────────────┘
                                                           │
                      Cloudflare Named Tunnel              │
               (HTTPS TLS 1.3 / QUIC Protocol)             │
                                                           │
  ┌────────────────────────────────────────────────────────▼───────────────┐
  │                 Google Colab Remote Runtime (Nvidia T4)                │
  │                                                                        │
  │  ┌──────────────────────────────────┐  ┌────────────────────────────┐  │
  │  │  🦙 Ollama GPU Server (Port 11434)│  │ 🧬 Serena Remote (Port 8009)│  │
  │  │  • nomic-embed-text (Embedding)  │  │ • Context: agent           │  │
  │  │  • qwen2.5-coder:7b (Code)       │  │ • Bearer Token Protected   │  │
  │  │  • minicpm-v:8b (OCR / Vision)   │  │ • Zero Web Dashboard       │  │
  │  └──────────────────┬───────────────┘  └─────────────┬──────────────┘  │
  │                     │                                │                 │
  │  ┌──────────────────▼────────────────────────────────▼──────────────┐  │
  │  │  💾 Google Drive Persistent Cache (/content/drive/MyDrive/...)   │  │
  │  └──────────────────────────────────────────────────────────────────┘  │
  └────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Tabel Alokasi Port Terdaftar

| Service | Port | Lingkungan | Protokol | Keterangan |
|---|:---:|:---:|:---:|---|
| **Serena Remote** | `8009` | Colab | SSE / HTTP | Proxied ke `https://serena.supd2.net/sse` |
| **Ollama GPU** | `11434` | Colab | HTTP | Proxied ke `https://ollama.supd2.net` |
| **Serena Pool (MCP Root)** | `8200` | Local WSL | SSE | Instance khusus workspace `/home/aseps/MCP` |
| **Serena Pool (Korespondensi)** | `8201` | Local WSL | SSE | Instance khusus `/workspace/korespondensi-server` |
| **Serena Dynamic Pool** | `8202–8220` | Local WSL | SSE | Alokasi dinamis *on-demand* per repo |

---

## 3. Protokol Keamanan & Token Autentikasi

* **Bearer Token**:
  Header `Authorization: Bearer <SERENA_API_TOKEN>` wajib disertakan pada setiap request ke `serena.supd2.net/sse`.
* **Zero Trust & Token Isolation**:
  Token tidak disimpan di hardcoded source code, melainkan di-load secara aman dari:
  - WSL: `config/env/.env.ai`
  - Colab: `Colab Secrets` (UserData) atau environment variable.
