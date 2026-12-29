# `services/librechat` — Konfigurasi Stack LibreChat (`:3080`)

Direktori ini menyimpan konfigurasi stack **LibreChat** (`127.0.0.1:3080`) bersama **4 layanan pendukung Docker**:
1. **`satria-librechat-mongo`** (`mongo:7`, `127.0.0.1:27017`) — store sesi, riwayat percakapan, saldo kredit (`balances`), dan transaksi internal LibreChat (data di `../../storage/librechat/mongo/`).
2. **`satria-librechat-pgvector`** (`pgvector/pgvector:pg16`, `127.0.0.1:5434`) — basis data vektor khusus dokumen unggahan LibreChat (`librechat_rag`, data di `../../storage/librechat/pgvector/`).
3. **`satria-librechat-rag`** (`librechat-rag-api-dev-lite`, `127.0.0.1:8109`) — layanan embedding/retrieval PDF & dokumen memakai Ollama (`nomic-embed-text`, `OLLAMA_BASE_URL=http://127.0.0.1:11434` tanpa akhiran `/v1`).
4. **`satria-librechat-searxng`** (`searxng/searxng:latest`, `127.0.0.1:8080`) — mesin pencari web internal untuk fitur **Global Web Search** LibreChat (`webSearch.searchProvider: searxng`, scraper `keenable`, reranker `none`).
5. **`satria-librechat-web`** (`librechat-dev:latest`, `127.0.0.1:3080`) — antarmuka web **Satria AI** yang diekspos ke `https://satria.supd2.net` via Cloudflare Tunnel (`satria-tunnel.service`).

## Integrasi MCP, Agents, Model Providers & Keamanan
- [`librechat.yaml`](./librechat.yaml) (`version: 1.3.17`) membatasi SSRF MCP secara ketat melalui `mcpSettings.allowedDomains`:
  - `127.0.0.1:8107` — [`services/satria-mcp`](../satria-mcp/README.md) (`satria-free` & `satria-pro`)
  - `127.0.0.1:8017` — `mcp-office-server` (`mcp-office`, dilindungi `OFFICE_MCP_TOKEN`)
  - `127.0.0.1:8018` — `mcp-ula-server` (`mcp-ula`, dilindungi `ULA_MCP_TOKEN` + whitelist `X-User-Email`)
- **5 Agent Spesialis** di MongoDB (`Riset Regulasi`, `Draft Naskah`, `Audit & Ekstraksi`, `Build & Diagram`, `Loket ULA Bangda`) membawa MCP tools terkurasi dan menggunakan provider **`Deploy`** (`https://api.deploy.com/api/v1`, `deepseek-ai/deepseek-v4.1-flash-1214`, `max_tokens: 16384`). Provider lain yang tersedia di [`librechat.yaml`](./librechat.yaml): **`DeepSeek`** (`deepseek-chat`, `deepseek-reasoner`), **`Groq Cloud`** (`openai/gpt-oss-120b`, `qwen/qwen3.6-27b`), **`OpenRouter`**, serta **BYOK** (`OpenAI`, `Gemini`).
- **Unggah Berkas (`fileConfig`)**: `fileLimit: 15`, `fileSizeLimit: 25` MB, `totalSizeLimit: 100` MB, `serverFileSizeLimit: 30` MB; mendukung PDF, `.docx`, `.xlsx`/`.xls`, `.txt`, `.md`, `.csv`, dan gambar (`png/jpeg/webp`).
- **Evaluasi & Guard Token**: `python3 scripts/eval_librechat_agents_harness.py` memeriksa kesehatan endpoint, integritas blok `:::artifact`, latensi tool, serta ambang token (`HIGH_TOKEN_TURN >= 12000`, `HIGH_TOKEN_CONVERSATION >= 50000`).
- Kemampuan **web scraping** dieksplisitkan melalui tool `baca_halaman_web` pada `satria-free`/`satria-pro` (`:8107/sse`, didukung `rust-crawler :8110` + fallback `vane_scrape_url`).
- Sedangkan profil kerja, korespondensi privat, entitlement, dan ledger billing tetap terisolasi di **PostgreSQL (`:5432`, `satria_retail`)** + **Redis (`:6379`)**.

## Menjalankan Layanan (Lokal / Host)
```bash
bash services/librechat/run-librechat.sh
```
Pastikan `config/env/.env.librechat` (izin `0600`) sudah lengkap dan layanan `satria-mcp.service` (`:8107`), `mcp-office-server.service` (`:8017`), serta `mcp-ula-server.service` (`:8018`) berstatus `active`.
