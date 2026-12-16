# `services/librechat` — Konfigurasi Stack LibreChat (`:3080`)

Direktori ini menyimpan konfigurasi stack **LibreChat** (`127.0.0.1:3080`) bersama **3 layanan pendukung Docker**:
1. **`satria-librechat-mongo`** (`mongo:7`, `127.0.0.1:27017`) — store sesi, riwayat percakapan, saldo kredit (`balances`), dan transaksi internal LibreChat (data di `../../storage/librechat/mongo/`).
2. **`satria-librechat-pgvector`** (`pgvector/pgvector:pg16`, `127.0.0.1:5434`) — basis data vektor khusus dokumen unggahan LibreChat (`librechat_rag`, data di `../../storage/librechat/pgvector/`).
3. **`satria-librechat-rag`** (`librechat-rag-api-dev-lite`, `127.0.0.1:8109`) — layanan embedding/retrieval PDF & dokumen memakai Ollama (`nomic-embed-text`).
4. **`satria-librechat-web`** (`librechat-dev:latest`, `127.0.0.1:3080`) — antarmuka web **Satria AI** yang diekspos ke `https://satria.supd2.net` via Cloudflare Tunnel (`satria-tunnel.service`).

## Integrasi MCP, Model Specs & Keamanan
- [`librechat.yaml`](./librechat.yaml) (`version: 1.3.17`) membatasi SSRF MCP secara ketat melalui `mcpSettings.allowedDomains`:
  - `127.0.0.1:8107` — [`services/satria-mcp`](../satria-mcp/README.md) (`satria-free` & `satria-pro`)
  - `127.0.0.1:8017` — `mcp-office-server` (`mcp-office`, dilindungi `OFFICE_MCP_TOKEN`)
  - `127.0.0.1:8018` — `mcp-ula-server` (`mcp-ula`, dilindungi `ULA_MCP_TOKEN` + whitelist `X-User-Email`)
- Tersedia **5 `modelSpecs` utama** di halaman awal: `satria-riset`, `satria-naskah`, `satria-audit`, `satria-build`, dan `ula-loket`.
- Kemampuan **web scraping** dieksplisitkan melalui tool `baca_halaman_web` pada `satria-free`/`satria-pro` (`:8107/sse`, didukung `rust-crawler :8110` + fallback `vane_scrape_url`) agar dapat dipasang langsung pada Agent di `/workspace/marketplace`.
- Sedangkan profil kerja, korespondensi privat, entitlement, dan ledger billing tetap terisolasi di **PostgreSQL (`:5432`, `satria_retail`)** + **Redis (`:6379`)**.

## Menjalankan Layanan (Lokal / Host)
```bash
bash services/librechat/run-librechat.sh
```
Pastikan `config/env/.env.librechat` (izin `0600`) sudah lengkap dan layanan `satria-mcp.service` (`:8107`), `mcp-office-server.service` (`:8017`), serta `mcp-ula-server.service` (`:8018`) berstatus `active`.
