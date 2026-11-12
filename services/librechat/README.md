# `services/librechat` — Konfigurasi UI LibreChat (`:3080`)

Direktori ini menyimpan konfigurasi stack **LibreChat** (`127.0.0.1:3080`) beserta **MongoDB 7 internal** (`127.0.0.1:27017`) yang terhubung ke [`services/satria-mcp`](../satria-mcp/README.md) (`127.0.0.1:8107/sse`) dan Ollama (`127.0.0.1:11434`).

## Catatan Arsitektur (Hasil Uji PoC Fase 1B)
- Uji PoC terhadap **FerretDB v1.24.2** menunjukkan konflik port debug `:8088` dan kegagalan indeks `AgentTriggerDelivery` (`Index option "expireAfterSeconds" is not implemented yet` pada LibreChat `v0.8.8`).
- Sesuai rencana cadangan, store sesi/chat internal LibreChat memakai container **`mongo:7`** (`127.0.0.1:27017`, data tersimpan di `../../storage/librechat/mongo/`), sedangkan profil kerja, korespondensi privat, kuota, dan billing tetap menggunakan **PostgreSQL (`:5432`)** + **Redis (`:6379`)**.
- [`librechat.yaml`](./librechat.yaml) (`version: 1.3.17`) membatasi SSRF MCP secara ketat melalui `mcpSettings.allowedDomains: ["127.0.0.1:8107"]`.

## Menjalankan Layanan (PoC Lokal)
```bash
bash services/librechat/run-librechat.sh
```
Pastikan `config/env/.env.librechat` (permission `600`) sudah tersedia dan `satria-mcp` berjalan di `127.0.0.1:8107`.
